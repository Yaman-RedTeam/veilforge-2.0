"""Render README screenshots from the real UI with generated, non-personal sample data.

Run from the project root:  python packaging/make_screenshots.py
"""

import io
import os
import shutil
import sys
import time
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
DEMO = ROOT / "build" / "demo"
OUT = Path(os.environ.get("VF_SHOT_DIR", ROOT / "docs" / "screenshots"))
SIZE = tuple(int(v) for v in os.environ.get("VF_SHOT_SIZE", "1600x900").split("x"))

import numpy as np  # noqa: E402
from PIL import ExifTags, Image, ImageDraw  # noqa: E402


def landscape(width=1280, height=800) -> Image.Image:
    """An original procedurally drawn scene."""
    y = np.linspace(0, 1, height)[:, None, None]
    sky = (np.array([14, 34, 52]) * (1 - y) + np.array([232, 148, 96]) * y) * np.ones((height, width, 3))
    image = Image.fromarray(sky.astype(np.uint8))
    draw = ImageDraw.Draw(image)
    draw.ellipse((860, 250, 1000, 390), fill=(255, 214, 140))
    rng = np.random.default_rng(4)
    for base, colour in ((470, (62, 78, 96)), (560, (34, 62, 62)), (660, (12, 34, 30))):
        points = [(x, base + int(rng.integers(-70, 60))) for x in range(0, width + 160, 160)]
        draw.polygon([(0, height), *points, (width, height)], fill=colour)
    noisy = np.asarray(image, dtype=np.float32) + rng.normal(0, 2.5, (height, width, 3))
    return Image.fromarray(np.clip(noisy, 0, 255).astype(np.uint8))


def main() -> None:
    shutil.rmtree(DEMO, ignore_errors=True)
    DEMO.mkdir(parents=True)
    OUT.mkdir(parents=True, exist_ok=True)
    os.environ["VEILFORGE_DATA_DIR"] = str(DEMO / "appdata")
    os.chdir(DEMO)

    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QApplication

    from veilforge.services import workers
    from veilforge.services.settings import Settings
    from veilforge.ui.app import create_application
    from veilforge.ui.main_window import MainWindow

    exif = Image.Exif()
    exif[0x010F] = "DemoCam"
    exif[0x0110] = "Sample 1"
    exif[0x0131] = "VEILFORGE demo generator"
    exif.get_ifd(ExifTags.IFD.GPSInfo).update({1: "N", 2: (0.0, 0.0, 30.0), 3: "E", 4: (0.0, 0.0, 30.0)})
    scene = landscape()
    scene.save("landscape.png")
    scene.save("sample.jpg", quality=90, exif=exif.tobytes())
    archive = io.BytesIO()
    with zipfile.ZipFile(archive, "w") as handle:
        handle.writestr("note.txt", "harmless demo attachment")
    with open("sample.jpg", "ab") as handle:
        handle.write(archive.getvalue())

    create_application(["screenshots"])
    settings = Settings()
    settings.report_dir = "Reports"
    settings.animations = False
    window = MainWindow(settings)
    window.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
    window.resize(*SIZE)
    window.show()

    def settle(condition=lambda: not workers.busy()):
        end = time.time() + 60
        while not condition() and time.time() < end:
            QApplication.processEvents()
            time.sleep(0.02)
        for _ in range(10):
            QApplication.processEvents()

    def shot(key):
        window.navigate(key)
        # wait for the page transition and the sliding highlight before grabbing
        settle(lambda: not workers.busy() and window._animation is None
               and window.sidebar.indicator.geometry() == window.nav_buttons[key].geometry())
        window.sidebar.status.refresh()
        window.grab().save(str(OUT / f"{key}.png"))

    hide = window.pages["hide"]
    hide.load("landscape.png")
    hide.message.setPlainText("The meeting moved to Thursday. Bring the blue folder.")
    hide.password.edit.setText("demo-password-123")
    hide.confirm.edit.setText("demo-password-123")
    shot("hide")
    hide.save_to("landscape_hidden.png")
    settle()

    extract = window.pages["extract"]
    extract.load("landscape_hidden.png")
    extract.password.edit.setText("demo-password-123")
    extract.run()
    settle()
    shot("extract")

    window.analyse("sample.jpg")
    settle(lambda: window.state.analysis is not None)
    shot("forensics")
    window.pages["forensics"].tabs.setCurrentIndex(1)
    window.grab().save(str(OUT / "channels.png"))
    for key in ("bitplane", "metadata"):
        shot(key)

    reports = window.pages["reports"]
    from veilforge.core.reports import default_name, write_report

    for fmt in ("pdf", "html", "json"):
        write_report(window.state.analysis.result, Path("Reports") / default_name(window.state.analysis.result, fmt), fmt)
        window.state.log(f"Created {fmt.upper()} report", "reports")
    reports.refresh_list()
    for key in ("reports", "dashboard", "about"):
        shot(key)
    settings.animations = True
    window.pages["settings"].load()
    shot("settings")
    window.close()
    print("Screenshots written to", OUT)


if __name__ == "__main__":
    main()
