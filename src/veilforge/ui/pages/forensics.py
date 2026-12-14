from __future__ import annotations

from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QGridLayout, QHBoxLayout, QLineEdit, QTabWidget, QVBoxLayout, QWidget

from ...core.forensics import (
    DISCLAIMER, VERDICT_CONFIRMED, VERDICT_NONE, VERDICT_SUSPECTED, VERIFIED_TITLE, verify_payload,
)
from ...services import workers
from .. import theme
from ..widgets import (
    Columns, HeatMap, Histogram, HudCard, ImageView, KeyValues, Notice, PasswordField, StatTile, button, card,
    column, icon_label, label, load_preview,
)
from .analysis_base import AnalysisPage

_CHANNEL_COLOURS = {
    "Red": "#ff5470", "Green": "#14e38a", "Blue": "#38b6ff", "Cyan": "#22d3ee", "Magenta": "#e879f9",
    "Yellow": "#facc15",
}
_CHECKS = (
    ("forensics", "Integrity", "SHA-256 fingerprint and file structure"),
    ("metadata", "Metadata", "EXIF, GPS position and text fields"),
    ("bitplane", "Statistics", "Entropy, colour channels, chi-square and RS analysis"),
    ("document", "Hidden content", "Appended data and embedded file signatures"),
)


# verdict -> (colour, what it means)
_VERDICTS = {
    VERDICT_CONFIRMED: (theme.DANGER, "Confirmed by the file's structure or by your password."),
    VERDICT_SUSPECTED: (theme.WARNING, "Suspicious patterns only. This is not proof of hidden data."),
    VERDICT_NONE: (theme.TEXT, "This does not mean the image is clean. Hidden data can go undetected."),
}


def _clear(layout) -> None:
    while layout.count():
        widget = layout.takeAt(0).widget()
        if widget:
            widget.hide()
            widget.deleteLater()


