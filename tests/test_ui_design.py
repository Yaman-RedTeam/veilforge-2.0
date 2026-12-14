"""Checks for the redesigned interface: layout at several sizes, and the controls it added."""

import pytest
from conftest import PASSWORD
from PIL import ExifTags, Image
from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QColor
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QScrollArea
from test_ui import analyse, app, click, wait, window  # noqa: F401  (shared fixtures and helpers)

from veilforge.services import workers
from veilforge.ui import theme
from veilforge.ui.effects import accent_of
from veilforge.ui.main_window import NAVIGATION

SIZES = [(980, 640), (1280, 720), (1600, 900)]


def settle(milliseconds=60):
    QTest.qWait(milliseconds)


@pytest.fixture
def photo(make_image):
    exif = Image.Exif()
    exif[0x010F] = "UnitCam"
    exif.get_ifd(ExifTags.IFD.GPSInfo).update({1: "N", 2: (1.0, 0.0, 0.0), 3: "E", 4: (1.0, 0.0, 0.0)})
    return make_image("a_rather_long_file_name_for_layout_checks_0123456789.jpg", exif=exif.tobytes())


def overflow(window, key):
    """Pixels by which a page is wider than its viewport."""
    scroll = window.pages[key].findChild(QScrollArea)
    return scroll.widget().width() - scroll.viewport().width()


@pytest.mark.parametrize("size", SIZES)
def test_no_page_overflows_sideways(window, photo, size):
    window.resize(*size)
    for key in ("hide", "extract"):
        window.pages[key].load(str(photo))
    analyse(window, photo)
    for key, title in NAVIGATION:
        window.navigate(key)
        settle()
        assert overflow(window, key) <= 0, f"{title} at {size}: {overflow(window, key)}px too wide"


@pytest.mark.parametrize("size", SIZES)
def test_sidebar_entries_never_overlap_or_leave_the_window(window, size):
    window.resize(*size)
    settle()
    sidebar = window.sidebar
    boxes = [window.nav_buttons[key].geometry() for key, _ in NAVIGATION]
    for above, below in zip(boxes, boxes[1:]):
        assert above.bottom() < below.top()
    assert sidebar.brand.geometry().bottom() < boxes[0].top()
    assert boxes[-1].bottom() < sidebar.height()


@pytest.mark.parametrize("animations", [True, False])
def test_highlight_follows_the_selected_entry(window, animations):
    window.state.settings.animations = animations
    for key, _ in reversed(NAVIGATION):
        window.navigate(key)
        wait(lambda: window.sidebar.indicator.geometry() == window.nav_buttons[key].geometry(), timeout=3)
    window.navigate("reports")
    window.navigate("hide")  # interrupting a running transition must still land correctly
    window.resize(1100, 660)
    wait(lambda: window.sidebar.indicator.geometry() == window.nav_buttons["hide"].geometry(), timeout=3)
    wait(lambda: window.pages["hide"].graphicsEffect() is None, timeout=3)
    assert window.pages["hide"].pos() == QPoint(0, 0)


def test_keyboard_shortcuts_navigate(window):
    window.activateWindow()
    for index, (key, _) in enumerate(NAVIGATION):
        assert window.nav_buttons[key].shortcut().toString() == f"Ctrl+{index + 1}"


def test_view_all_lists_the_whole_session(window, monkeypatch):
    seen = []
    monkeypatch.setattr("veilforge.ui.pages.dashboard.ActivityDialog.exec", lambda self: seen.append(self.list.count()))
    for number in range(9):
        window.state.log(f"Event {number}")
    click(window.pages["dashboard"].view_all_button)
    assert seen == [len(window.state.activity)] and seen[0] >= 10


def test_dashboard_cards_reach_every_module(window):
    dashboard = window.pages["dashboard"]
    assert set(dashboard.actions) == {"hide", "extract", "forensics", "bitplane", "metadata", "reports"}


def test_status_panel_reflects_background_work(window):
    import time

    status = window.sidebar.status
    assert status.texts()[0] == "System Ready"
    workers.run(lambda: time.sleep(0.6), lambda _: None, lambda _: None)
    wait(lambda: status.texts()[0] == "Working…", timeout=3)
    wait(lambda: status.texts()[0] == "System Ready", timeout=5)


def test_metadata_categories(window, photo):
    analyse(window, photo)
    window.navigate("metadata")
    page = window.pages["metadata"]
    click(page.chips["GPS"])
    click(page.copy_button)
    copied = QApplication.clipboard().text().splitlines()
    assert copied and all(line.startswith("GPS\t") for line in copied)
    page.filter.setText("latitude")
    click(page.copy_button)
    assert all("Latitude" in line for line in QApplication.clipboard().text().splitlines())
    page.filter.clear()
    click(page.chips["All"])
    click(page.copy_button)
    assert len(QApplication.clipboard().text().splitlines()) == page.table.rowCount()
    assert not page.chips["XMP"].isEnabled()


