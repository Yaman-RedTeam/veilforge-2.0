from __future__ import annotations

from pathlib import Path

from PySide6.QtWidgets import QButtonGroup, QFileDialog, QHBoxLayout, QPlainTextEdit, QStackedWidget

from ...core.crypto import MAX_ATTACHED_BYTES, MAX_MESSAGE_BYTES, MIN_PASSWORD_LENGTH, packed_file_size
from ...core.images import EXTENSIONS, format_for_extension
from ...core.stego import embed, embed_file, inspect_carrier, kind_of
from ...services import workers
from ..widgets import (
    Columns, DropZone, ImageView, KeyValues, Meter, Notice, Page, PasswordField, ScanBar, button, card, column,
    label, load_preview, open_path,
)

_SECRET_FILTER = (
    "All files (*.*);;Documents (*.pdf *.doc *.docx *.xls *.xlsx *.ppt *.pptx *.odt *.txt *.csv);;"
    "Photos (*.png *.jpg *.jpeg *.bmp *.gif *.webp *.heic);;Audio (*.mp3 *.wav *.m4a *.aac *.flac *.ogg);;"
    "Video (*.mp4 *.mkv *.mov *.avi *.webm)"
)
_METHOD_NOTES = (
    "Hidden inside the image's pixels. Harder to notice, but only small files fit.",
    "Encrypted and attached to the end of the image file. Takes large files and video, but anyone "
    "inspecting the file can tell something is there, and apps that re-save images remove it.",
)


def _megabytes(size: int) -> str:
    return f"{size:,} bytes" if size < 1024 * 1024 else f"{size / (1024 * 1024):,.1f} MB"


class SecretDrop(DropZone):
    """Choose any file to hide."""

    PROMPT = "Drop the file to hide here"
    KINDS = "Click or drag  ·  document, photo, audio, video or any other file"

    def __init__(self):
        super().__init__(self.PROMPT)
        self.detail.setText(self.KINDS)

    def browse(self) -> None:
        path = QFileDialog.getOpenFileName(self, "Choose the file to hide", "", _SECRET_FILTER)[0]
        if path:
            self.selected.emit(path)

    def show_file(self, path: str, detail: str = "") -> None:
        super().show_file(path, detail)
        if self.file_icon and kind_of(path) != "Photo":
            self.file_icon = "document"
            self.refresh_icon()

    def reset(self) -> None:
        self.title.set_full_text(self.PROMPT)
        self.detail.setText(self.KINDS)
        self.file_icon = "upload"
        self.refresh_icon()


