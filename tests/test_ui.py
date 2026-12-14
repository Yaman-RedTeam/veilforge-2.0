"""Drive the real widgets: every button is clicked and its effect checked."""

import os
import sys
import time

import pytest
from conftest import PASSWORD
from PIL import Image, ImageDraw
from PySide6.QtCore import QMimeData, QPoint, QPointF, Qt, QUrl
from PySide6.QtGui import QDropEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QCheckBox, QFileDialog, QMessageBox, QPushButton, QScrollArea

from veilforge.services import workers
from veilforge.services.settings import Settings
from veilforge.ui.app import create_application
from veilforge.ui.main_window import NAVIGATION, MainWindow


@pytest.fixture(scope="module")
def app():
    return create_application(["test"])


@pytest.fixture
def window(app, tmp_path, monkeypatch):
    errors = []  # exceptions raised inside Qt slots must fail the test
    monkeypatch.setattr(sys, "excepthook", lambda kind, value, trace: errors.append(repr(value)))
    monkeypatch.setenv("VEILFORGE_DATA_DIR", str(tmp_path / "appdata"))
    settings = Settings()
    settings.report_dir = tmp_path / "reports"
    main = MainWindow(settings)
    main.show()
    yield main
    wait(lambda: not workers.busy())
    main.close()
    main.deleteLater()
    assert not errors, errors


def wait(condition, timeout=30.0):
    end = time.time() + timeout
    while not condition():
        assert time.time() < end, "timed out"
        QApplication.processEvents()
        time.sleep(0.01)


def click(widget):
    assert widget.isEnabled(), f"button '{widget.text()}' is disabled"
    # Like a user, scroll a button that is below the fold into view first.
    area = widget.parentWidget()
    while area is not None and not isinstance(area, QScrollArea):
        area = area.parentWidget()
    if area is not None:
        area.ensureWidgetVisible(widget)
        QApplication.processEvents()
    # A checkbox only reacts on its indicator and text, not on the empty space beside them.
    where = QPoint(8, widget.height() // 2) if isinstance(widget, QCheckBox) else QPoint()
    QTest.mouseClick(widget, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, where)


def answer_save(monkeypatch, path):
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *a, **k: (str(path), ""))


def analyse(window, path):
    window.state.analysis = None
    window.analyse(str(path))
    wait(lambda: window.state.analysis is not None)


def test_navigation_and_branding(window):
    for key, title in NAVIGATION:
        click(window.nav_buttons[key])
        assert window.stack.currentWidget() is window.pages[key], title
    assert "DEVELOPED BY YAMAN.REDTEAM" in window.windowTitle()
    window.navigate("dashboard")
    for key, tile in window.pages["dashboard"].actions.items():
        window.navigate("dashboard")
        click(tile)
        assert window.stack.currentWidget() is window.pages[key]


def test_hide_then_extract(window, make_image, tmp_path, monkeypatch):
    source = make_image("cover.png")
    hide = window.pages["hide"]
    window.navigate("hide")
    assert not hide.hide_button.isEnabled()
    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *a, **k: (str(source), ""))
    click(hide.drop.browse_button)
    assert hide.info.capacity > 0
    hide.message.setPlainText("meet at 9")
    hide.password.edit.setText(PASSWORD)
    hide.confirm.edit.setText("different")
    assert not hide.hide_button.isEnabled() and "match" in hide.hint.text()
    hide.confirm.edit.setText(PASSWORD)
    click(hide.password.toggle)
    assert hide.password.edit.echoMode() == hide.password.edit.EchoMode.Normal

    target = tmp_path / "secret"  # no extension: the app must add one
    answer_save(monkeypatch, target)
    click(hide.hide_button)
    wait(lambda: not hide.running)
    assert hide.notice.kind == "success", hide.notice.text()
    assert (tmp_path / "secret.png").is_file()
    assert hide.password.text() == "" and hide.message.toPlainText() == ""
    assert window.state.counts["hidden"] == 1
    assert all(PASSWORD not in text and "meet at" not in text for _, text in window.state.activity)

    opened = []
    monkeypatch.setattr("veilforge.ui.widgets.QDesktopServices.openUrl", lambda url: opened.append(url))
    click(hide.folder_button)
    assert opened
    click(hide.analyse_button)
    wait(lambda: window.state.analysis is not None)
    assert window.stack.currentWidget() is window.pages["forensics"]

    page = window.pages["extract"]
    window.navigate("extract")
    data = QMimeData()
    data.setUrls([QUrl.fromLocalFile(str(tmp_path / "secret.png"))])
    page.drop.dropEvent(QDropEvent(
        QPointF(5, 5), Qt.DropAction.CopyAction, data, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier
    ))
    page.password.edit.setText("wrong password")
    click(page.extract_button)
    wait(lambda: not page.running)
    assert page.notice.kind == "error" and not page.copy_button.isEnabled()
    page.password.edit.setText(PASSWORD)
    click(page.extract_button)
    wait(lambda: not page.running)
    assert page.output.toPlainText() == "meet at 9"
    click(page.copy_button)
    assert QApplication.clipboard().text() == "meet at 9"
    answer_save(monkeypatch, tmp_path / "message.txt")
    click(page.save_button)
    assert (tmp_path / "message.txt").read_text("utf-8") == "meet at 9"
    click(page.clear_button)
    assert page.output.toPlainText() == ""


