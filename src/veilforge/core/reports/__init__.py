"""JSON, HTML and PDF forensic reports.

``write_report`` needs a running QGuiApplication for PDF output only.
"""

from __future__ import annotations

import base64
import html
import io
import json
import os
import uuid
from pathlib import Path

from ..forensics import DISCLAIMER, AnalysisResult
from ..images import open_image

FORMATS = ("pdf", "html", "json")

_STYLE = """
body { font-family: 'Segoe UI', Arial, sans-serif; color: #17201c; background: #ffffff; }
h1 { color: #05603e; margin-bottom: 0; }
h2 { color: #05603e; border-bottom: 1px solid #9bcab5; }
.brand { font-weight: bold; color: #047857; }
table { border-collapse: collapse; width: 100%; }
th { background: #e7f3ed; text-align: left; }
th, td { border: 1px solid #c5d8ce; padding: 4px 8px; vertical-align: top; }
td { word-wrap: break-word; word-break: break-all; }
.High { color: #b91c1c; font-weight: bold; } .Medium { color: #b45309; font-weight: bold; }
.Low { color: #1d4ed8; font-weight: bold; } .Info { color: #4b5563; }
.note { background: #fff7e6; border: 1px solid #e9c46a; padding: 8px; }
"""


def _table(header: list[str], rows: list[list], classes: list[str] | None = None) -> str:
    """Build a table; every cell is escaped because metadata is untrusted."""
    out = ["<table width='100%' cellspacing='0' cellpadding='4' border='1'><tr>"]
    out += [f"<th>{html.escape(h)}</th>" for h in header]
    out.append("</tr>")
    for number, row in enumerate(rows):
        out.append("<tr>")
        for column, cell in enumerate(row):
            css = f" class='{html.escape(classes[number])}'" if classes and column == 0 else ""
            out.append(f"<td{css}>{html.escape(str(cell))}</td>")
        out.append("</tr>")
    out.append("</table>")
    return "".join(out)


def _thumbnail(path: Path) -> str:
    image = open_image(path).convert("RGB")
    image.thumbnail((360, 360))
    buffer = io.BytesIO()
    image.save(buffer, "PNG")  # re-encoding drops all metadata
    return base64.b64encode(buffer.getvalue()).decode("ascii")


def render_html(result: AnalysisResult, redact: bool = False, thumbnail: bool = True) -> str:
    data = result.to_dict(redact)
    file = data["file"]
    parts = [
        "<!DOCTYPE html><html lang='en'><head><meta charset='utf-8'>",
        "<meta http-equiv='Content-Security-Policy' content=\"default-src 'none'; img-src data:; "
        "style-src 'unsafe-inline'\">",
        f"<title>VEILFORGE 2.0 forensic report</title><style>{_STYLE}</style></head><body>",
        "<h1>VEILFORGE 2.0 — Forensic Report</h1>",
        "<p class='brand'>DEVELOPED BY YAMAN.REDTEAM</p>",
        f"<p>Analysed {html.escape(data['analysed_at'])}"
        + (" · identifying details redacted" if redact else "")
        + "</p>",
        "<h2>Assessment</h2>",
        f"<p><b>Result: {html.escape(data['assessment']['verdict'])}</b><br>"
        f"Highest finding severity: {html.escape(data['assessment']['risk_indicators'])}</p>",
        f"<p class='note'>{html.escape(DISCLAIMER)}</p>",
    ]
    if thumbnail:
        try:
            parts.append(f"<p><img alt='Image preview' src='data:image/png;base64,{_thumbnail(result.path)}'></p>")
        except Exception:  # the source may have moved since the analysis
            parts.append("<p>No preview: the source image could not be re-read.</p>")
    parts.append("<h2>File details</h2>")
    parts.append(_table(["Property", "Value"], [[k.replace("_", " "), v] for k, v in file.items()]))

    parts.append("<h2>Findings</h2>")
    if data["findings"]:
        keys = ("severity", "confidence", "title", "evidence", "explanation")
        parts.append(_table(
            [k.title() for k in keys],
            [[f[k] for k in keys] for f in data["findings"]],
            classes=[f["severity"] for f in data["findings"]],
        ))
    else:
        parts.append("<p>No indicators were found by these checks. This does not show the image is safe.</p>")
    if data["checks_skipped"]:
        parts.append("<h2>Checks not performed</h2>")
        parts.append(_table(["Check"], [[c] for c in data["checks_skipped"]]))

    parts.append("<h2>Colour channels</h2>")
    keys = ("channel", "mean", "std_dev", "min", "max", "entropy")
    rows = [[c[k] for k in keys] + [data["lsb_plane_entropy"].get(c["channel"], "")] for c in data["channels"]]
    parts.append(_table(["Channel", "Mean", "Std dev", "Min", "Max", "Entropy", "LSB plane entropy"], rows))

    parts.append("<h2>Metadata</h2>")
    if data["metadata"]:
        parts.append(_table(["Group", "Name", "Value"], [[m["group"], m["name"], m["value"]] for m in data["metadata"]]))
    else:
        parts.append("<p>No metadata found.</p>")

    parts.append("<h2>File structure</h2>")
    segments = data["structure"]
    if segments:
        parts.append(_table(["Segment", "Offset", "Length"], [[s["name"], s["offset"], s["length"]] for s in segments[:200]]))
        if len(segments) > 200:
            parts.append(f"<p>{len(segments) - 200} more segments are listed in the JSON report.</p>")
    else:
        parts.append("<p>No structure information.</p>")
    parts.append("<p class='brand'>DEVELOPED BY YAMAN.REDTEAM</p></body></html>")
    return "".join(parts)


