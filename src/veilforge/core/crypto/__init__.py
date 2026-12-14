"""Key derivation, authenticated encryption and keyed position selection.

Payload layout in pixels (every bit is written to a password-dependent position):

    salt    16 bytes   random; stored at positions that depend only on carrier size
    header  24 bytes   AES-256-GCM of: "VF" | version | flags | uint32 length
    body    n+16 bytes AES-256-GCM of the content (header is associated data)

Version 1 content is a text message; version 2 is a file name and the file. A file too large for
the pixels can instead be appended to the image as body, header, salt.

There is no plaintext signature, so without the password a payload cannot be
identified by looking for a marker.
"""

from __future__ import annotations

import hashlib
import os
import struct
import unicodedata
import zlib
from dataclasses import dataclass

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
MAX_EMBEDDED_BYTES = 8 * 1024 * 1024  # a file hidden in the pixels
MAX_ATTACHED_BYTES = 200 * 1024 * 1024  # a file appended to the image

ARGON_ITERATIONS = 3
ARGON_LANES = 4
ARGON_MEMORY_KIB = 64 * 1024

_MAGIC = b"VF"
_VERSION_TEXT = 1
_VERSION_FILE = 2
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
    used = np.zeros(population, dtype=bool)
    if exclude is not None:
        used[exclude] = True
    chosen = np.empty(count, dtype=np.int64)
    filled = 0
    while filled < count:
        # Bounded blocks keep time and memory proportional to the request. The stream is
        # continuous, so the block size does not affect which positions come out.
        draw = max(1024, min((count - filled) * 2, 1 << 20))
        raw = np.frombuffer(stream.update(bytes(draw * 8)), dtype="<u8")
        block = (raw % np.uint64(population)).astype(np.int64)
        block = block[~used[block]]
        _, first = np.unique(block, return_index=True)
        fresh = block[np.sort(first)][: count - filled]
        used[fresh] = True
        chosen[filled : filled + fresh.size] = fresh
        filled += fresh.size
    return chosen