class HidePage(Page):
    def __init__(self, state, analyse):
        super().__init__(
            "Hide Message",
            "A message or file is encrypted with AES-256-GCM, then hidden in a copy of the image. "
            "The original file is never changed.",
        )
        self.state, self.analyse = state, analyse
        self.source: str | None = None
        self.info = None
        self.output: Path | None = None
        self.running = False
        self.secret: str | None = None
        self.secret_size = self.secret_stored = 0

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

        message_card, layout = card("Secret message or file", "document")
        self.text_mode = button("Text message")
        self.file_mode = button("File: document, photo, audio, video")
        layout.addLayout(self._choice(self.text_mode, self.file_mode))
        self.content = QStackedWidget()
        layout.addWidget(self.content, 1)

        text_page = column(spacing=10, stretch=False)
        self.message = QPlainTextEdit()
        self.message.setObjectName("terminal")
        self.message.setPlaceholderText("Type or paste the text to hide…")
        self.message.setMinimumHeight(140)
        self.message.textChanged.connect(self.update_state)
        text_page.layout().addWidget(self.message, 1)
        self.counter = label("", "mono", wrap=True)
        text_page.layout().addWidget(self.counter)
        self.content.addWidget(text_page)

        self.secret_drop = SecretDrop()
        self.secret_drop.selected.connect(self.load_secret)
        self.pixel_method = button("Inside the pixels")
        self.attach_method = button("Attach to the image file")
        methods = self._choice(self.pixel_method, self.attach_method)
        self.method_note = label(_METHOD_NOTES[0], "muted", wrap=True)
        file_page = column(self.secret_drop, spacing=10, stretch=False)
        file_page.layout().addLayout(methods)
        file_page.layout().addWidget(self.method_note)
        file_page.layout().addStretch()
        self.content.addWidget(file_page)
        self.file_mode.toggled.connect(self._mode_changed)
        self.attach_method.toggled.connect(self._mode_changed)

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

    def _choice(self, first, second) -> QHBoxLayout:
        """Two buttons of which exactly one is pressed."""
        group = QButtonGroup(self)
        row = QHBoxLayout()
        for widget in (first, second):
            widget.setObjectName("chip")
            widget.setCheckable(True)
            group.addButton(widget)
            row.addWidget(widget)
        first.setChecked(True)
        row.addStretch()
        return row

    def _mode_changed(self, _checked: bool = False) -> None:
        self.content.setCurrentIndex(int(self.file_mode.isChecked()))
        self.method_note.setText(_METHOD_NOTES[int(self.attach_method.isChecked())])
        self.update_state()

    def load_secret(self, path: str) -> None:
        if self.running:
            return
        try:
            file = Path(path)
            size = file.stat().st_size
            if not file.is_file() or not size:
                raise ValueError("Choose a file that is not empty.")
            # Small files may shrink a lot when compressed; measure so the fit is judged correctly.
            stored = packed_file_size(file.name, file.read_bytes()) if size <= 16 * 1024 * 1024 else size
        except (OSError, ValueError) as error:
            self.secret, self.secret_size, self.secret_stored = None, 0, 0
            self.secret_drop.reset()
            self.notice.show_message(workers.friendly_message(error), "error")
        else:
            self.secret, self.secret_size, self.secret_stored = path, size, stored
            self.secret_drop.show_file(path, f"{kind_of(path)} · {_megabytes(size)}")
            self.notice.hide()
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
        if self.file_mode.isChecked():
            if not self.secret:
                return "Choose a file to hide."
            if self.secret_size > MAX_ATTACHED_BYTES:
                return "Files are limited to 200 MB."
            if not self.attach_method.isChecked() and self.secret_stored > self.info.capacity:
                return (
                    f"This file needs {_megabytes(self.secret_stored)} but the pixels of this image hold "
                    f"{_megabytes(self.info.capacity)}. Use a larger image, or choose Attach to the image file."
                )
        elif not self.message.toPlainText():
            return "Type a message."
        if len(self.password.text()) < MIN_PASSWORD_LENGTH:
            return f"Enter a password of at least {MIN_PASSWORD_LENGTH} characters."
        if self.password.text() != self.confirm.text():
            return "The passwords do not match."
        return ""

    def update_state(self) -> None:
        size = len(self.message.toPlainText().encode("utf-8"))
        limit = min(self.info.capacity, MAX_MESSAGE_BYTES) if self.info else 0
        capacity = f" · capacity {limit:,} bytes (text is compressed first)" if self.info else ""
        self.counter.setText(f"{size:,} bytes{capacity}")
        if self.file_mode.isChecked():
            size = self.secret_stored
            if self.attach_method.isChecked():
                limit = MAX_ATTACHED_BYTES
        fraction = size / limit if limit else 0.0
        self.meter.set_fraction(fraction)
        shown = "under 0.1%" if 0 < fraction < 0.001 else f"{fraction:.1%}"
        caption = "CAPACITY USED" if self.file_mode.isChecked() else "CAPACITY USED (BEFORE COMPRESSION)"
        self.usage.setText(f"{caption}  {shown}" if self.info else "CAPACITY USED  —")
        problem = self.problem()
        self.hint.setText(problem or "Ready. A forgotten password cannot be recovered.")
        self.hide_button.setEnabled(not problem and not self.running)

    def choose_output(self) -> None:
        if self.problem():
            return
        attach = self.file_mode.isChecked() and self.attach_method.isChecked()
        # Attaching leaves the image as it is, so it keeps its own format.
        formats = [self.info.format] if attach else self.info.output_formats
        filters = ";;".join(f"{f} (*{' *'.join(EXTENSIONS[f])})" for f in formats)
        source = Path(self.source)
        extension = EXTENSIONS[formats[0]][0]
        if format_for_extension(source) == formats[0]:
            extension = source.suffix
        suggested = source.with_name(f"{source.stem}_hidden{extension}")
        path, chosen = QFileDialog.getSaveFileName(self, "Save the new image", str(suggested), filters)
        if not path:
            return
        if not Path(path).suffix:
            fmt = next((f for f in formats if chosen.startswith(f)), formats[0])
            path += EXTENSIONS[fmt][0]
        self.save_to(path)

    def save_to(self, destination: str) -> None:
        source, message, password = self.source, self.message.toPlainText(), self.password.text()
        secret, attach = self.secret, self.attach_method.isChecked()
        if self.file_mode.isChecked():
            def task():
                return embed_file(source, destination, secret, password, attach=attach)
        else:
            def task():
                return embed(source, destination, message, password)
        self.set_running(True)
        self.notice.show_message("Encrypting, embedding and verifying…")
        workers.run(task, self.done, self.failed)

    def set_running(self, running: bool) -> None:
        self.running = running
        self.progress.setVisible(running)
        for widget in (
            self.drop, self.secret_drop, self.text_mode, self.file_mode, self.pixel_method, self.attach_method
        ):
            widget.setEnabled(not running)
        self.update_state()

    def done(self, result) -> None:
        self.output = result.path
        self.password.clear()
        self.confirm.clear()
        what = "file" if self.file_mode.isChecked() else "message"
        if what == "file":
            self.secret, self.secret_size, self.secret_stored = None, 0, 0
            self.secret_drop.reset()
        else:
            self.message.clear()
        self.set_running(False)
        if result.attached:
            note, kind = (
                "The file is attached to the image, not hidden in its pixels: an inspection will show it. "
                "Send the image file itself; apps that re-save images remove the attachment.", "warning",
            )
        else:
            note, kind = f"Send the file unchanged; editing or re-compressing it destroys the {what}.", "success"
        self.notice.show_message(f"Saved and verified: {result.path}\n{note}", kind)
        self.folder_button.show()
        self.analyse_button.show()
        self.state.log(f"Hid a {what} in {result.path.name}", "hidden")

    def failed(self, message: str) -> None:
        self.set_running(False)
        self.notice.show_message(message, "error")
