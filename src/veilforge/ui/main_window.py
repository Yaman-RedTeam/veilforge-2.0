from __future__ import annotations

import ctypes

from PySide6.QtCore import QPoint, QPropertyAnimation, QThreadPool
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import (
    QGraphicsOpacityEffect, QHBoxLayout, QMainWindow, QStackedWidget, QVBoxLayout, QWidget,
)

from .. import APP_NAME, BRANDING
from ..services.settings import Settings
from ..services.state import AppState
from . import icons
from .art import Backdrop, TopRibbon
from .pages.about import AboutPage
from .pages.bitplane import BitPlanePage
from .pages.dashboard import DashboardPage
from .pages.extract import ExtractPage
from .pages.forensics import ForensicsPage
from .pages.hide import HidePage
from .pages.metadata import MetadataPage
from .pages.reports import ReportsPage
from .pages.settings import SettingsPage
from .sidebar import Sidebar

NAVIGATION = [
    ("dashboard", "Dashboard"), ("hide", "Hide Message"), ("extract", "Extract Message"),
    ("forensics", "Image Forensics"), ("bitplane", "Bit Plane"), ("metadata", "Metadata"),
    ("reports", "Reports"), ("settings", "Settings"), ("about", "About"),
]


def _tint_title_bar(window: QMainWindow) -> None:
    """Dark, emerald-edged native title bar. Colours need Windows 11; older versions ignore them."""
    if QGuiApplication.platformName() != "windows":
        return
    handle = int(window.winId())
    # DWM attribute -> value; colours are 0x00BBGGRR
    for attribute, value in ((20, 1), (34, 0x00334D12), (35, 0x000B0705), (36, 0x00EFF4EA)):
        data = ctypes.c_int(value)
        ctypes.windll.dwmapi.DwmSetWindowAttribute(
            ctypes.c_void_p(handle), attribute, ctypes.byref(data), ctypes.sizeof(data))


class MainWindow(QMainWindow):
    def __init__(self, settings: Settings | None = None):
        super().__init__()
        self.setWindowTitle(f"{APP_NAME} — {BRANDING}")
        self.setWindowIcon(icons.app_icon())
        self.setMinimumSize(980, 640)
        self._size_to_screen()
        self.state = AppState(settings or Settings())
        self._animation = None

        root = Backdrop()
        root.setObjectName("content")
        layout = QHBoxLayout(root)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self.sidebar = Sidebar(NAVIGATION, lambda: self.state.settings.animations)
        self.sidebar.navigate.connect(self.navigate)
        self.nav_buttons = self.sidebar.buttons

        self.stack = QStackedWidget()
        self.pages = {
            "dashboard": DashboardPage(self.state, self.navigate),
            "hide": HidePage(self.state, self.analyse),
            "extract": ExtractPage(self.state),
            "forensics": ForensicsPage(self.state, self.navigate),
            "bitplane": BitPlanePage(self.state),
            "metadata": MetadataPage(self.state),
            "reports": ReportsPage(self.state, self.navigate),
            "settings": SettingsPage(self.state, self.settings_changed),
            "about": AboutPage(),
        }
        for key, _ in NAVIGATION:
            self.pages[key].set_module(key)
            self.stack.addWidget(self.pages[key])

        right = QWidget()
        column = QVBoxLayout(right)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(0)
        column.addWidget(TopRibbon())
        column.addWidget(self.stack, 1)

        layout.addWidget(self.sidebar)
        layout.addWidget(right, 1)
        self.setCentralWidget(root)
        self.navigate("dashboard")
        self.state.log("Application started successfully.")

    def _size_to_screen(self) -> None:
        screen = QGuiApplication.primaryScreen()
        width, height = 1440, 900
        if screen:
            available = screen.availableGeometry()
            width = min(width, int(available.width() * 0.94))
            height = min(height, int(available.height() * 0.92))
        self.resize(width, height)

    def showEvent(self, event):
        super().showEvent(event)
        _tint_title_bar(self)

    def navigate(self, key: str) -> None:
        page = self.pages[key]
        self.sidebar.select(key)
        if self.stack.currentWidget() is page:
            return
        self._stop_animation()
        self.stack.setCurrentWidget(page)
        if self.state.settings.animations and self.isVisible():
            effect = QGraphicsOpacityEffect(page)
            page.setGraphicsEffect(effect)
            fade = QPropertyAnimation(effect, b"opacity", self)
            fade.setDuration(220)
            fade.setStartValue(0.0)
            fade.setEndValue(1.0)
            fade.finished.connect(self._stop_animation)
            slide = QPropertyAnimation(page, b"pos", self)
            slide.setDuration(220)
            slide.setStartValue(QPoint(0, 14))
            slide.setEndValue(QPoint(0, 0))
            self._animation = (fade, slide, page)
            fade.start()
            slide.start()

    def _stop_animation(self) -> None:
        if self._animation:
            fade, slide, page = self._animation
            self._animation = None
            fade.stop()
            slide.stop()
            page.move(0, 0)
            page.setGraphicsEffect(None)  # the effect is only needed while fading

    def analyse(self, path: str) -> None:
        self.navigate("forensics")
        self.state.analyse(path)

    def settings_changed(self) -> None:
        reports = self.pages["reports"]
        reports.load_defaults()
        reports.refresh_list()
        reports.refresh_preview()
        self.pages["dashboard"].ring.apply()

    def closeEvent(self, event):
        QThreadPool.globalInstance().waitForDone()  # never cut off a file being written
        super().closeEvent(event)