def _write_pdf(document_html: str, path: Path) -> None:
    from PySide6.QtCore import QMarginsF, QSizeF
    from PySide6.QtGui import QFont, QGuiApplication, QPageLayout, QPageSize, QPdfWriter, QTextDocument

    if QGuiApplication.instance() is None:
        raise RuntimeError("PDF reports need a running Qt application.")
    writer = QPdfWriter(str(path))
    writer.setPageSize(QPageSize(QPageSize.PageSizeId.A4))
    writer.setPageMargins(QMarginsF(14, 14, 14, 14), QPageLayout.Unit.Millimeter)
    writer.setResolution(96)
    writer.setTitle("VEILFORGE 2.0 forensic report")
    writer.setCreator("VEILFORGE 2.0 - DEVELOPED BY YAMAN.REDTEAM")
    document = QTextDocument()
    font = QFont("Segoe UI")
    font.setPointSize(9)
    document.setDefaultFont(font)
    document.setDefaultStyleSheet(_STYLE)
    document.setHtml(document_html)
    document.setPageSize(QSizeF(writer.width(), writer.height()))
    document.print_(writer)


def _breakable(data: str) -> str:
    """Let Qt wrap long hashes and paths, which its table layout cannot break."""
    import re

    def split(match: re.Match) -> str:
        text = match.group(1)
        return ">" + re.sub(r"[^\s&<>]{72}(?=[^\s&<>])", lambda m: m.group(0) + " ", text) + "<"

    return re.sub(r">([^<>]{72,})<", split, data) if len(data) < 5_000_000 else data


def default_name(result: AnalysisResult, extension: str, redact: bool = False) -> str:
    stem = "image" if redact else "".join(c if c.isalnum() or c in "-_ " else "_" for c in result.path.stem)[:60]
    stamp = result.analysed_at.replace("-", "").replace(":", "").replace(" UTC", "").replace(" ", "-")
    return f"veilforge-{stem}-{stamp}.{extension}"


def write_report(
    result: AnalysisResult, destination: str | os.PathLike, fmt: str, redact: bool = False, thumbnail: bool = True
) -> Path:
    destination = Path(destination)
    if fmt not in FORMATS:
        raise ValueError(f"Unknown report format: {fmt}")
    if destination.exists() and result.path.exists() and os.path.samefile(destination, result.path):
        raise ValueError("A report cannot overwrite the analysed image.")
    destination.parent.mkdir(parents=True, exist_ok=True)
    temp = destination.with_name(f".vf_{uuid.uuid4().hex}.{fmt}")
    try:
        if fmt == "json":
            temp.write_text(json.dumps(result.to_dict(redact), indent=2, ensure_ascii=False), encoding="utf-8")
        elif fmt == "html":
            temp.write_text(render_html(result, redact, thumbnail), encoding="utf-8")
        else:
            _write_pdf(_breakable(render_html(result, redact, thumbnail)), temp)
        os.replace(temp, destination)
    finally:
        temp.unlink(missing_ok=True)
    return destination
