import json

import pytest
from PIL import ExifTags, Image
from PySide6.QtWidgets import QApplication

from veilforge.core.forensics import analyze
from veilforge.core.reports import default_name, render_html, write_report

PAYLOAD = "<script>alert(1)</script>"


@pytest.fixture(scope="module")
def qapp():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def result(make_image):
    exif = Image.Exif()
    exif[0x013B] = PAYLOAD
    gps = exif.get_ifd(ExifTags.IFD.GPSInfo)
    gps.update({1: "N", 2: (24.0, 28.0, 0.0), 3: "E", 4: (39.0, 36.0, 36.0)})
    return analyze(make_image("private-name.jpg", exif=exif))


def test_json(result, tmp_path):
    path = write_report(result, tmp_path / "r.json", "json")
    data = json.loads(path.read_text(encoding="utf-8"))
    assert data["developer"] == "DEVELOPED BY YAMAN.REDTEAM"
    assert data["file"]["sha256"] == result.sha256
    assert data["assessment"]["disclaimer"]


def test_html_escapes_untrusted_metadata(result):
    text = render_html(result)
    assert PAYLOAD not in text and "&lt;script&gt;" in text
    assert "DEVELOPED BY YAMAN.REDTEAM" in text and "data:image/png;base64," in text


def test_redacted_reports_hide_identifying_details(result, tmp_path):
    for fmt in ("html", "json"):
        text = write_report(result, tmp_path / f"r.{fmt}", fmt, redact=True, thumbnail=False).read_text("utf-8")
        for secret in ("private-name", "24.466667", "alert(1)", str(result.path.parent)):
            assert secret not in text
    assert "private-name" not in default_name(result, "pdf", redact=True)
    assert "private-name" in default_name(result, "pdf")


def test_pdf(qapp, result, tmp_path):
    from PySide6.QtPdf import QPdfDocument

    path = write_report(result, tmp_path / "r.pdf", "pdf")
    assert path.read_bytes().startswith(b"%PDF")
    document = QPdfDocument()
    document.load(str(path))
    assert document.pageCount() >= 1
    text = "".join(document.getAllText(i).text() for i in range(document.pageCount()))
    assert "YAMAN.REDTEAM" in text and "Assessment" in text and "File structure" in text
    assert result.sha256 in text  # the hash must survive copy and paste unbroken


def test_cannot_overwrite_the_image(result):
    with pytest.raises(ValueError):
        write_report(result, result.path, "json")
