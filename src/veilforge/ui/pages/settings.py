from __future__ import annotations

from PySide6.QtWidgets import QFileDialog, QHBoxLayout, QLineEdit

from ..widgets import Columns, Notice, Page, Toggle, button, card, column, label


class SettingsPage(Page):
    def __init__(self, state, on_reports_settings_changed):
        super().__init__("Settings", "Changes are saved immediately, for this Windows user only.")
        self.state = state
        self.changed = on_reports_settings_changed
        self.notice = Notice()
        self.body.addWidget(self.notice)

        folder_card, layout = card("Report folder", "folder")
        layout.addWidget(label("New reports are suggested in this folder.", "muted", wrap=True))
        row = QHBoxLayout()
        self.folder = QLineEdit()
        self.folder.setReadOnly(True)
        self.browse_button = button("Change…", self.choose_folder)
        row.addWidget(self.folder, 1)
        row.addWidget(self.browse_button)
        layout.addLayout(row)

        defaults_card, layout = card("Preferences", "settings")
        self.redact = Toggle("Redact identifying details in new reports")
        self.thumbnail = Toggle("Include an image preview in PDF and HTML reports")
        self.animations = Toggle("Page transitions, sliding highlight and rotating ring")
        for name in ("redact", "thumbnail", "animations"):
            box = getattr(self, name)
            box.toggled.connect(lambda value, n=name: self.save(n, value))
            layout.addWidget(box)

        privacy_card, layout = card("Privacy", "shield")
        layout.addWidget(label(
            "VEILFORGE 2.0 makes no network connections. Passwords and messages are never saved by the app. "
            "Only these settings, and a log of unexpected errors, are stored in your local application data.",
            wrap=True,
        ))

        reset_card, layout = card("Reset", "warning")
        layout.addWidget(label("Put the report folder and preferences back to their original values.", "muted", True))
        row = QHBoxLayout()
        self.reset_button = button("Restore defaults", self.reset)
        row.addWidget(self.reset_button)
        row.addStretch()
        layout.addLayout(row)

        self.body.addWidget(Columns(column(folder_card, defaults_card), column(privacy_card, reset_card), (1, 1)), 1)
        self.load()

    def load(self) -> None:
        settings = self.state.settings
        self.folder.setText(str(settings.report_dir))
        for name in ("redact", "thumbnail", "animations"):
            box = getattr(self, name)
            box.blockSignals(True)
            box.setChecked(getattr(settings, name))
            box.blockSignals(False)

    def save(self, name: str, value: bool) -> None:
        setattr(self.state.settings, name, value)
        self.changed()

    def choose_folder(self) -> None:
        path = QFileDialog.getExistingDirectory(self, "Report folder", self.folder.text())
        if path:
            self.state.settings.report_dir = path
            self.load()
            self.changed()
            self.notice.show_message("Report folder updated.", "success")

    def reset(self) -> None:
        self.state.settings.reset()
        self.load()
        self.changed()
        self.notice.show_message("Defaults restored.", "success")
