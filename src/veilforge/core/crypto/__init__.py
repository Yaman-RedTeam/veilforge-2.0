"""Key derivation, authenticated encryption and keyed position selection.

Payload layout (every bit is written to a password-dependent position):

    salt    16 bytes   random; stored at positions that depend only on carrier size
    header  24 bytes   AES-256-GCM of: "VF" | version | flags | uint32 length
    body    n+16 bytes AES-256-GCM of the message (header is associated data)

There is no plaintext signature, so without the password a payload cannot be
identified by looking for a marker.
"""

from __future__ import annotations

import hashlib
import os
import struct
import unicodedata
import zlib

import numpy as np
from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.argon2 import Argon2id

from ..errors import CapacityError, ExtractionError

SALT_BYTES = 16
HEADER_BYTES = 24
TAG_BYTES = 16
SALT_BITS = SALT_BYTES * 8
HEADER_BITS = HEADER_BYTES * 8
MIN_PASSWORD_LENGTH = 8
MAX_MESSAGE_BYTES = 1024 * 1024

ARGON_ITERATIONS = 3
ARGON_LANES = 4
ARGON_MEMORY_KIB = 64 * 1024

_MAGIC = b"VF"
_VERSION = 1
_FLAG_ZLIB = 1
_SALT_POSITION_KEY = hashlib.sha256(b"VEILFORGE2/salt-positions").digest()
_NONCE_HEADER = bytes(12)
_NONCE_BODY = bytes(11) + b"\x01"


def keyed_positions(key: bytes, population: int, count: int, exclude: np.ndarray | None = None) -> np.ndarray:
    """Return ``count`` distinct indices below ``population`` in a key-dependent order.

    The order is the first-occurrence order of an AES-CTR keystream reduced modulo
    ``population``, so a shorter request is always a prefix of a longer one and the
    result does not depend on library random number generators.
    """
    available = population - (0 if exclude is None else len(exclude))
    if count > available:
        raise CapacityError("The image does not have enough room.")
    stream = Cipher(algorithms.AES(key), modes.CTR(bytes(16))).encryptor()
    chosen = np.empty(0, dtype=np.int64)
    while chosen.size < count:
        draw = max(1024, (count - chosen.size) * 2)
        raw = np.frombuffer(stream.update(bytes(draw * 8)), dtype="<u8")
        merged = np.concatenate([chosen, (raw % np.uint64(population)).astype(np.int64)])
        _, first = np.unique(merged, return_index=True)
        merged = merged[np.sort(first)]
        if exclude is not None:
            merged = merged[~np.isin(merged, exclude)]
        chosen = merged
    return chosen[:count]


def capacity_for_slots(slots: int) -> int:
    """Largest stored body (before the tag) for a carrier with ``slots`` one-bit slots.

    At most half of the slots are ever used.
    """
    body = (slots // 2 - SALT_BITS - HEADER_BITS) // 8 - TAG_BYTES
    return max(0, min(body, MAX_MESSAGE_BYTES))


def _derive(password: str, salt: bytes) -> tuple[bytes, bytes]:
    secret = unicodedata.normalize("NFC", password).encode("utf-8")
    material = Argon2id(
        salt=salt, length=64, iterations=ARGON_ITERATIONS, lanes=ARGON_LANES, memory_cost=ARGON_MEMORY_KIB
    ).derive(secret)
    return material[:32], material[32:]


def _to_bits(data: bytes) -> np.ndarray:
    return np.unpackbits(np.frombuffer(data, dtype=np.uint8))


def _from_bits(bits: np.ndarray) -> bytes:
    return np.packbits(bits).tobytes()


def seal(message: str, password: str, slots: int) -> tuple[np.ndarray, np.ndarray]:
    """Encrypt ``message`` and return (positions, bits) to write into the carrier."""
    if len(password) < MIN_PASSWORD_LENGTH:
        raise ValueError(f"The password must be at least {MIN_PASSWORD_LENGTH} characters long.")
    if not message:
        raise ValueError("The message is empty.")
    data = message.encode("utf-8")
    if len(data) > MAX_MESSAGE_BYTES:
        raise CapacityError("Messages are limited to 1 MB.")
    flags = 0
    packed = zlib.compress(data, 9)
    if len(packed) < len(data):
        data, flags = packed, _FLAG_ZLIB
    capacity = capacity_for_slots(slots)
    if len(data) > capacity:
        raise CapacityError(
            f"The message needs {len(data):,} bytes but this image holds only {capacity:,} bytes."
        )

    salt = os.urandom(SALT_BYTES)
    aes_key, position_key = _derive(password, salt)
    cipher = AESGCM(aes_key)
    header = cipher.encrypt(_NONCE_HEADER, _MAGIC + struct.pack(">BBI", _VERSION, flags, len(data)), None)
    body = cipher.encrypt(_NONCE_BODY, data, header)

    salt_positions = keyed_positions(_SALT_POSITION_KEY, slots, SALT_BITS)
    payload = header + body
    payload_positions = keyed_positions(position_key, slots, len(payload) * 8, exclude=salt_positions)
    return (
        np.concatenate([salt_positions, payload_positions]),
        np.concatenate([_to_bits(salt), _to_bits(payload)]),
    )


def unseal(read_bits, password: str, slots: int) -> str:
    """Recover a message. ``read_bits(positions)`` returns the carrier bits there."""
    if slots < 2 * (SALT_BITS + HEADER_BITS + TAG_BYTES * 8) or not password:
        raise ExtractionError()
    salt_positions = keyed_positions(_SALT_POSITION_KEY, slots, SALT_BITS)
    aes_key, position_key = _derive(password, _from_bits(read_bits(salt_positions)))
    cipher = AESGCM(aes_key)

    header_positions = keyed_positions(position_key, slots, HEADER_BITS, exclude=salt_positions)
    header = _from_bits(read_bits(header_positions))
    try:
        plain = cipher.decrypt(_NONCE_HEADER, header, None)
    except InvalidTag:
        raise ExtractionError() from None
    version, flags, length = struct.unpack(">BBI", plain[2:])
    if plain[:2] != _MAGIC or version != _VERSION or length > capacity_for_slots(slots):
        raise ExtractionError()

    positions = keyed_positions(
        position_key, slots, HEADER_BITS + (length + TAG_BYTES) * 8, exclude=salt_positions
    )
    try:
        data = cipher.decrypt(_NONCE_BODY, _from_bits(read_bits(positions[HEADER_BITS:])), header)
        if flags & _FLAG_ZLIB:
            inflater = zlib.decompressobj()
            data = inflater.decompress(data, MAX_MESSAGE_BYTES)
            if not inflater.eof:
                raise ExtractionError()
        return data.decode("utf-8")
    except (InvalidTag, zlib.error, UnicodeDecodeError):
        raise ExtractionError() from None
