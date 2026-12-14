"""Format-independent hide / extract operations."""

from __future__ import annotations

import os
import uuid
from dataclasses import dataclass, replace
from pathlib import Path

from .. import crypto
from ..errors import CapacityError, ExtractionError, ImageError, VeilForgeError
from ..images import MAX_FILE_BYTES, format_for_extension, open_image
from .files import safe_filename
from .jpeg import JpegCarrier
from .raster import RasterCarrier


@dataclass(frozen=True)
class CarrierInfo:
    format: str
    width: int
    height: int
    mode: str
    capacity: int
    output_formats: list[str]
    notes: list[str]


@dataclass(frozen=True)
class EmbedResult:
    path: Path
    format: str
    message_bytes: int  # size of the hidden message or file
    capacity: int
    attached: bool = False


def _load(path: str | os.PathLike, for_writing: bool):
    image = open_image(path)
    fmt = image.format
    if fmt == "MPO":
        if for_writing:
            raise ImageError(
                "This is a multi-picture JPEG; writing to it would discard the extra pictures."
            )
        fmt = "JPEG"
    if image.info.get("vf_frames", 1) > 1 and image.format != "MPO":
        raise ImageError("Animated or multi-page images are not supported for hidden messages.")
    if fmt == "JPEG":
        if image.mode not in ("RGB", "L"):
            raise ImageError("Only RGB and greyscale JPEG images are supported.")
        return JpegCarrier(Path(path)), image
    return RasterCarrier(image), image


def inspect_carrier(path: str | os.PathLike) -> CarrierInfo:
    carrier, image = _load(path, for_writing=True)
    return CarrierInfo(
        format=image.format,
        width=image.width,
        height=image.height,
        mode=image.mode,
        capacity=crypto.capacity_for_slots(carrier.slots),
        output_formats=carrier.output_formats(),
        notes=list(carrier.notes),
    )


def _refuse_overwrite(destination: Path, *inputs: Path) -> None:
    for path in inputs:
        if destination.exists() and path.exists() and os.path.samefile(path, destination):
            raise VeilForgeError("Choose a different output file; an input file is never overwritten.")


def _temp_beside(destination: Path) -> Path:
    return destination.with_name(f".vf_{uuid.uuid4().hex}{destination.suffix}")


def _write_pixels(source: Path, destination: Path, seal, matches) -> tuple[str, int]:
    """Embed into the pixels, read the result back and only then put it in place."""
    carrier, _ = _load(source, for_writing=True)
    fmt = format_for_extension(destination)
    if fmt not in carrier.output_formats():
        allowed = ", ".join(carrier.output_formats())
        raise ImageError(f"This image can only be saved as: {allowed}.")

    positions, bits = seal(carrier.slots)
    carrier.write_bits(positions, bits)

    temp = _temp_beside(destination)
    try:
        carrier.save(temp, fmt)
        try:
            verified = matches(temp)
        except ExtractionError:
            verified = False
        if not verified:
            raise VeilForgeError("Verification failed: the saved image did not return the hidden content.")
        os.replace(temp, destination)
    finally:
        temp.unlink(missing_ok=True)
    return fmt, crypto.capacity_for_slots(carrier.slots)


def embed(source: str | os.PathLike, destination: str | os.PathLike, message: str, password: str) -> EmbedResult:
    """Hide ``message`` in a copy of ``source``.

    The output is written to a temporary file, read back and compared with the
    message before it replaces ``destination``.
    """
    source, destination = Path(source), Path(destination)
    _refuse_overwrite(destination, source)
    fmt, capacity = _write_pixels(
        source, destination,
        lambda slots: crypto.seal(message, password, slots),
        lambda temp: reveal(temp, password).text == message,
    )
    return EmbedResult(destination, fmt, len(message.encode("utf-8")), capacity)


def _read_secret(path: Path) -> bytes:
    if not path.is_file():
        raise VeilForgeError(f"File not found: {path.name}")
    size = path.stat().st_size
    if not size:
        raise VeilForgeError("The file to hide is empty.")
    if size > crypto.MAX_ATTACHED_BYTES:
        raise CapacityError("Files are limited to 200 MB.")
    return path.read_bytes()


def embed_file(
    source: str | os.PathLike,
    destination: str | os.PathLike,
    secret: str | os.PathLike,
    password: str,
    attach: bool = False,
) -> EmbedResult:
    """Hide the file ``secret`` in a copy of the image ``source``.

    By default it goes into the pixels, which limits its size. With ``attach`` the image is
    copied unchanged and the encrypted file is appended to it: any size up to 200 MB, but
    easy to notice.
    """
    source, destination, secret = Path(source), Path(destination), Path(secret)
    _refuse_overwrite(destination, source, secret)
    content = _read_secret(secret)
    name = safe_filename(secret.name)

    def matches(temp: Path) -> bool:
        found = reveal(temp, password)
        return found.name == name and found.data == content

    if not attach:
        fmt, capacity = _write_pixels(
            source, destination, lambda slots: crypto.seal_file(name, content, password, slots), matches
        )
        return EmbedResult(destination, fmt, len(content), capacity)

    image = open_image(source)
    fmt = "JPEG" if image.format == "MPO" else image.format
    if format_for_extension(destination) != fmt:
        raise ImageError(f"Attaching keeps the image as it is, so save it as {fmt}.")
    blob = crypto.seal_attachment(name, content, password)
    if source.stat().st_size + len(blob) > MAX_FILE_BYTES:
        raise CapacityError("The image and the file together would be larger than 256 MB.")
    temp = _temp_beside(destination)
    try:
        with open(temp, "wb") as handle:
            handle.write(source.read_bytes())
            handle.write(blob)
        if not matches(temp):
            raise VeilForgeError("Verification failed: the saved image did not return the file.")
        os.replace(temp, destination)
    finally:
        temp.unlink(missing_ok=True)
    return EmbedResult(destination, fmt, len(content), crypto.MAX_ATTACHED_BYTES, attached=True)


def reveal(path: str | os.PathLike, password: str) -> crypto.Secret:
    """Return the hidden message or file, or raise ExtractionError.

    An attached file is looked for first, as it is the last thing added to an image.
    """
    path = Path(path)
    secret = None
    if path.is_file() and path.stat().st_size <= MAX_FILE_BYTES:
        try:
            secret = crypto.unseal_attachment(path.read_bytes(), password)
        except ExtractionError:
            pass
    if secret is None:
        try:
            carrier, _ = _load(path, for_writing=False)
        except ImageError as exc:
            if "not supported" in str(exc):
                raise ExtractionError() from exc
            raise
        secret = crypto.unseal(carrier.read_bits, password, carrier.slots)
    if secret.name is not None:
        secret = replace(secret, name=safe_filename(secret.name))
    return secret


def extract(path: str | os.PathLike, password: str) -> str:
    """Return the hidden text message, or raise ExtractionError."""
    secret = reveal(path, password)
    if secret.text is None:
        raise VeilForgeError("This image holds a hidden file, not a text message.")
    return secret.text