def test_bad_files_show_errors(window, tmp_path):
    junk = tmp_path / "junk.png"
    junk.write_bytes(b"nope")
    hide = window.pages["hide"]
    hide.load(str(junk))
    assert hide.notice.kind == "error" and hide.info is None
    forensics = window.pages["forensics"]
    window.analyse(str(junk))
    wait(lambda: not window.state.analysing)
    assert forensics.notice.kind == "error" and forensics.drop.isEnabled()


def test_forensics_bitplane_metadata(window, make_image, tmp_path, monkeypatch):
    exif = Image.Exif()
    exif[0x010F] = "UnitCam"
    source = make_image("photo.jpg", exif=exif.tobytes())
    source.write_bytes(source.read_bytes() + b"PK\x03\x04\x14\x00\x00\x00\x08\x00" + bytes(40) + b"tail")
    analyse(window, source)
    forensics = window.pages["forensics"]
    assert forensics.results.isVisible() and len(forensics.sha.text()) == 64
    click(forensics.copy_button)
    assert QApplication.clipboard().text() == forensics.sha.text()
    for index in range(forensics.tabs.count()):
        forensics.tabs.setCurrentIndex(index)
        forensics.tabs.currentWidget().grab()
    buttons = {b.text(): b for b in forensics.results.findChildren(QPushButton)}
    for text, key in (("Create report…", "reports"), ("View bit planes", "bitplane"), ("View metadata", "metadata")):
        window.navigate("forensics")
        click(buttons[text])
        assert window.stack.currentWidget() is window.pages[key]

    planes = window.pages["bitplane"]
    window.navigate("bitplane")
    seen = set()
    for name in ("Red", "Green", "Blue"):
        planes.channel.setCurrentText(name)
        for bit in range(8):
            click(planes.bits.button(bit))
            seen.add(planes.plane.tobytes())
    assert len(seen) > 8
    answer_save(monkeypatch, tmp_path / "plane")
    click(planes.save_button)
    assert set(Image.open(tmp_path / "plane.png").getextrema()) <= {0, 255}

    metadata = window.pages["metadata"]
    window.navigate("metadata")
    assert metadata.structure.rowCount() > 3
    metadata.filter.setText("unitcam")
    click(metadata.copy_button)
    assert QApplication.clipboard().text() == "EXIF\tMake\tUnitCam"


def test_reports_and_settings(window, make_image, tmp_path, monkeypatch):
    reports = window.pages["reports"]
    window.navigate("reports")
    assert not reports.export_buttons["pdf"].isEnabled() and not reports.open_button.isEnabled()
    click(reports.analyse_button)
    assert window.stack.currentWidget() is window.pages["forensics"]
    analyse(window, make_image("a.png"))
    window.navigate("reports")
    for fmt in ("pdf", "html", "json"):
        answer_save(monkeypatch, tmp_path / "reports" / f"veilforge-test.{fmt}")
        click(reports.export_buttons[fmt])
        assert reports.notice.kind == "success", reports.notice.text()
    assert reports.list.count() == 3
    click(reports.refresh_button)
    reports.list.setCurrentRow(0)
    opened = []
    monkeypatch.setattr("veilforge.ui.widgets.QDesktopServices.openUrl", lambda url: opened.append(url))
    click(reports.open_button)
    click(reports.folder_button)
    assert len(opened) == 2
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: QMessageBox.StandardButton.No)
    click(reports.delete_button)
    assert reports.list.count() == 3
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: QMessageBox.StandardButton.Yes)
    reports.list.setCurrentRow(0)
    click(reports.delete_button)
    assert reports.list.count() == 2

    settings = window.pages["settings"]
    window.navigate("settings")
    click(settings.redact)
    assert window.state.settings.redact and reports.redact.isChecked()
    click(settings.thumbnail)
    assert not reports.thumbnail.isChecked()
    click(settings.animations)
    assert not Settings().animations
    other = tmp_path / "elsewhere"
    monkeypatch.setattr(QFileDialog, "getExistingDirectory", lambda *a, **k: str(other))
    click(settings.browse_button)
    assert window.state.settings.report_dir == other and reports.list.count() == 0
    click(settings.reset_button)
    assert not settings.redact.isChecked() and settings.animations.isChecked()


def test_about_dialogs(window, monkeypatch):
    shown = []
    monkeypatch.setattr("veilforge.ui.pages.about.TextDialog.exec", lambda self: shown.append(self.windowTitle()))
    window.navigate("about")
    click(window.pages["about"].license_button)
    click(window.pages["about"].notices_button)
    assert shown == ["Licence", "Third-party notices"]


