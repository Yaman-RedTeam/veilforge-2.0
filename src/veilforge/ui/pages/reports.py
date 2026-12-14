from __future__ import annotations

from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QFile, QRectF, QSize, Qt
from PySide6.QtGui import QPainter
from PySide6.QtWidgets import (
    QFileDialog, QHBoxLayout, QListWidget, QListWidgetItem, QMessageBox, QPushButton, QSizePolicy, QTextBrowser,
)

from ...core.reports import default_name, render_html, write_report
from ...services import workers
from .. import icons, theme
from ..effects import Fader, body_font, colour, display_font, panel
from ..widgets import Columns, Notice, Page, Toggle, button, card, column, label, open_path

_FORMATS = {
    "pdf": ("document", "For sharing and printing"),
    "html": ("globe", "Opens in any browser"),
    "json": ("braces", "For scripts and tools"),
}


class FormatCard(QPushButton):
    def __init__(self, fmt: str):
        super().__init__(f"Export {fmt.upper()}…")
        self.fmt = fmt
        self.icon_name, self.description = _FORMATS[fmt]
        self.tint = theme.MODULE["reports"]
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip(self.description)
        self.setFixedHeight(104)
        self.setMinimumWidth(112)
        self.setStyleSheet("background: transparent; border: none;")
        self.fader = Fader(self)

    def sizeHint(self) -> QSize:
        return QSize(140, 104)

    def enterEvent(self, event):
        self.fader.to(1.0)
        super().enterEvent(event)

    def leaveEvent(self, event):
        self.fader.to(0.0)
        super().leaveEvent(event)

    def paintEvent(self, _event):
        painter = QPainter(self)
        enabled = self.isEnabled()
        hover = (self.fader.value or float(self.hasFocus())) if enabled else 0.0
        tint = self.tint if enabled else "#51665f"
        area = QRectF(self.rect()).adjusted(4, 4, -4, -4)
        panel(painter, area, tint, glow=(0.2 if enabled else 0.0) + hover, cut=12)
        painter.drawPixmap(int(area.center().x()) - 15, int(area.top()) + 10,
                           icons.pixmap(self.icon_name, 30, tint, 1.7))
        painter.setFont(display_font(11.5, spacing=0.5))
        painter.setPen(colour("#ffffff" if enabled else "#62786f"))
        painter.drawText(area.adjusted(0, 42, 0, -26), Qt.AlignmentFlag.AlignCenter, self.text())
        painter.setFont(body_font(8))
        painter.setPen(colour(theme.MUTED if enabled else "#4b605a"))
        if painter.fontMetrics().horizontalAdvance(self.description) > area.width() - 10:
            note = area.adjusted(5, 62, -5, -2)
        else:
            note = area.adjusted(5, 68, -5, -4)
        painter.drawText(note, Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap, self.description)


