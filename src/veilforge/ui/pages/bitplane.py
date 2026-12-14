from __future__ import annotations

from PIL import Image
from PySide6.QtCore import QRectF, Qt, Signal
from PySide6.QtGui import QPainter, QPen
from PySide6.QtWidgets import QButtonGroup, QComboBox, QFileDialog, QGridLayout, QWidget

from ...core.forensics.planes import bit_plane
from ...services import workers
from .. import theme
from ..effects import accent_of, colour, display_font
from ..widgets import Columns, ImageView, button, card, column, label, to_pixmap
from .analysis_base import AnalysisPage

_MEANING = {
    0: "Least significant bit. Normally looks like noise in photographs; smooth areas, sharp blocks or bands "
       "that differ from the rest can point to embedded data.",
    7: "Most significant bit. Shows the broad light and dark shapes of the picture.",
}


class BitStrip(QWidget):
    """Thumbnails of all eight planes of the current channel; click one to open it."""

    picked = Signal(int)

    def __init__(self):
        super().__init__()
        self.thumbs: list = []
        self.current = 0
        self.setFixedHeight(96)
        self.setMouseTracking(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAccessibleName("Bit plane thumbnails")

    def set_channel(self, channel) -> None:
        step = max(1, max(channel.shape) // 240)
        small = channel[::step, ::step]
        self.thumbs = [to_pixmap(bit_plane(small, bit)) for bit in range(7, -1, -1)]
        self.update()

    def cell(self, index: int) -> QRectF:
        width = self.width() / 8
        return QRectF(index * width + 3, 2, width - 6, self.height() - 4)

    def mouseReleaseEvent(self, event):
        if self.thumbs and event.button() == Qt.MouseButton.LeftButton:
            index = min(7, max(0, int(event.position().x() / (self.width() / 8))))
            self.picked.emit(7 - index)

    def paintEvent(self, _event):
        painter = QPainter(self)
        painter.setFont(display_font(9))
        tint = accent_of(self)
        for index in range(8):
            bit = 7 - index
            area = self.cell(index)
            picture = area.adjusted(3, 3, -3, -19)
            painter.fillRect(area, colour("#0a1216", 210))
            if self.thumbs:
                thumb = self.thumbs[index]
                scale = min(picture.width() / thumb.width(), picture.height() / thumb.height())
                width, height = thumb.width() * scale, thumb.height() * scale
                painter.drawPixmap(
                    QRectF(picture.center().x() - width / 2, picture.center().y() - height / 2, width, height),
                    thumb, QRectF(thumb.rect()))
            active = bit == self.current and bool(self.thumbs)
            painter.setPen(QPen(colour(tint, 255 if active else 55), 2 if active else 1))
            painter.drawRect(area)
            painter.setPen(colour(tint if active else theme.MUTED))
            painter.drawText(area.adjusted(0, 0, 0, -2),
                             Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignBottom, f"BIT {bit}")


class BitPlanePage(AnalysisPage):
    def __init__(self, state):
        super().__init__(
            state, "Bit Plane",
            "View one bit of one channel. Bit 0 is the least significant.",
        )
        self.analysis = None
        self.plane = None

        controls, layout = card("Selection", "settings")
        layout.addWidget(label("CHANNEL", "keyName"))
        self.channel = QComboBox()
        self.channel.currentTextChanged.connect(lambda _: self.channel_changed())
        layout.addWidget(self.channel)
        layout.addSpacing(6)
        layout.addWidget(label("BIT", "keyName"))
        grid = QGridLayout()
        grid.setSpacing(6)
        self.bits = QButtonGroup(self)
        for index, bit in enumerate(range(7, -1, -1)):
            choice = button(str(bit))
            choice.setObjectName("bit")
            choice.setCheckable(True)
            choice.setMinimumWidth(48)
            self.bits.addButton(choice, bit)
            grid.addWidget(choice, index // 4, index % 4)
        self.bits.button(0).setChecked(True)
        self.bits.idClicked.connect(lambda _: self.render_plane())
        layout.addLayout(grid)
        self.meaning = label(_MEANING[0], "muted", wrap=True)
        layout.addWidget(self.meaning)
        self.save_button = button("Save plane…", self.save, icon="document")
        self.save_button.setEnabled(False)
        layout.addWidget(self.save_button)

        viewer, layout = card("Visualisation", "bitplane")
        self.caption = label("NO IMAGE ANALYSED", "mono")
        layout.addWidget(self.caption)
        self.view = ImageView(minimum=340, smooth=False, placeholder="Choose an image to see its bit planes.")
        layout.addWidget(self.view, 1)
        self.strip = BitStrip()
        self.strip.picked.connect(lambda bit: self.bits.button(bit).click())
        layout.addWidget(self.strip)

        self.body.addWidget(Columns(column(controls), viewer, (1, 3)), 1)

    def refresh(self, analysis) -> None:
        self.analysis = analysis
        self.channel.blockSignals(True)
        self.channel.clear()
        self.channel.addItems(list(analysis.channels))
        self.channel.blockSignals(False)
        self.channel_changed()

    def channel_changed(self) -> None:
        if self.analysis is not None and self.channel.currentText():
            self.strip.set_channel(self.analysis.channels[self.channel.currentText()])
            self.render_plane()

    def render_plane(self) -> None:
        if self.analysis is None or not self.channel.currentText():
            return
        bit = self.bits.checkedId()
        self.plane = bit_plane(self.analysis.channels[self.channel.currentText()], bit)
        self.view.set_pixmap(to_pixmap(self.plane))
        self.strip.current = bit
        self.strip.update()
        height, width = self.plane.shape
        self.caption.setText(
            f"{self.channel.currentText().upper()} channel · bit {bit} · {width}×{height} · "
            f"{(self.plane > 0).mean():.1%} of pixels set")
        self.meaning.setText(_MEANING.get(bit, "A middle bit: detail fades into noise as the bit number falls."))
        self.save_button.setEnabled(True)

    def save(self) -> None:
        stem = self.analysis.result.path.stem
        name = f"{stem}_{self.channel.currentText().lower()}_bit{self.bits.checkedId()}.png"
        path = QFileDialog.getSaveFileName(self, "Save bit plane", name, "PNG image (*.png)")[0]
        if not path:
            return
        if not path.lower().endswith(".png"):
            path += ".png"
        try:
            if self.analysis.result.path.exists() and str(self.analysis.result.path).lower() == path.lower():
                raise ValueError("Choose another name; the analysed image is never overwritten.")
            Image.fromarray(self.plane).save(path, "PNG")
        except (OSError, ValueError) as error:
            self.notice.show_message(workers.friendly_message(error), "error")
        else:
            self.notice.show_message(f"Saved {path}", "success")
