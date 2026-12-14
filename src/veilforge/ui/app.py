"""Application start-up."""

from __future__ import annotations

import ctypes
import logging
import os
import sys
from logging.handlers import RotatingFileHandler

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import QApplication

from .. import APP_NAME, DEVELOPER, __version__
from ..services.settings import data_dir
from . import icons, theme
from .main_window import MainWindow


def create_application(argv: list[str]) -> QApplication:
    app = QApplication.instance() or QApplication(argv)
    app.setApplicationName(APP_NAME)
    app.setApplicationVersion(__version__)
    app.setOrganizationName(DEVELOPER)
    app.setStyle("Fusion")
    app.styleHints().setColorScheme(Qt.ColorScheme.Dark)
    palette = QPalette()
    roles = {
        QPalette.ColorRole.Window: theme.BG, QPalette.ColorRole.Base: theme.SURFACE,
        QPalette.ColorRole.AlternateBase: theme.SURFACE_2, QPalette.ColorRole.Button: theme.SURFACE_2,
        QPalette.ColorRole.Text: theme.TEXT, QPalette.ColorRole.WindowText: theme.TEXT,
        QPalette.ColorRole.ButtonText: theme.TEXT, QPalette.ColorRole.Highlight: theme.ACCENT_DARK,
        QPalette.ColorRole.HighlightedText: theme.TEXT, QPalette.ColorRole.PlaceholderText: theme.MUTED,
    }
    for role, colour in roles.items():
        palette.setColor(role, QColor(colour))
    app.setPalette(palette)
    app.setStyleSheet(theme.STYLE)
    app.setWindowIcon(icons.app_icon())
    return app


def _configure_logging() -> None:
    try:
        handler = RotatingFileHandler(data_dir() / "errors.log", maxBytes=200_000, backupCount=1, encoding="utf-8")
    except OSError:
        return
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    logger = logging.getLogger("veilforge")
    logger.addHandler(handler)
    logger.setLevel(logging.WARNING)
    sys.excepthook = lambda kind, value, trace: logger.error("Unhandled error", exc_info=(kind, value, trace))


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv if argv is None else argv
    if len(argv) == 3 and argv[1] == "--selftest":
        os.environ.setdefault("QT_QPA_PLATFORM", "windows")
        from ..selftest import run

        create_application(argv[:1])
        return run(argv[2])
    if os.name == "nt":  # give the taskbar our own icon rather than the interpreter's
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("YamanRedteam.VeilForge.2")
    _configure_logging()
    app = create_application(argv)
    window = MainWindow()
    screen = app.primaryScreen()
    if screen and screen.availableGeometry().height() < 960:
        window.showMaximized()  # laptops and scaled displays: use all the room
    else:
        window.show()
    return app.exec()
