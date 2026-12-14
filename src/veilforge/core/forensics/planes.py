"""Bit-plane and colour-channel views of an image."""

from __future__ import annotations

import numpy as np
from PIL import Image


def channel_arrays(image: Image.Image) -> dict[str, np.ndarray]:
    """Return 8-bit arrays per channel, keyed by a readable name."""
    if image.mode in ("I", "F") or image.mode.startswith("I;16"):
        data = np.asarray(image, dtype=np.float64)
        span = float(data.max() - data.min()) or 1.0
        return {"Grey": ((data - data.min()) / span * 255).astype(np.uint8)}
    if image.mode in ("1", "L"):
        return {"Grey": np.array(image.convert("L"))}
    if image.mode == "LA":
        data = np.array(image)
        return {"Grey": data[:, :, 0], "Alpha": data[:, :, 1]}
    if image.mode == "CMYK":
        data = np.array(image)
        return {name: data[:, :, i] for i, name in enumerate(("Cyan", "Magenta", "Yellow", "Black"))}
    has_alpha = image.mode == "RGBA" or "transparency" in image.info
    data = np.array(image.convert("RGBA" if has_alpha else "RGB"))
    names = ("Red", "Green", "Blue", "Alpha")
    return {names[i]: data[:, :, i] for i in range(data.shape[2])}


def bit_plane(channel: np.ndarray, bit: int) -> np.ndarray:
    """Black-and-white image of one bit (0 = least significant)."""
    if not 0 <= bit <= 7:
        raise ValueError("bit must be between 0 and 7")
    return ((channel >> bit) & 1).astype(np.uint8) * 255
