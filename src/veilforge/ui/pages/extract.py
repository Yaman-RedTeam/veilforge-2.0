from __future__ import annotations

from pathlib import Path

from PySide6.QtGui import QGuiApplication, QImageReader
from PySide6.QtWidgets import QFileDialog, QHBoxLayout, QPlainTextEdit

from ...core.stego import is_risky, kind_of, reveal
from ...services import workers
from ..widgets import (
    Columns, DropZone, ImageView, KeyValues, Notice, Page, PasswordField, ScanBar, button, card, column, load_preview,
)


def _describe(path: str) -> list[tuple[str, str]]:
    """Header-only file facts for the information panel."""
    reader = QImageReader(path)
    size = reader.size()
    try:
        length = f"{Path(path).stat().st_size:,} bytes"
    except OSError:
        length = "—"
    return [
        ("Name", Path(path).name),
        ("Format", bytes(reader.format()).decode("ascii", "replace").upper() or "Unknown"),
        ("Dimensions", f"{size.width()} × {size.height()}" if size.isValid() else "—"),
        ("File size", length),
    ]


class ExtractPage(Page):
    def __init__(self, state):
        super().__init__("Extract Message", "Recover a message or file hidden with VEILFORGE 2.0.")
        self.state = state
        self.source: str | None = None
        self.running = False
        self.found = None  # a recovered file, kept in memory until saved or cleared

        self.drop = DropZone("Drop the image that holds a message or file")
        self.drop.selected.connect(self.load)
        self.body.addWidget(self.drop)

        self.progress = ScanBar()
        self.progress.hide()
        self.body.addWidget(self.progress)
        self.notice = Notice()
        self.body.addWidget(self.notice)

        password_card, layout = card("Password", "lock")
        self.password = PasswordField("Password used when it was hidden")
        self.password.changed.connect(self.update_state)
        self.password.edit.returnPressed.connect(self.run)
        layout.addWidget(self.password)
        self.extract_button = button("Extract", self.run, primary=True, icon="extract")
        row = QHBoxLayout()
        row.addWidget(self.extract_button)
        row.addStretch()
        layout.addLayout(row)

        info_card, layout = card("Selected image", "image")
        self.preview = ImageView(minimum=170, placeholder="No image selected")
        layout.addWidget(self.preview, 1)
        self.details = KeyValues()
        self.details.set_rows([("Name", "—"), ("Format", "—"), ("Dimensions", "—")])
        layout.addWidget(self.details)

        message_card, layout = card("Recovered content", "document")
        self.output = QPlainTextEdit()
        self.output.setObjectName("terminal")
        self.output.setReadOnly(True)
        self.output.setPlaceholderText("> awaiting image and password…")
        self.output.setMinimumHeight(220)
        self.output.textChanged.connect(self.update_state)
        layout.addWidget(self.output, 1)
        row = QHBoxLayout()
        self.copy_button = button("Copy", self.copy, icon="copy")
        self.save_button = button("Save as text…", self.save, icon="document")
        self.clear_button = button("Clear", self.clear, icon="error")
        for widget in (self.copy_button, self.save_button, self.clear_button):
            row.addWidget(widget)
        row.addStretch()
        layout.addLayout(row)

        self.body.addWidget(Columns(column(password_card, info_card, stretch=False), message_card, (2, 3)), 1)
        self.update_state()

    def load(self, path: str) -> None:
        if self.running:
            return
        self.source = path
        self.drop.show_file(path)
        self.preview.set_pixmap(load_preview(path))
        self.details.set_rows(_describe(path))
        self._discard()
        self.notice.hide()
        self.update_state()

    def update_state(self) -> None:
        self.extract_button.setEnabled(bool(self.source and self.password.text()) and not self.running)
        has_text = bool(self.output.toPlainText())
        self.copy_button.setEnabled(has_text and self.found is None)
        for widget in (self.save_button, self.clear_button):
            widget.setEnabled(has_text)

    def _discard(self) -> None:
        self.found = None
        self.save_button.setText("Save as text…")
        self.output.clear()

    def run(self) -> None:
        if not self.extract_button.isEnabled():
            return
        source, password = self.source, self.password.text()
        self._discard()
        self.set_running(True)
        self.notice.show_message("Deriving the key and reading the image…")
        workers.run(lambda: reveal(source, password), self.done, self.failed)

    def set_running(self, running: bool) -> None:
        self.running = running
        self.progress.setVisible(running)
        self.drop.setEnabled(not running)
        self.update_state()

    def done(self, secret) -> None:
        self.password.clear()
        if secret.text is None:
            self.found = secret
            self.save_button.setText("Save file…")
            self.output.setPlainText(
                f"File recovered\n\nName: {secret.name}\nType: {kind_of(secret.name)}\n"
                f"Size: {len(secret.data):,} bytes\n\nNothing has been saved or opened. "
                "Use Save file… to write it to disk."
            )
        else:
            self.output.setPlainText(secret.text)
        self.set_running(False)
        what = "file" if self.found else "message"
        if self.found and is_risky(secret.name):
            self.notice.show_message(
                "File recovered and verified. This type of file can run code: do not open it unless you "
                "trust whoever made this image.", "warning",
            )
        else:
            self.notice.show_message(f"{what.capitalize()} recovered. Its integrity was verified.", "success")
        self.state.log(f"Extracted a {what} from {Path(self.source).name}", "extracted")

    def failed(self, message: str) -> None:
        self.set_running(False)
        self.notice.show_message(message, "error")

    def copy(self) -> None:
        QGuiApplication.clipboard().setText(self.output.toPlainText())
        self.notice.show_message("Copied to the clipboard. Other programs can read the clipboard.", "warning")

    def save(self) -> None:
        if self.found:
            title, suggested, filters = "Save the recovered file", self.found.name, "All files (*.*)"
        else:
            title, suggested, filters = "Save message", "message.txt", "Text files (*.txt)"
        path = QFileDialog.getSaveFileName(self, title, suggested, filters)[0]
        if not path:
            return
        try:
            if self.found:
                Path(path).write_bytes(self.found.data)
            else:
                Path(path).write_text(self.output.toPlainText(), encoding="utf-8")
        except OSError as error:
            self.notice.show_message(workers.friendly_message(error), "error")
        else:
            self.notice.show_message(f"Saved unencrypted to {path}", "warning")

    def clear(self) -> None:
        self._discard()
        self.notice.hide()
