import os

import numpy as np
import pytest
from PIL import Image

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QPA_FONTDIR", os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts"))

PASSWORD = "correct horse battery"


def natural_pixels(height=240, width=320, channels=3, seed=7):
    """Smooth gradients with mild noise: closer to a photo than pure noise."""
    rng = np.random.default_rng(seed)
    y, x = np.mgrid[0:height, 0:width]
    planes = [
        110 + 70 * np.sin(x / (23 + 5 * c)) + 50 * np.cos(y / (31 + 3 * c)) + rng.normal(0, 3, (height, width))
        for c in range(channels)
    ]
    data = np.clip(np.stack(planes, axis=2), 0, 255).astype(np.uint8)
    return data[:, :, 0] if channels == 1 else data


@pytest.fixture
def make_image(tmp_path):
    def build(name="carrier.png", mode="RGB", size=(320, 240), **save_options):
        channels = {"L": 1, "RGB": 3, "RGBA": 4, "LA": 2, "CMYK": 4}.get(mode, 3)
        pixels = natural_pixels(size[1], size[0], channels)
        if mode in ("L", "RGB", "RGBA", "LA", "CMYK"):
            image = Image.frombytes(mode, size, pixels.tobytes())
        else:
            image = Image.fromarray(natural_pixels(size[1], size[0])).convert(mode)
        path = tmp_path / name
        image.save(path, **save_options)
        return path

    return build
