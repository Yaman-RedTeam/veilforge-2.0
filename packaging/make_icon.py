"""Render the application icon (build/veilforge.ico) from the logo in the source."""

import io
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PIL import Image  # noqa: E402
from PySide6.QtCore import QBuffer, QIODevice  # noqa: E402
from PySide6.QtGui import QGuiApplication  # noqa: E402

from veilforge.ui import icons  # noqa: E402

app = QGuiApplication([])
buffer = QBuffer()
buffer.open(QIODevice.OpenModeFlag.WriteOnly)
icons.logo(256).save(buffer, "PNG")
image = Image.open(io.BytesIO(bytes(buffer.data())))
target = ROOT / "build" / "veilforge.ico"
target.parent.mkdir(exist_ok=True)
image.save(target, sizes=[(s, s) for s in (16, 24, 32, 48, 64, 128, 256)])
print("Wrote", target)
