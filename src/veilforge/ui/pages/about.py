from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog, QHBoxLayout, QPlainTextEdit, QVBoxLayout

from ... import BRANDING, DEVELOPER, __version__
from ...resources import read_notice
from .. import icons, theme
from ..widgets import Columns, Page, button, card, column, label


class TextDialog(QDialog):
    def __init__(self, parent, title: str, text: str):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.resize(660, 500)
        layout = QVBoxLayout(self)
        view = QPlainTextEdit(text)
        view.setObjectName("terminal")
        view.setReadOnly(True)
        layout.addWidget(view)
        layout.addWidget(button("Close", self.accept))


class AboutPage(Page):
    def __init__(self):
        super().__init__("About", "Steganography and image forensics for Windows.")
        brand_card, layout = card()
        row = QHBoxLayout()
        row.setSpacing(20)
        picture = label()
        picture.setPixmap(icons.logo(104))
        row.addWidget(picture)
        brand = label(name="brandBy")
        brand.setTextFormat(Qt.TextFormat.RichText)  # fixed text, safe to style
        brand.setText(BRANDING.replace(
            DEVELOPER, f"<span style='color:{theme.BRAND_NAME}'>YAMAN</span>"
                       f"<span style='color:{theme.CRIMSON}'>.REDTEAM</span>"))
        texts = column(
            label("VEILFORGE 2.0", "pageTitle"), brand,
            label(f"Version {__version__} · MIT License", "mono"),
            label("Hide encrypted messages and files in images, recover them, and examine images for hidden data.",
                  "muted", wrap=True),
            spacing=4,
        )
        row.addWidget(texts, 1)
        layout.addLayout(row)
        row = QHBoxLayout()
        self.license_button = button("Licence", lambda: self.show_text("Licence", "LICENSE"), icon="document")
        self.notices_button = button(
            "Third-party notices", lambda: self.show_text("Third-party notices", "THIRD_PARTY_NOTICES.md"),
            icon="braces",
        )
        row.addWidget(self.license_button)
        row.addWidget(self.notices_button)
        row.addStretch()
        layout.addLayout(row)
        self.body.addWidget(brand_card)

        limits_card, layout = card("Know the limits", "warning")
        layout.addWidget(label(
            "• Hidden messages and files are lost if the image is resized, re-compressed, edited or uploaded "
            "to most social media.\n\n"
            "• A file attached to the image, rather than hidden in its pixels, is easy to detect.\n\n"
            "• Encryption protects the content. It does not guarantee nobody can detect that "
            "something is hidden.\n\n"
            "• Forensic results are heuristics. A small payload in a photograph, including VEILFORGE's own, "
            "usually goes undetected unless you verify it with its password.\n\n"
            "• Use the tool only on images you are allowed to examine or modify, and within the law.",
            wrap=True,
        ))
        how_card, layout = card("How hiding works", "lock")
        layout.addWidget(label(
            "KEY         Argon2id, 64 MiB, random salt\n"
            "ENCRYPTION  AES-256-GCM, tamper evident\n"
            "PNG/BMP/TIFF  keyed LSB matching\n"
            "JPEG        keyed DCT coefficients, no recompression\n"
            "LARGE FILE  appended after the image, encrypted",
            "keyValue", wrap=True,
        ))
        self.body.addWidget(Columns(column(limits_card), column(how_card), (3, 2)), 1)

    def show_text(self, title: str, name: str) -> None:
        TextDialog(self, title, read_notice(name)).exec()
