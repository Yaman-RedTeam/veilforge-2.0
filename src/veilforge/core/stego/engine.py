"""Format-independent hide / extract operations."""

from __future__ import annotations

import os
import uuid
from dataclasses import dataclass
from pathlib import Path

from .. import crypto
from ..errors import ExtractionError, ImageError, VeilForgeError
from ..images import format_for_extension, open_image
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
    message_bytes: int
    capacity: int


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


def embed(source: str | os.PathLike, destination: str | os.PathLike, message: str, password: str) -> EmbedResult:
    """Hide ``message`` in a copy of ``source``.

    The output is written to a temporary file, read back and compared with the
    message before it replaces ``destination``.
    """
    source, destination = Path(source), Path(destination)
    if destination.exists() and source.exists() and os.path.samefile(source, destination):
        raise VeilForgeError("Choose a different output file; the original image is never overwritten.")
    carrier, _ = _load(source, for_writing=True)
    fmt = format_for_extension(destination)
    if fmt not in carrier.output_formats():
        allowed = ", ".join(carrier.output_formats())
        raise ImageError(f"This image can only be saved as: {allowed}.")

    positions, bits = crypto.seal(message, password, carrier.slots)
    carrier.write_bits(positions, bits)

    temp = destination.with_name(f".vf_{uuid.uuid4().hex}{destination.suffix}")
    try:
        carrier.save(temp, fmt)
        try:
            verified = extract(temp, password) == message
        except ExtractionError:
            verified = False
        if not verified:
            raise VeilForgeError("Verification failed: the saved image did not return the message.")
        os.replace(temp, destination)
    finally:
        temp.unlink(missing_ok=True)
    return EmbedResult(destination, fmt, len(message.encode("utf-8")), crypto.capacity_for_slots(carrier.slots))


def extract(path: str | os.PathLike, password: str) -> str:
    """Return the hidden message, or raise ExtractionError."""
    try:
        carrier, _ = _load(path, for_writing=False)
    except ImageError as exc:
        if "not supported" in str(exc):
            raise ExtractionError() from exc
        raise
    return crypto.unseal(carrier.read_bits, password, carrier.slots)