def capacity_for_slots(slots: int) -> int:
    """Largest stored body (before the tag) for a carrier with ``slots`` one-bit slots.

    At most half of the slots are ever used.
    """
    body = (slots // 2 - SALT_BITS - HEADER_BITS) // 8 - TAG_BYTES
    return max(0, min(body, MAX_EMBEDDED_BYTES))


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


@dataclass(frozen=True)
class Secret:
    """What was hidden: either ``text``, or a file's ``name`` and ``data``."""

    text: str | None = None
    name: str | None = None
    data: bytes | None = None


def _pack(data: bytes) -> tuple[int, bytes]:
    """Compress when it helps. Returns (flags, bytes to encrypt)."""
    sample = data[: 1024 * 1024]
    if len(data) > len(sample) and len(zlib.compress(sample, 1)) > 0.95 * len(sample):
        return 0, data  # media files are already compressed; do not spend time on them
    packed = zlib.compress(data, 9 if len(data) <= 4 * 1024 * 1024 else 6)
    return (_FLAG_ZLIB, packed) if len(packed) < len(data) else (0, data)


def _file_record(name: str, content: bytes) -> bytes:
    encoded = name.encode("utf-8")
    return struct.pack(">H", len(encoded)) + encoded + content


def packed_file_size(name: str, content: bytes) -> int:
    """Bytes a file takes up once packed, to compare with a carrier's capacity."""
    return len(_pack(_file_record(name, content))[1])


def _encrypt(data: bytes, flags: int, version: int, password: str) -> tuple[bytes, bytes, bytes, bytes]:
    """Return (salt, encrypted header, encrypted body, position key)."""
    salt = os.urandom(SALT_BYTES)
    aes_key, position_key = _derive(password, salt)
    cipher = AESGCM(aes_key)
    header = cipher.encrypt(_NONCE_HEADER, _MAGIC + struct.pack(">BBI", version, flags, len(data)), None)
    return salt, header, cipher.encrypt(_NONCE_BODY, data, header), position_key


def _check_password(password: str) -> None:
    if len(password) < MIN_PASSWORD_LENGTH:
        raise ValueError(f"The password must be at least {MIN_PASSWORD_LENGTH} characters long.")


def _scatter(data: bytes, flags: int, version: int, password: str, slots: int) -> tuple[np.ndarray, np.ndarray]:
    capacity = capacity_for_slots(slots)
    if len(data) > capacity:
        kind = "file" if version == _VERSION_FILE else "message"
        raise CapacityError(f"The {kind} needs {len(data):,} bytes but this image holds only {capacity:,} bytes.")
    salt, header, body, position_key = _encrypt(data, flags, version, password)
    salt_positions = keyed_positions(_SALT_POSITION_KEY, slots, SALT_BITS)
    payload = header + body
    payload_positions = keyed_positions(position_key, slots, len(payload) * 8, exclude=salt_positions)
    return (
        np.concatenate([salt_positions, payload_positions]),
        np.concatenate([_to_bits(salt), _to_bits(payload)]),
    )


def seal(message: str, password: str, slots: int) -> tuple[np.ndarray, np.ndarray]:
    """Encrypt ``message`` and return (positions, bits) to write into the carrier."""
    _check_password(password)
    if not message:
        raise ValueError("The message is empty.")
    data = message.encode("utf-8")
    if len(data) > MAX_MESSAGE_BYTES:
        raise CapacityError("Messages are limited to 1 MB.")
    flags = 0
    packed = zlib.compress(data, 9)
    if len(packed) < len(data):
        data, flags = packed, _FLAG_ZLIB
    return _scatter(data, flags, _VERSION_TEXT, password, slots)


def seal_file(name: str, content: bytes, password: str, slots: int) -> tuple[np.ndarray, np.ndarray]:
    """Like ``seal`` for a whole file and its name."""
    _check_password(password)
    flags, data = _pack(_file_record(name, content))
    return _scatter(data, flags, _VERSION_FILE, password, slots)


def seal_attachment(name: str, content: bytes, password: str) -> bytes:
    """An encrypted block to append to an image file: body, header, salt.

    The salt and header sit at the very end so the block is found without any plaintext marker.
    """
    _check_password(password)
    if len(content) > MAX_ATTACHED_BYTES:
        raise CapacityError("Attached files are limited to 200 MB.")
    flags, data = _pack(_file_record(name, content))
    salt, header, body, _ = _encrypt(data, flags, _VERSION_FILE, password)
    return b"".join((body, header, salt))


def _open_header(cipher: AESGCM, header: bytes) -> tuple[int, int, int]:
    try:
        plain = cipher.decrypt(_NONCE_HEADER, header, None)
    except InvalidTag:
        raise ExtractionError() from None
    version, flags, length = struct.unpack(">BBI", plain[2:])
    if plain[:2] != _MAGIC or version not in (_VERSION_TEXT, _VERSION_FILE):
        raise ExtractionError()
    return version, flags, length


def _open_body(cipher: AESGCM, body: bytes, header: bytes, version: int, flags: int) -> Secret:
    limit = MAX_MESSAGE_BYTES if version == _VERSION_TEXT else MAX_ATTACHED_BYTES + 0x10002
    try:
        data = cipher.decrypt(_NONCE_BODY, body, header)
        if flags & _FLAG_ZLIB:
            inflater = zlib.decompressobj()
            data = inflater.decompress(data, limit)
            if not inflater.eof:
                raise ExtractionError()
        if version == _VERSION_TEXT:
            return Secret(text=data.decode("utf-8"))
        (size,) = struct.unpack_from(">H", data)
        if 2 + size > len(data):
            raise ExtractionError()
        return Secret(name=data[2 : 2 + size].decode("utf-8"), data=data[2 + size :])
    except (InvalidTag, zlib.error, UnicodeDecodeError, struct.error):
        raise ExtractionError() from None


def unseal(read_bits, password: str, slots: int) -> Secret:
    """Recover what is in the pixels. ``read_bits(positions)`` returns the carrier bits there."""
    if slots < 2 * (SALT_BITS + HEADER_BITS + TAG_BYTES * 8) or not password:
        raise ExtractionError()
    salt_positions = keyed_positions(_SALT_POSITION_KEY, slots, SALT_BITS)
    aes_key, position_key = _derive(password, _from_bits(read_bits(salt_positions)))
    cipher = AESGCM(aes_key)

    header_positions = keyed_positions(position_key, slots, HEADER_BITS, exclude=salt_positions)
    header = _from_bits(read_bits(header_positions))
    version, flags, length = _open_header(cipher, header)
    if length > capacity_for_slots(slots):
        raise ExtractionError()
    positions = keyed_positions(
        position_key, slots, HEADER_BITS + (length + TAG_BYTES) * 8, exclude=salt_positions
    )
    return _open_body(cipher, _from_bits(read_bits(positions[HEADER_BITS:])), header, version, flags)


def unseal_attachment(blob: bytes, password: str) -> Secret:
    """Recover an attached file from the bytes of a whole image file."""
    overhead = SALT_BYTES + HEADER_BYTES + TAG_BYTES
    if len(blob) <= overhead or not password:
        raise ExtractionError()
    aes_key, _ = _derive(password, blob[-SALT_BYTES:])
    cipher = AESGCM(aes_key)
    end = len(blob) - SALT_BYTES - HEADER_BYTES
    header = blob[end : end + HEADER_BYTES]
    version, flags, length = _open_header(cipher, header)
    if version != _VERSION_FILE or length + TAG_BYTES > end:
        raise ExtractionError()
    return _open_body(cipher, blob[end - length - TAG_BYTES : end], header, version, flags)
