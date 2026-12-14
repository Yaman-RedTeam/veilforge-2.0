"""Safe image opening and file helpers shared by steganography and forensics."""

from __future__ import annotations

import ctypes
import os
import tempfile
import uuid
import warnings
from contextlib import contextmanager
from pathlib import Path

from PIL import Image

from .errors import ImageError

SUPPORTED_FORMATS = ("PNG", "BMP", "JPEG", "TIFF")
EXTENSIONS = {
    "PNG": (".png",),
    "BMP": (".bmp", ".dib"),
    "JPEG": (".jpg", ".jpeg", ".jpe", ".jfif"),
    "TIFF": (".tif", ".tiff"),
}
FILE_FILTER = "Images (*.png *.bmp *.jpg *.jpeg *.tif *.tiff)"
MAX_PIXELS = 40_000_000
MAX_FILE_BYTES = 256 * 1024 * 1024


def format_for_extension(path: str | os.PathLike) -> str | None:
    suffix = Path(path).suffix.lower()
    return next((fmt for fmt, exts in EXTENSIONS.items() if suffix in exts), None)


def open_image(path: str | os.PathLike, max_pixels: int = MAX_PIXELS) -> Image.Image:
    """Open and fully decode an image, identified by content rather than extension.

    The returned image is detached from the file. Its ``format`` is one of
    SUPPORTED_FORMATS, or "MPO" for multi-picture JPEG files.
    """
    path = Path(path)
    if not path.is_file():
        raise ImageError(f"File not found: {path.name}")
    if path.stat().st_size > MAX_FILE_BYTES:
        raise ImageError("The file is larger than the 256 MB limit.")
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", Image.DecompressionBombWarning)
            with Image.open(path) as image:
                fmt = image.format
                if fmt not in SUPPORTED_FORMATS and fmt != "MPO":
                    raise ImageError(f"Unsupported image format: {fmt}. Use PNG, BMP, JPEG or TIFF.")
                width, height = image.size
                if width * height > max_pixels:
                    raise ImageError(
                        f"The image is {width}x{height}, above the {max_pixels // 1_000_000} megapixel limit."
                    )
                frames = getattr(image, "n_frames", 1)
                image.load()
                loaded = image.copy()
                loaded.info = dict(image.info)
    except ImageError:
        raise
    except Image.DecompressionBombError as exc:
        raise ImageError("The image dimensions are too large to open safely.") from exc
    except Exception as exc:  # Pillow raises many types for malformed input
        raise ImageError("The file could not be read as an image. It may be damaged.") from exc
    loaded.format = fmt
    loaded.info["vf_frames"] = frames
    return loaded


def _ascii_temp_dir() -> Path:
    """A writable temporary directory whose path is pure ASCII."""
    candidate = tempfile.gettempdir()
    if candidate.isascii():
        return Path(candidate)
    if os.name == "nt":
        buffer = ctypes.create_unicode_buffer(1024)
        if ctypes.windll.kernel32.GetShortPathNameW(candidate, buffer, 1024) and buffer.value.isascii():
            return Path(buffer.value)
        fallback = Path(os.environ.get("PUBLIC", r"C:\Users\Public")) / "VeilForgeTemp"
        if str(fallback).isascii():
            fallback.mkdir(parents=True, exist_ok=True)
            return fallback
    raise ImageError("No temporary folder with a plain ASCII path is available.")


@contextmanager
def ascii_path(suffix: str, source: str | os.PathLike | None = None):
    """Yield a temporary ASCII path (optionally a copy of ``source``).

    The JPEG coefficient library cannot open paths with non-ASCII characters.
    """
    temp = _ascii_temp_dir() / f"vf_{uuid.uuid4().hex}{suffix}"
    try:
        if source is not None:
            temp.write_bytes(Path(source).read_bytes())
        yield temp
    finally:
        temp.unlink(missing_ok=True)
