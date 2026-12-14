"""Least-significant-bit carrier for lossless formats (PNG, BMP, TIFF).

Bits are stored in colour channels only (never alpha). A sample is changed by
+1 or -1 (LSB matching), which avoids the pairs-of-values artefact of plain LSB
replacement.
"""

from __future__ import annotations

import os
from pathlib import Path

import numpy as np
from PIL import Image, PngImagePlugin

from ..errors import ImageError

# mode -> number of channels that carry data
_COLOUR_CHANNELS = {"L": 1, "LA": 1, "RGB": 3, "RGBA": 3, "CMYK": 4}


class RasterCarrier:
    def __init__(self, image: Image.Image):
        self.source_format = image.format
        self.info = dict(image.info)
        self.exif = image.getexif()
        self.notes: list[str] = []
        mode = image.mode
        if mode == "P":
            target = "RGBA" if "transparency" in image.info else "RGB"
            image = image.convert(target)
            self.notes.append(f"Palette image: the output is saved as {target}.")
        elif mode == "1":
            image = image.convert("L")
            self.notes.append("1-bit image: the output is saved as 8-bit greyscale.")
        elif mode not in _COLOUR_CHANNELS:
            raise ImageError(
                f"Images in {mode} mode (for example 16-bit) are not supported for hiding messages."
            )
        if image.info.get("transparency") is not None and image.mode in ("RGB", "L"):
            self.notes.append("The single-colour transparency setting is not kept in the output.")
        self.mode = image.mode
        self.pixels = np.array(image, dtype=np.uint8)
        if self.pixels.ndim == 2:
            self.pixels = self.pixels[:, :, None]
        self.channels = _COLOUR_CHANNELS[self.mode]
        self.slots = self.pixels.shape[0] * self.pixels.shape[1] * self.channels

    def output_formats(self) -> list[str]:
        if self.mode in ("LA", "RGBA"):
            formats = ["PNG", "TIFF"]  # BMP would lose the alpha channel
        elif self.mode == "CMYK":
            formats = ["TIFF"]
        else:
            formats = ["PNG", "BMP", "TIFF"]
        if self.source_format in formats:
            formats.remove(self.source_format)
            formats.insert(0, self.source_format)
        return formats

    def read_bits(self, positions: np.ndarray) -> np.ndarray:
        flat = self.pixels[:, :, : self.channels].reshape(-1)
        return flat[positions] & 1

    def write_bits(self, positions: np.ndarray, bits: np.ndarray) -> None:
        flat = self.pixels[:, :, : self.channels].reshape(-1).copy()
        values = flat[positions].astype(np.int16)
        change = (values & 1) != bits
        step = (np.frombuffer(os.urandom(len(positions)), dtype=np.uint8) & 1).astype(np.int16) * 2 - 1
        step[values == 0] = 1
        step[values == 255] = -1
        values[change] += step[change]
        flat[positions] = values.astype(np.uint8)
        height, width = self.pixels.shape[:2]
        self.pixels[:, :, : self.channels] = flat.reshape(height, width, self.channels)

    def save(self, path: Path, fmt: str) -> None:
        data = self.pixels[:, :, 0] if self.pixels.shape[2] == 1 else self.pixels
        image = Image.frombytes(self.mode, (data.shape[1], data.shape[0]), data.tobytes())
        options: dict = {}
        if self.info.get("dpi"):
            options["dpi"] = tuple(float(v) for v in self.info["dpi"])
        if fmt in ("PNG", "TIFF") and self.info.get("icc_profile"):
            options["icc_profile"] = self.info["icc_profile"]
        if fmt == "PNG":
            if len(self.exif):
                options["exif"] = self.exif.tobytes()
            text = PngImagePlugin.PngInfo()
            for key, value in self.info.items():
                if isinstance(value, str) and not key.startswith("vf_"):
                    text.add_text(key, value)
            options["pnginfo"] = text
        elif fmt == "TIFF":
            compression = self.info.get("compression", "raw")
            lossless = {"raw", "tiff_lzw", "tiff_adobe_deflate", "tiff_deflate", "packbits"}
            options["compression"] = compression if compression in lossless else "tiff_adobe_deflate"
        image.save(path, format=fmt, **options)
