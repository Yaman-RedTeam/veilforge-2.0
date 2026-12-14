"""DCT-coefficient carrier for JPEG.

The quantised coefficients are edited directly, so the image is never
recompressed. Only AC coefficients other than 0 and 1 are used; replacing their
least significant bit never creates a 0 or 1, so the set of usable positions is
the same before and after embedding.
"""

from __future__ import annotations

import tempfile
from pathlib import Path

import jpeglib
import numpy as np

from ..errors import ImageError
from ..images import ascii_path

_COMPONENTS = ("Y", "Cb", "Cr")


class JpegCarrier:
    """Load only files that have already been decoded successfully by Pillow."""

    def __init__(self, path: Path):
        self.notes = ["The hidden data does not survive re-saving, resizing or social media upload."]
        with ascii_path(".jpg", source=path) as temp:
            try:
                self.jpeg = jpeglib.read_dct(str(temp))
                self.components = {
                    name: np.array(getattr(self.jpeg, name), dtype=np.int16)
                    for name in _COMPONENTS
                    if getattr(self.jpeg, name) is not None
                }
                self.jpeg.qt  # read the quantisation tables while the file exists
                self.jpeg.markers
                if getattr(self.jpeg, "progressive_mode", False):
                    self.notes.append("Progressive JPEG: the output is saved as baseline JPEG (same image data).")
            except Exception as exc:
                raise ImageError("The JPEG coefficient data could not be read.") from exc
        self.coefficients = np.concatenate([c.reshape(-1) for c in self.components.values()])
        usable = (self.coefficients != 0) & (self.coefficients != 1)
        usable[::64] = False  # DC coefficient of every 8x8 block
        self.index = np.flatnonzero(usable)
        self.slots = int(self.index.size)

    def output_formats(self) -> list[str]:
        return ["JPEG"]

    def read_bits(self, positions: np.ndarray) -> np.ndarray:
        return (self.coefficients[self.index[positions]] & 1).astype(np.uint8)

    def write_bits(self, positions: np.ndarray, bits: np.ndarray) -> None:
        where = self.index[positions]
        self.coefficients[where] = (self.coefficients[where] & ~1) | bits.astype(np.int16)

    def save(self, path: Path, fmt: str = "JPEG") -> None:
        offset = 0
        for name, original in self.components.items():
            updated = self.coefficients[offset : offset + original.size].reshape(original.shape)
            setattr(self.jpeg, name, updated)
            offset += original.size
        with ascii_path(".jpg") as temp:
            if not tempfile.gettempdir().isascii():
                tempfile.tempdir = str(temp.parent)  # the library writes its own temp copy
            self.jpeg.write_dct(str(temp))
            Path(path).write_bytes(temp.read_bytes())
