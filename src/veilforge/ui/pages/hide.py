from __future__ import annotations

from pathlib import Path

from PySide6.QtWidgets import QFileDialog, QHBoxLayout, QPlainTextEdit

from ...core.crypto import MIN_PASSWORD_LENGTH
from ...core.images import EXTENSIONS
from ...core.stego import embed, inspect_carrier
from ...services import workers
from ..widgets import (
    Columns, DropZone, ImageView, KeyValues, Meter, Notice, Page, PasswordField, ScanBar, button, card, column,
    label, load_preview, open_path,
)


class HidePage(Page):
    def __init__(self, state, analyse):
        super().__init__(
            "Hide Message",
            "The message is encrypted with AES-256-GCM, then scattered through a copy of the image. "
            "The original file is never changed.",
        )
        self.state, self.analyse = state, analyse
        self.source: str | None = None
        self.info = None
        self.output: Path | None = None
        self.running = False

        self.drop = DropZone("Drop the cover image here")
        self.drop.selected.connect(self.load)
        self.body.addWidget(self.drop)

        self.progress = ScanBar()
        self.progress.hide()
        self.body.addWidget(self.progress)
        self.notice = Notice()
        self.body.addWidget(self.notice)

        info_card, layout = card("File information", "image")
        self.preview = ImageView(minimum=190, placeholder="No image selected")
        layout.addWidget(self.preview, 1)
        self.details = KeyValues()
        layout.addWidget(self.details)
        self.usage = label("CAPACITY USED  —", "keyName")
        layout.addWidget(self.usage)
        self.meter = Meter()
        layout.addWidget(self.meter)

        message_card, layout = card("Secret message", "document")
        self.message = QPlainTextEdit()
        self.message.setObjectName("terminal")
        self.message.setPlaceholderText("Type or paste the text to hide…")
        self.message.setMinimumHeight(140)
        self.message.textChanged.connect(self.update_state)
        layout.addWidget(self.message, 1)
        self.counter = label("", "mono", wrap=True)
        layout.addWidget(self.counter)

        password_card, layout = card("Password", "lock")
        self.password = PasswordField(f"Password (at least {MIN_PASSWORD_LENGTH} characters)")
        self.confirm = PasswordField("Repeat the password")
        for field in (self.password, self.confirm):
            field.changed.connect(self.update_state)
            layout.addWidget(field)
        self.hint = label("", "muted", wrap=True)
        layout.addWidget(self.hint)
        row = QHBoxLayout()
        self.hide_button = button("Hide message and save…", self.choose_output, primary=True, icon="lock")
        self.folder_button = button("Open output folder", lambda: open_path(self.output.parent), icon="folder")
        self.analyse_button = button("Analyse the output", lambda: self.analyse(str(self.output)), icon="forensics")
        row.addWidget(self.hide_button)
        row.addStretch()
        layout.addLayout(row)
        row = QHBoxLayout()
        row.addWidget(self.folder_button)
        row.addWidget(self.analyse_button)
        row.addStretch()
        layout.addLayout(row)

        self.body.addWidget(Columns(info_card, column(message_card, password_card, stretch=False), (2, 3)), 1)
        self.folder_button.hide()
        self.analyse_button.hide()
        self.show_details()
        self.update_state()

    def show_details(self) -> None:
        info = self.info
        if info is None:
            self.preview.set_pixmap(None)
            self.details.set_rows([("Format", "—"), ("Dimensions", "—"), ("Capacity", "—")])
            return
        self.preview.set_pixmap(load_preview(self.source))
        self.details.set_rows([
            ("Format", info.format),
            ("Dimensions", f"{info.width} × {info.height}"),
            ("Colour mode", info.mode),
            ("File size", f"{Path(self.source).stat().st_size:,} bytes"),
            ("Capacity", f"{info.capacity:,} bytes"),
            ("Can save as", ", ".join(info.output_formats)),
        ])

    def load(self, path: str) -> None:
        if self.running:
            return
        try:
            info = inspect_carrier(path)
        except Exception as error:
            self.source = self.info = None
            self.notice.show_message(workers.friendly_message(error), "error")
        else:
            self.source, self.info = path, info
            self.drop.show_file(
                path, f"{info.format} · {info.width}×{info.height} · {info.mode} · holds up to {info.capacity:,} bytes"
            )
            if info.notes:
                self.notice.show_message(" ".join(info.notes), "warning")
            else:
                self.notice.hide()
        self.folder_button.hide()
        self.analyse_button.hide()
        self.show_details()
        self.update_state()

    def problem(self) -> str:
        """Why the button is disabled; empty when ready."""
        if self.info is None:
            return "Choose a cover image."
        if not self.message.toPlainText():
            return "Type a message."
        if len(self.password.text()) < MIN_PASSWORD_LENGTH:
            return f"Enter a password of at least {MIN_PASSWORD_LENGTH} characters."
        if self.password.text() != self.confirm.text():
            return "The passwords do not match."
        return ""

    def update_state(self) -> None:
        size = len(self.message.toPlainText().encode("utf-8"))
        capacity = f" · capacity {self.info.capacity:,} bytes (text is compressed first)" if self.info else ""
        self.counter.setText(f"{size:,} bytes{capacity}")
        fraction = size / self.info.capacity if self.info and self.info.capacity else 0.0
        self.meter.set_fraction(fraction)
        shown = "under 0.1%" if 0 < fraction < 0.001 else f"{fraction:.1%}"
        self.usage.setText(f"CAPACITY USED (BEFORE COMPRESSION)  {shown}" if self.info else "CAPACITY USED  —")
        problem = self.problem()
        self.hint.setText(problem or "Ready. A forgotten password cannot be recovered.")
        self.hide_button.setEnabled(not problem and not self.running)

    def choose_output(self) -> None:
        if self.problem():
            return
        formats = self.info.output_formats
        filters = ";;".join(f"{f} (*{' *'.join(EXTENSIONS[f])})" for f in formats)
        source = Path(self.source)
        suggested = source.with_name(f"{source.stem}_hidden{EXTENSIONS[formats[0]][0]}")
        path, chosen = QFileDialog.getSaveFileName(self, "Save the new image", str(suggested), filters)
        if not path:
            return
        if not Path(path).suffix:
            fmt = next((f for f in formats if chosen.startswith(f)), formats[0])
            path += EXTENSIONS[fmt][0]
        self.save_to(path)

    def save_to(self, destination: str) -> None:
        source, message, password = self.source, self.message.toPlainText(), self.password.text()
        self.set_running(True)
        self.notice.show_message("Encrypting, embedding and verifying…")
        workers.run(lambda: embed(source, destination, message, password), self.done, self.failed)

    def set_running(self, running: bool) -> None:
        self.running = running
        self.progress.setVisible(running)
        self.drop.setEnabled(not running)
        self.update_state()

    def done(self, result) -> None:
        self.output = result.path
        self.password.clear()
        self.confirm.clear()
        self.message.clear()
        self.set_running(False)
        self.notice.show_message(
            f"Saved and verified: {result.path}\nSend the file unchanged; editing or re-compressing it "
            "destroys the message.",
            "success",
        )
        self.folder_button.show()
        self.analyse_button.show()
        self.state.log(f"Hid a message in {result.path.name}", "hidden")

    def failed(self, message: str) -> None:
        self.set_running(False)
        self.notice.show_message(message, "error")