class ReportsPage(Page):
    def __init__(self, state, navigate):
        super().__init__("Reports", "Export the current analysis, and manage reports you have saved.")
        self.state = state
        self._preview_dirty = True

        self.notice = Notice()
        self.body.addWidget(self.notice)

        export_card, layout = card("Current analysis", "reports")
        self.summary = label("", "muted", wrap=True)
        layout.addWidget(self.summary)
        self.redact = Toggle("Redact names, paths, GPS and personal fields")
        self.redact.setToolTip("Redact file name, path, GPS position and personal metadata fields")
        self.thumbnail = Toggle("Include an image preview (PDF, HTML)")
        for toggle in (self.redact, self.thumbnail):
            toggle.toggled.connect(lambda _: self.refresh_preview())
            layout.addWidget(toggle)
        row = QHBoxLayout()
        row.setSpacing(2)
        self.export_buttons = {}
        for fmt in _FORMATS:
            widget = FormatCard(fmt)
            widget.clicked.connect(lambda _=False, f=fmt: self.export(f))
            self.export_buttons[fmt] = widget
            row.addWidget(widget)
        layout.addLayout(row)
        row = QHBoxLayout()
        self.analyse_button = button("Analyse an image", lambda: navigate("forensics"), icon="forensics")
        row.addWidget(self.analyse_button)
        row.addStretch()
        layout.addLayout(row)

        saved_card, layout = card("Saved reports", "folder")
        self.folder = label("", "mono", wrap=True, selectable=True)
        self.folder.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        layout.addWidget(self.folder)
        self.list = QListWidget()
        self.list.setMinimumHeight(150)
        self.list.itemSelectionChanged.connect(self.update_state)
        self.list.itemDoubleClicked.connect(lambda _: self.open_selected())
        layout.addWidget(self.list, 1)
        row = QHBoxLayout()
        self.open_button = button("Open", self.open_selected)
        self.delete_button = button("Recycle", self.delete_selected)
        self.delete_button.setToolTip("Move the selected report to the Recycle Bin")
        self.folder_button = button("Open folder", self.open_folder)
        self.refresh_button = button("Refresh", self.refresh_list)
        for widget in (self.open_button, self.delete_button):
            row.addWidget(widget)
        row.addStretch()
        row.addWidget(self.refresh_button)
        row.addWidget(self.folder_button)
        layout.addLayout(row)

        preview_card, layout = card("Report preview", "eye")
        self.preview = QTextBrowser()
        self.preview.setOpenLinks(False)
        self.preview.setMinimumHeight(420)
        layout.addWidget(self.preview, 1)

        left = column(export_card, saved_card, stretch=False)
        self.body.addWidget(Columns(left, preview_card, (1, 1), breakpoint=940), 1)

        state.analysis_changed.connect(self.refresh)
        state.reports_changed.connect(self.refresh_list)
        self.load_defaults()
        self.refresh()
        self.refresh_list()

    def load_defaults(self) -> None:
        self.redact.setChecked(self.state.settings.redact)
        self.thumbnail.setChecked(self.state.settings.thumbnail)

    def refresh(self) -> None:
        analysis = self.state.analysis
        if analysis:
            result = analysis.result
            self.summary.setText(f"{result.path.name} · {result.verdict} · analysed {result.analysed_at}")
        else:
            self.summary.setText("Analyse an image first, then export its report here.")
        for widget in self.export_buttons.values():
            widget.setEnabled(analysis is not None)
        self.refresh_preview()

    def refresh_preview(self) -> None:
        """Re-render the preview now if visible, otherwise when the page is next shown."""
        self._preview_dirty = True
        if not self.isVisible():
            return
        self._preview_dirty = False
        analysis = self.state.analysis
        if analysis is None:
            self.preview.setHtml(
                "<p style='color:#5b6b64; margin:24px'>The report preview appears here after an analysis.</p>")
            return
        try:
            document = render_html(analysis.result, self.redact.isChecked(), self.thumbnail.isChecked())
        except Exception as error:
            self.preview.setPlainText(workers.friendly_message(error))
        else:
            self.preview.setHtml(document)

    def showEvent(self, event):
        super().showEvent(event)
        if self._preview_dirty:
            self.refresh_preview()

    def export(self, fmt: str) -> None:
        analysis = self.state.analysis
        if analysis is None:
            return
        folder = self.state.settings.report_dir
        redact = self.redact.isChecked()
        try:
            folder.mkdir(parents=True, exist_ok=True)
        except OSError:
            folder = Path.home()
        suggested = folder / default_name(analysis.result, fmt, redact)
        path = QFileDialog.getSaveFileName(self, "Save report", str(suggested), f"{fmt.upper()} (*.{fmt})")[0]
        if not path:
            return
        if not path.lower().endswith(f".{fmt}"):
            path += f".{fmt}"
        try:
            # Runs on the UI thread because Qt text layout needs it; reports are small.
            saved = write_report(analysis.result, path, fmt, redact, self.thumbnail.isChecked())
        except Exception as error:
            self.notice.show_message(workers.friendly_message(error), "error")
            return
        self.notice.show_message(f"Report saved: {saved}", "success")
        self.state.log(f"Created {fmt.upper()} report {saved.name}", "reports")
        self.refresh_list()

    def refresh_list(self) -> None:
        folder = self.state.settings.report_dir
        self.folder.setText(f"Folder: {folder}")
        self.list.clear()
        files = []
        if folder.is_dir():
            files = [
                p for p in folder.glob("veilforge-*") if p.suffix.lower() in (".pdf", ".html", ".json") and p.is_file()
            ]
        for path in sorted(files, key=lambda p: p.stat().st_mtime, reverse=True):
            when = datetime.fromtimestamp(path.stat().st_mtime).strftime("%Y-%m-%d %H:%M")
            item = QListWidgetItem(f"{path.name}\n{when}  ·  {path.stat().st_size / 1024:,.0f} KB")
            item.setData(Qt.ItemDataRole.UserRole, str(path))
            item.setIcon(icons.icon(_FORMATS[path.suffix.lower()[1:]][0], theme.MODULE["reports"]))
            self.list.addItem(item)
        self.update_state()

    def selected(self) -> Path | None:
        items = self.list.selectedItems()
        return Path(items[0].data(Qt.ItemDataRole.UserRole)) if items else None

    def update_state(self) -> None:
        for widget in (self.open_button, self.delete_button):
            widget.setEnabled(self.selected() is not None)

    def open_selected(self) -> None:
        path = self.selected()
        if path and path.is_file():
            open_path(path)
        else:
            self.refresh_list()

    def delete_selected(self) -> None:
        path = self.selected()
        if not path:
            return
        answer = QMessageBox.question(self, "Delete report", f"Move {path.name} to the Recycle Bin?")
        if answer != QMessageBox.StandardButton.Yes:
            return
        result = QFile(str(path)).moveToTrash()
        if not (result[0] if isinstance(result, tuple) else result):
            self.notice.show_message("The report could not be moved to the Recycle Bin.", "error")
        self.refresh_list()

    def open_folder(self) -> None:
        folder = self.state.settings.report_dir
        try:
            folder.mkdir(parents=True, exist_ok=True)
        except OSError as error:
            self.notice.show_message(workers.friendly_message(error), "error")
        else:
            open_path(folder)
