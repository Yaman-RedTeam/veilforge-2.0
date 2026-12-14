"""Navigation sidebar with a sliding active indicator and a live status panel."""

from __future__ import annotations

from PySide6.QtCore import QEasingCurve, QEvent, QPointF, QPropertyAnimation, QRect, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QFontMetricsF, QLinearGradient, QPainter, QPainterPath, QPen, QPolygonF
from PySide6.QtWidgets import QButtonGroup, QFrame, QPushButton, QVBoxLayout, QWidget

from ..services import workers
from . import icons, theme
from .effects import (
    body_font, brand_width, chamfer, colour, display_font, draw_brand, Fader, glow_path, panel,
)


class Brand(QWidget):
    def __init__(self):
        super().__init__()
        self.compact = False
        self.set_compact(False)

    def set_compact(self, compact: bool) -> None:
        self.compact = compact
        self.setFixedHeight(76 if compact else 196)
        self.update()

    def paintEvent(self, _event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        frame = QRectF(self.rect()).adjusted(12, 4, -12, -4)
        panel(painter, frame, glow=0.25, cut=14, fill_alpha=170)
        if self.compact:
            painter.drawPixmap(int(frame.left()) + 12, int(frame.center().y()) - 22, icons.logo(44))
            painter.setFont(display_font(14.5, spacing=1.0))
            painter.setPen(colour(theme.TEXT))
            painter.drawText(QPointF(frame.left() + 64, frame.center().y() - 1), "VEILFORGE")
            painter.setFont(display_font(10.5))
            painter.setPen(colour(theme.ACCENT))
            painter.drawText(QPointF(frame.left() + 65, frame.center().y() + 17), "2.0")
            return
        painter.drawPixmap(self.width() // 2 - 36, 14, icons.logo(72))
        painter.setFont(display_font(20, spacing=1.2))
        painter.setPen(colour(theme.TEXT))
        painter.drawText(QRectF(0, 88, self.width(), 32), Qt.AlignmentFlag.AlignCenter, "VEILFORGE")
        painter.setFont(display_font(12.5))
        painter.setPen(colour(theme.ACCENT_BRIGHT))
        painter.drawText(QRectF(0, 116, self.width(), 20), Qt.AlignmentFlag.AlignCenter, "2.0")
        painter.setPen(QPen(colour(theme.ACCENT, 90), 1))
        painter.drawLine(QPointF(frame.left() + 26, 126), QPointF(self.width() / 2 - 20, 126))
        painter.drawLine(QPointF(self.width() / 2 + 20, 126), QPointF(frame.right() - 26, 126))
        painter.setFont(body_font(8.8))
        painter.setPen(colour(theme.MUTED))
        painter.drawText(QRectF(0, 142, self.width(), 36), Qt.AlignmentFlag.AlignCenter,
                         "Steganography &\nImage Forensics Tool")


class NavButton(QPushButton):
    """Painted navigation entry. Keeps the ordinary QPushButton behaviour."""

    def __init__(self, key: str, title: str):
        super().__init__(title)
        self.key = key
        self.setCheckable(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedHeight(44)
        self.fader = Fader(self, 180)

    def sizeHint(self) -> QSize:
        return QSize(200, self.height())

    def enterEvent(self, event):
        self.fader.to(1.0)
        super().enterEvent(event)

    def leaveEvent(self, event):
        self.fader.to(0.0)
        super().leaveEvent(event)

    def paintEvent(self, _event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        hover = self.fader.value
        active = self.isChecked()
        tint = theme.MODULE[self.key]
        if hover and not active:
            area = QRectF(self.rect()).adjusted(12, 3, -12, -3)
            fill = QLinearGradient(area.topLeft(), area.topRight())
            fill.setColorAt(0, colour(tint, int(42 * hover)))
            fill.setColorAt(1, colour(tint, 0))
            painter.fillPath(chamfer(area, 8), fill)
        if self.hasFocus() and not active:
            painter.setPen(QPen(colour(tint, 150), 1))
            painter.drawPath(chamfer(QRectF(self.rect()).adjusted(12, 3, -12, -3), 8))
        shift = 0 if active else 3 * hover
        painter.drawPixmap(int(28 + shift), self.height() // 2 - 11, icons.pixmap(self.key, 22, tint, 1.8))
        painter.setFont(display_font(12 if active else 11.5, spacing=0.4))
        painter.setPen(colour("#ffffff" if active else "#b8cbc4" if hover < 0.5 else theme.TEXT))
        painter.drawText(QRectF(64 + shift, 0, self.width() - 66, self.height()),
                         Qt.AlignmentFlag.AlignVCenter, self.text())


class Indicator(QWidget):
    """The glowing box that slides behind the selected entry."""

    def __init__(self, parent):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.tint = theme.MODULE["dashboard"]

    def paintEvent(self, _event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        area = QRectF(self.rect()).adjusted(10, 3, -8, -3)
        path = chamfer(area, 9)
        fill = QLinearGradient(area.topLeft(), area.topRight())
        fill.setColorAt(0.0, colour(self.tint, 72))
        fill.setColorAt(1.0, colour(self.tint, 20))
        painter.fillPath(path, fill)
        glow_path(painter, path, self.tint, 0.9)
        painter.setPen(QPen(colour(self.tint, 170), 1.1))
        painter.drawPath(path)
        painter.fillRect(QRectF(area.left(), area.top() + 8, 3.5, area.height() - 11), colour(self.tint))


class StatusPanel(QWidget):
    """Reflects whether background work is running."""

    def __init__(self):
        super().__init__()
        self.setFixedHeight(72)
        self.working = False
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.refresh)
        self.timer.start(250)
        self.refresh()

    def texts(self) -> tuple[str, str]:
        return ("Working…", "Processing in background") if self.working else ("System Ready", "All modules loaded")

    def refresh(self) -> None:
        working = workers.busy()
        if working != self.working:
            self.working = working
            self.update()
        self.setAccessibleName(" ".join(self.texts()))

    def paintEvent(self, _event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        tint = theme.WARNING if self.working else theme.ACCENT
        area = QRectF(self.rect()).adjusted(12, 4, -12, -4)
        panel(painter, area, tint, glow=0.2, cut=10, fill_alpha=190)
        painter.drawPixmap(int(area.left()) + 14, int(area.center().y()) - 17,
                           icons.pixmap("shield", 34, tint, 1.7))
        title, detail = self.texts()
        painter.setFont(display_font(11.5))
        painter.setPen(colour(tint))
        painter.drawText(QPointF(area.left() + 60, area.center().y() - 2), title)
        painter.setFont(body_font(8.3))
        painter.setPen(colour(theme.MUTED))
        painter.drawText(QPointF(area.left() + 60, area.center().y() + 15), detail)


class Footer(QWidget):
    def __init__(self):
        super().__init__()
        self.setFixedHeight(48)
        self.setAccessibleName("DEVELOPED BY YAMAN.REDTEAM")

    def paintEvent(self, _event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(colour(theme.CRIMSON))
        for x in (14, 28):
            painter.drawPolygon(QPolygonF([
                QPointF(x + 14, 12), QPointF(x + 20, 12), QPointF(x + 6, 36), QPointF(x, 36)]))
        font = display_font(8.8, spacing=2.2)
        painter.setFont(font)
        painter.setPen(colour(theme.MUTED))
        painter.drawText(QPointF(62, 21), "DEVELOPED BY")
        font = display_font(11.5, spacing=0.8)
        draw_brand(painter, min(62, self.width() - brand_width(font) - 6), 37, font)


class Sidebar(QFrame):
    navigate = Signal(str)

    def __init__(self, entries: list[tuple[str, str]], animated):
        super().__init__()
        self.animated = animated
        self.setFixedWidth(238)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 8, 0, 8)
        layout.setSpacing(0)
        self.brand = Brand()
        layout.addWidget(self.brand)
        layout.addSpacing(8)

        self.indicator = Indicator(self)
        self.indicator.hide()
        self.animation = QPropertyAnimation(self.indicator, b"geometry", self)
        self.animation.setDuration(260)
        self.animation.setEasingCurve(QEasingCurve.Type.OutCubic)
        # A button can move while the highlight is sliding (window resized); realign at the end.
        self.animation.finished.connect(self._snap)
        self.group = QButtonGroup(self)
        self.buttons: dict[str, NavButton] = {}
        for index, (key, title) in enumerate(entries):
            item = NavButton(key, title)
            item.setToolTip(f"{title} (Ctrl+{index + 1})")
            item.setShortcut(f"Ctrl+{index + 1}")
            item.clicked.connect(lambda _=False, k=key: self.navigate.emit(k))
            item.installEventFilter(self)
            self.group.addButton(item)
            self.buttons[key] = item
            if key == "settings":
                divider = QFrame()
                divider.setFixedHeight(11)
                divider.setStyleSheet(
                    f"border: none; border-top: 1px solid {theme.BORDER}; margin: 5px 22px 0 22px;")
                layout.addWidget(divider)
            layout.addWidget(item)
        layout.addStretch()
        self.status = StatusPanel()
        layout.addWidget(self.status)
        layout.addWidget(Footer())

    def select(self, key: str) -> None:
        target = self.buttons[key]
        target.setChecked(True)
        self.indicator.tint = theme.MODULE[key]
        self.indicator.update()
        for item in self.buttons.values():
            item.update()
        self.animation.stop()
        if self.indicator.isVisible() and self.isVisible() and self.animated():
            self.animation.setStartValue(self.indicator.geometry())
            self.animation.setEndValue(target.geometry())
            self.animation.start()
        else:
            self._snap()

    def _snap(self) -> None:
        target = self.group.checkedButton()
        if target:
            self.indicator.setGeometry(QRect(target.geometry()))
            self.indicator.show()
            self.indicator.lower()

    def eventFilter(self, watched, event):
        if event.type() in (QEvent.Type.Move, QEvent.Type.Resize) and watched is self.group.checkedButton():
            if self.animation.state() != QPropertyAnimation.State.Running:
                self._snap()
        return False

    def resizeEvent(self, event):
        compact = event.size().height() < 760
        if compact != self.brand.compact:
            self.brand.set_compact(compact)
        small = event.size().height() < 660
        self.status.setVisible(not small)
        for item in self.buttons.values():
            item.setFixedHeight(38 if small else 41 if compact else 44)
        super().resizeEvent(event)

    def paintEvent(self, _event):
        painter = QPainter(self)
        painter.fillRect(self.rect(), colour("#060a0d", 230))
        edge = QLinearGradient(0, 0, 0, self.height())
        edge.setColorAt(0, colour(theme.ACCENT, 150))
        edge.setColorAt(0.5, colour(theme.ACCENT, 40))
        edge.setColorAt(1, colour(theme.ACCENT, 130))
        painter.fillRect(self.width() - 1, 0, 1, self.height(), edge)
        path = QPainterPath()
        path.moveTo(self.width() - 1, self.height() * 0.32)
        path.lineTo(self.width() - 1, self.height() * 0.42)
        glow_path(painter, path, theme.ACCENT, 1.0)