def test_bit_strip_selects_a_plane(window, photo):
    analyse(window, photo)
    window.navigate("bitplane")
    settle()
    page = window.pages["bitplane"]
    strip = page.strip
    for bit in (7, 3, 0):
        where = strip.cell(7 - bit).center().toPoint()
        QTest.mouseClick(strip, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, where)
        assert page.bits.checkedId() == bit and strip.current == bit
        assert f"bit {bit}" in page.caption.text()


def test_report_preview_follows_the_options(window, photo):
    reports = window.pages["reports"]
    analyse(window, photo)
    window.navigate("reports")
    settle()
    assert photo.name in reports.preview.toPlainText() and "UnitCam" in reports.preview.toPlainText()
    click(reports.redact)
    text = reports.preview.toPlainText()
    assert photo.name not in text and "[redacted]" in text


def test_hide_page_shows_file_information(window, make_image):
    page = window.pages["hide"]
    page.load(str(make_image("cover.png")))
    assert page.details.rows["Dimensions"] == "320 × 240" and page.details.rows["Format"] == "PNG"
    page.message.setPlainText("x" * 100)
    assert 0 < page.meter.fraction < 1
    page.password.edit.setText(PASSWORD)
    assert page.problem() == "The passwords do not match."


def test_progress_bar_runs_only_while_visible(window):
    page = window.pages["extract"]
    window.navigate("extract")
    page.progress.show()
    settle()
    assert page.progress.timer.isActive()
    page.progress.hide()
    assert not page.progress.timer.isActive()


def test_ring_animation_respects_the_setting(window):
    window.resize(1600, 900)
    window.navigate("dashboard")
    settle()
    ring = window.pages["dashboard"].ring
    assert ring.timer.isActive()
    window.navigate("settings")
    click(window.pages["settings"].animations)
    window.navigate("dashboard")
    settle()
    assert not ring.timer.isActive()


def test_dashboard_fits_a_maximized_laptop_window_without_scrolling(window):
    window.resize(1536, 785)  # 1920x1080 at 125 % scaling, less the taskbar and title bar
    window.navigate("dashboard")
    settle(150)
    scroll = window.pages["dashboard"].findChild(QScrollArea)
    assert scroll.verticalScrollBar().maximum() == 0
    assert window.pages["dashboard"].hero.height() == 188


@pytest.mark.parametrize("size", SIZES)
def test_banner_covers_its_space_without_stretching(window, size):
    window.resize(*size)
    window.navigate("dashboard")
    settle(150)
    hero = window.pages["dashboard"].hero
    assert not hero.image.isNull()
    assert hero.height() in (188, 220)
    part = hero.visible_part(hero.width(), hero.height())
    assert hero.image.rect().contains(part)  # fully covered: no blank space
    assert abs(part.width() / part.height() - hero.width() / hero.height()) < 0.02  # not stretched
    assert part.bottom() >= 430  # the subtitle is never cut


def shows(widget, tint, tolerance=48):
    """True when the widget's rendering contains pixels close to the given colour."""
    image = widget.grab().toImage()
    wanted = QColor(tint)
    hits = 0
    for x in range(0, image.width(), 2):
        for y in range(0, image.height(), 2):
            pixel = image.pixelColor(x, y)
            difference = (abs(pixel.red() - wanted.red()) + abs(pixel.green() - wanted.green())
                          + abs(pixel.blue() - wanted.blue()))
            hits += difference < tolerance
    return hits >= 6


def test_each_module_keeps_its_colour_in_the_sidebar_dashboard_and_page(window):
    window.state.settings.animations = False
    window.resize(1600, 900)
    cards = window.pages["dashboard"].actions
    for key, title in NAVIGATION:
        tint = theme.MODULE[key]
        assert window.pages[key].module_accent == tint, title
        assert shows(window.nav_buttons[key], tint), f"{title}: sidebar icon"
        if key in cards:
            window.navigate("dashboard")
            settle()
            assert shows(cards[key], tint), f"{title}: dashboard card"
        if key != "dashboard":
            window.navigate(key)
            settle()
            assert shows(window.pages[key].header_icon, tint), f"{title}: page header"


def test_cards_and_controls_on_a_page_follow_its_colour(window):
    hide = window.pages["hide"]
    assert accent_of(hide.drop) == theme.MODULE["hide"]
    assert theme.MODULE["hide"] in hide.styleSheet()