class ForensicsPage(AnalysisPage):
    def __init__(self, state, navigate):
        super().__init__(
            state, "Image Forensics", "Structure, hidden-data indicators, statistics and integrity hash."
        )
        self.empty, inner = card("Checks performed on every image", "shield")
        grid = QGridLayout()
        grid.setSpacing(14)
        for index, (icon, title, text) in enumerate(_CHECKS):
            line = QHBoxLayout()
            picture = icon_label(icon, 30)
            line.addWidget(picture)
            line.addWidget(column(label(title.upper(), "cardTitle"), label(text, "muted", wrap=True), spacing=1), 1)
            grid.addLayout(line, index // 2, index % 2)
        inner.addLayout(grid)
        self.body.addWidget(self.empty)

        self.results = QWidget()
        layout = QVBoxLayout(self.results)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)

        preview_card, inner = card("Image preview", "image")
        self.preview = ImageView(minimum=190)
        inner.addWidget(self.preview, 1)
        self.properties = KeyValues()
        inner.addWidget(self.properties)

        tiles = QWidget()
        grid = QGridLayout(tiles)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setSpacing(4)
        self.risk = StatTile("Risk indicator")
        self.risk_note = label("", "muted", wrap=True)
        self.risk.layout().addWidget(self.risk_note)
        self.format = StatTile("Format")
        self.dimensions = StatTile("Dimensions")
        self.entropy = StatTile("File entropy (bits/byte)")
        grid.addWidget(self.risk, 0, 0, 1, 3)
        for index, tile in enumerate((self.format, self.dimensions, self.entropy)):
            grid.addWidget(tile, 1, index)

        hash_card, inner = card("SHA-256", "lock")
        line = QHBoxLayout()
        self.sha = QLineEdit()
        self.sha.setObjectName("hash")
        self.sha.setReadOnly(True)
        self.copy_button = button(
            "Copy", lambda: QGuiApplication.clipboard().setText(self.sha.text()), icon="copy")
        line.addWidget(self.sha, 1)
        line.addWidget(self.copy_button)
        inner.addLayout(line)

        verify_card, inner = card("Verify a VEILFORGE message", "shield")
        inner.addWidget(label(
            "A small encrypted message or file cannot be found by statistics alone. If you have its password, "
            "this confirms it is there. Its content is not displayed.", "muted", wrap=True))
        self.password = PasswordField("Password of the hidden content")
        self.password.changed.connect(self._update_verify)
        self.password.edit.returnPressed.connect(self.verify)
        inner.addWidget(self.password)
        self.verify_button = button("Verify payload", self.verify, icon="lock")
        row_verify = QHBoxLayout()
        row_verify.addWidget(self.verify_button)
        row_verify.addStretch()
        inner.addLayout(row_verify)
        self.verify_status = Notice()
        inner.addWidget(self.verify_status)
        self.verifying = False
        self.shown_result = None

        disclaimer = Notice()
        disclaimer.show_message(DISCLAIMER, "warning")
        layout.addWidget(Columns(preview_card, column(tiles, hash_card, verify_card, disclaimer), (2, 3)))

        self.tabs = QTabWidget()
        self.tabs.setMinimumHeight(380)
        findings = QWidget()
        self.findings = QVBoxLayout(findings)
        self.findings.setContentsMargins(10, 10, 10, 10)
        self.findings.setSpacing(2)
        self.tabs.addTab(findings, "Findings")
        channels = QWidget()
        self.channels = QGridLayout(channels)
        self.channels.setContentsMargins(14, 14, 14, 14)
        self.tabs.addTab(channels, "Colour channels")
        entropy = QWidget()
        inner = QVBoxLayout(entropy)
        inner.setContentsMargins(14, 14, 14, 14)
        inner.addWidget(label("Entropy per block: dark is uniform, bright is random or highly detailed.", "muted", True))
        self.heatmap = HeatMap()
        inner.addWidget(self.heatmap, 1)
        self.tabs.addTab(entropy, "Entropy map")
        layout.addWidget(self.tabs)

        row = QHBoxLayout()
        row.addWidget(button("Create report…", lambda: navigate("reports"), primary=True, icon="reports"))
        row.addWidget(button("View bit planes", lambda: navigate("bitplane"), icon="bitplane"))
        row.addWidget(button("View metadata", lambda: navigate("metadata"), icon="metadata"))
        row.addStretch()
        layout.addLayout(row)

        self.body.addWidget(self.results)
        self.body.addStretch()
        self.results.hide()

    def refresh(self, analysis) -> None:
        result = analysis.result
        tint, note = _VERDICTS[result.verdict]
        self.risk.set_value(result.verdict, tint)
        self.risk_note.setText(note)
        flagged = result.verdict != VERDICT_NONE
        self.risk.set_tint(tint if flagged else None, 0.6 if flagged else 0.0)
        if result is not self.shown_result:
            self.shown_result = result
            self.password.clear()
            self.verify_status.hide()
        if any(f.title == VERIFIED_TITLE for f in result.findings):
            self.verify_status.show_message(
                "Verified: this file holds VEILFORGE content. Open Extract Message to recover it.", "success")
        self._update_verify()
        self.format.set_value(f"{result.format} {result.mode}")
        self.dimensions.set_value(f"{result.width}×{result.height}")
        self.entropy.set_value(f"{result.file_entropy:.3f}")
        self.sha.setText(result.sha256)
        self.sha.setCursorPosition(0)
        self.sha.setToolTip(result.sha256)
        self.preview.set_pixmap(load_preview(str(result.path)))
        self.properties.set_rows([
            ("Name", result.path.name),
            ("File size", f"{result.size:,} bytes"),
            ("Channels", ", ".join(channel["channel"] for channel in result.channels)),
            ("Metadata", f"{len(result.metadata)} fields"),
            ("GPS", "Position recorded" if result.location else "None recorded"),
            ("Analysed", result.analysed_at),
        ])

        _clear(self.findings)
        for finding in result.findings:
            accent = theme.SEVERITY[finding.severity.label]
            frame = HudCard(accent, glow=0.25, hover=True)
            inner = QVBoxLayout(frame)
            inner.setContentsMargins(20, 14, 18, 14)
            inner.setSpacing(5)
            header = QHBoxLayout()
            header.addWidget(label(finding.title, "cardTitle", wrap=True), 1)
            tag = label(f"{finding.severity.label} severity · {finding.confidence.value}".upper())
            tag.setStyleSheet(
                f"color: {accent}; border: 1px solid {accent}; border-radius: 3px; padding: 2px 8px;"
                f"font-family: '{theme.DISPLAY_FONT}'; font-size: 9pt;")
            header.addWidget(tag)
            inner.addLayout(header)
            inner.addWidget(label(finding.evidence, "keyValue", wrap=True, selectable=True))
            inner.addWidget(label(finding.explanation, "muted", wrap=True))
            self.findings.addWidget(frame)
        if not result.findings:
            self.findings.addWidget(
                label("No indicators were found by these checks. This does not show the image is safe.", wrap=True)
            )
        for check in result.skipped:
            self.findings.addWidget(label(f"Not checked: {check}", "muted", wrap=True))
        self.findings.addStretch()

        _clear(self.channels)
        for index, channel in enumerate(result.channels):
            name = channel["channel"]
            caption = (
                f"{name.upper()}  mean {channel['mean']}  std {channel['std_dev']}  entropy {channel['entropy']}"
                f"  LSB-plane entropy {result.lsb_entropy[name]}/8"
            )
            chart = Histogram(caption, channel["histogram"], _CHANNEL_COLOURS.get(name, theme.MUTED))
            self.channels.addWidget(chart, index, 0)
        self.heatmap.set_values(result.entropy_map)
        self.empty.hide()
        self.results.show()

    def _update_verify(self) -> None:
        self.verify_button.setEnabled(bool(self.password.text()) and not self.verifying)

    def verify(self) -> None:
        if self.verifying or not self.password.text() or not self.state.analysis:
            return
        result, password = self.state.analysis.result, self.password.text()
        self.verifying = True
        self._update_verify()
        self.verify_status.show_message("Checking the password against the file…")

        def done(finding):
            self.verifying = False
            self._update_verify()
            if result is not self.state.analysis.result:
                return  # another image was analysed meanwhile
            if finding is None:
                self.verify_status.show_message(
                    "Not confirmed: there is no VEILFORGE content here, or the password is wrong.", "warning")
                return
            self.password.clear()
            self.state.confirm_payload(finding)

        def failed(message):
            self.verifying = False
            self._update_verify()
            self.verify_status.show_message(message, "error")

        workers.run(lambda: verify_payload(result, password), done, failed)

    def _started(self) -> None:
        self.empty.hide()
        self.results.hide()
        super()._started()

    def _failed(self, message: str) -> None:
        self.empty.show()
        super()._failed(message)