@pytest.mark.parametrize("flat", [True, False])
def test_risk_indicator_for_an_image_made_by_hide_message(window, make_image, tmp_path, monkeypatch, flat):
    if flat:  # screenshot-like: the statistics can notice the embedding
        source = tmp_path / "graphic.png"
        image = Image.new("RGB", (640, 480), (245, 246, 250))
        ImageDraw.Draw(image).rectangle((0, 0, 640, 60), fill=(32, 41, 64))
        image.save(source)
        before = "Potential Steganography Detected"
    else:  # photo-like: they cannot, so only the password confirms it
        source = make_image("photo.png")
        before = "No Suspicious Indicators Detected"

    hide = window.pages["hide"]
    window.navigate("hide")
    hide.load(str(source))
    hide.message.setPlainText("meet at 9")
    hide.password.edit.setText(PASSWORD)
    hide.confirm.edit.setText(PASSWORD)
    answer_save(monkeypatch, tmp_path / "hidden.png")
    click(hide.hide_button)
    wait(lambda: not hide.running)
    click(hide.analyse_button)
    wait(lambda: window.state.analysis is not None)

    page = window.pages["forensics"]
    assert page.risk.value.text() == before
    if not flat:
        assert "does not mean the image is clean" in page.risk_note.text()
    sha = page.sha.text()
    assert not page.verify_button.isEnabled()

    page.password.edit.setText("wrong password")
    click(page.verify_button)
    wait(lambda: not page.verifying)
    assert page.verify_status.kind == "warning" and page.risk.value.text() == before

    page.password.edit.setText(PASSWORD)
    click(page.verify_button)
    wait(lambda: not page.verifying)
    assert page.risk.value.text() == "Hidden Data Detected"
    assert page.password.text() == "" and page.sha.text() == sha
    assert all(PASSWORD not in text and "meet at" not in text for _, text in window.state.activity)

    extract = window.pages["extract"]
    window.navigate("extract")
    extract.load(str(tmp_path / "hidden.png"))
    extract.password.edit.setText(PASSWORD)
    click(extract.extract_button)
    wait(lambda: not extract.running)
    assert extract.output.toPlainText() == "meet at 9"


@pytest.mark.parametrize("attach", [False, True])
def test_hide_and_recover_a_file(window, make_image, tmp_path, monkeypatch, attach):
    secret = tmp_path / "voice note.mp3"
    secret.write_bytes(bytes(range(256)) * (8 if not attach else 2000) + b"end")
    hide = window.pages["hide"]
    window.navigate("hide")
    hide.load(str(make_image("cover.png")))
    click(hide.file_mode)
    assert "Choose a file" in hide.hint.text() and not hide.hide_button.isEnabled()
    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *a, **k: (str(secret), ""))
    click(hide.secret_drop.browse_button)
    hide.password.edit.setText(PASSWORD)
    hide.confirm.edit.setText(PASSWORD)
    if attach:
        click(hide.attach_method)
        assert "anyone inspecting the file can tell" in hide.method_note.text()
    assert hide.hide_button.isEnabled(), hide.hint.text()
    answer_save(monkeypatch, tmp_path / "carrier")
    click(hide.hide_button)
    wait(lambda: not hide.running)
    assert hide.notice.kind == ("warning" if attach else "success"), hide.notice.text()
    assert hide.secret is None and hide.password.text() == ""
    assert all("voice note" not in text for _, text in window.state.activity)

    page = window.pages["extract"]
    window.navigate("extract")
    page.load(str(tmp_path / "carrier.png"))
    page.password.edit.setText(PASSWORD)
    click(page.extract_button)
    wait(lambda: not page.running)
    assert "voice note.mp3" in page.output.toPlainText() and "Audio" in page.output.toPlainText()
    assert page.save_button.text() == "Save file…" and not page.copy_button.isEnabled()
    assert not (tmp_path / "saved.mp3").exists()  # nothing is written until asked
    answer_save(monkeypatch, tmp_path / "saved.mp3")
    click(page.save_button)
    assert (tmp_path / "saved.mp3").read_bytes() == secret.read_bytes()
    click(page.clear_button)
    assert page.found is None and page.save_button.text() == "Save as text…"


def test_a_file_too_big_for_the_pixels_is_offered_attachment(window, make_image, tmp_path):
    video = tmp_path / "clip.mp4"
    video.write_bytes(os.urandom(200_000))
    hide = window.pages["hide"]
    window.navigate("hide")
    hide.load(str(make_image("cover.png")))
    click(hide.file_mode)
    hide.load_secret(str(video))
    hide.password.edit.setText(PASSWORD)
    hide.confirm.edit.setText(PASSWORD)
    assert not hide.hide_button.isEnabled() and "Attach to the image file" in hide.hint.text()
    click(hide.attach_method)
    assert hide.hide_button.isEnabled()
    click(hide.text_mode)
    assert hide.content.currentIndex() == 0 and "Type a message" in hide.hint.text()
