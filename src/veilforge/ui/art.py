"""Decorative layers: backdrop, header ribbon and HUD ring drawn in code, and the supplied banner picture.

Static layers are cached and only redrawn on resize.
"""

from __future__ import annotations

import math
import random
from pathlib import Path

from PySide6.QtCore import QPointF, QRect, QRectF, Qt, QTimer
from PySide6.QtGui import (
    QFontMetricsF, QImage, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap, QPolygonF, QRadialGradient,
)
from PySide6.QtWidgets import QWidget

from . import icons, theme
from .effects import colour, display_font, glow_path


def _layer(widget: QWidget) -> tuple[QPixmap, QPainter]:
    ratio = widget.devicePixelRatioF()
    layer = QPixmap(max(1, int(widget.width() * ratio)), max(1, int(widget.height() * ratio)))
    layer.setDevicePixelRatio(ratio)
    layer.fill(Qt.GlobalColor.transparent)
    painter = QPainter(layer)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    return layer, painter


class CachedArt(QWidget):
    """Base class: ``draw`` is rendered once per size."""

    def __init__(self):
        super().__init__()
        self._cache: QPixmap | None = None

    def draw(self, painter: QPainter, width: int, height: int) -> None:
        raise NotImplementedError

    def resizeEvent(self, event):
        self._cache = None
        super().resizeEvent(event)

    def paintEvent(self, _event):
        if self._cache is None:
            self._cache, painter = _layer(self)
            self.draw(painter, self.width(), self.height())
            painter.end()
        QPainter(self).drawPixmap(0, 0, self._cache)


class Backdrop(CachedArt):
    """Deep black with a faint grid, corner glows, circuit traces and particles."""

    def draw(self, painter, width, height):
        painter.fillRect(0, 0, width, height, colour(theme.BG))
        for x, y, tint, alpha, radius in (
            (width * 0.82, 0, theme.ACCENT, 34, 0.55), (0, height, theme.CYAN, 20, 0.45),
            (width, height * 0.7, theme.CRIMSON, 14, 0.3),
        ):
            glow = QRadialGradient(x, y, max(width, height) * radius)
            glow.setColorAt(0, colour(tint, alpha))
            glow.setColorAt(1, colour(tint, 0))
            painter.fillRect(0, 0, width, height, glow)
        painter.setPen(QPen(colour(theme.ACCENT, 11), 1))
        for x in range(0, width, 34):
            painter.drawLine(x, 0, x, height)
        for y in range(0, height, 34):
            painter.drawLine(0, y, width, y)
        rng = random.Random(20)
        painter.setPen(Qt.PenStyle.NoPen)
        for _ in range(width * height // 14000):
            painter.setBrush(colour(rng.choice((theme.ACCENT, theme.ACCENT, theme.CYAN)), rng.randint(18, 90)))
            size = rng.choice((1.0, 1.0, 1.6, 2.2))
            painter.drawEllipse(QPointF(rng.random() * width, rng.random() * height), size, size)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        for index in range(9):  # circuit traces in the lower right corner
            y = height - 14 - index * 17
            reach = width - 40 - rng.randint(60, 320)
            path = QPainterPath(QPointF(width, y - 46))
            path.lineTo(width - 70, y - 46)
            path.lineTo(width - 116, y)
            path.lineTo(reach, y)
            painter.setPen(QPen(colour(theme.ACCENT, 26), 1))
            painter.drawPath(path)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(colour(theme.ACCENT, 80))
            painter.drawEllipse(QPointF(reach, y), 2.2, 2.2)
            painter.setBrush(Qt.BrushStyle.NoBrush)


class TopRibbon(CachedArt):
    WORDS = ("HACK", "ANALYZE", "FORENSIC", "SECURE")

    def __init__(self):
        super().__init__()
        self.setFixedHeight(34)

    def draw(self, painter, width, height):
        painter.setPen(Qt.PenStyle.NoPen)
        for index in range(6):  # slanted stripes
            x = 24 + index * 11
            painter.setBrush(colour(theme.ACCENT, 60 + index * 30))
            painter.drawPolygon(QPolygonF([
                QPointF(x + 9, 10), QPointF(x + 15, 10), QPointF(x + 6, 25), QPointF(x, 25)]))
        font = display_font(10, spacing=3.5)
        painter.setFont(font)
        metrics = QFontMetricsF(font)
        x = 112.0
        for index, word in enumerate(self.WORDS):
            if index:
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(colour(theme.ACCENT))
                painter.drawEllipse(QPointF(x + 6, height / 2), 2.2, 2.2)
                x += 20
            painter.setPen(colour(theme.ACCENT if word == "SECURE" else theme.MUTED))
            painter.drawText(QPointF(x, height / 2 + metrics.capHeight() / 2), word)
            x += metrics.horizontalAdvance(word)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(colour(theme.ACCENT, 80), 1))
        line = QPainterPath(QPointF(x + 18, height - 5))
        line.lineTo(x + 34, height - 5)
        line.lineTo(x + 46, height / 2)
        line.lineTo(max(x + 46, width - 190), height / 2)
        painter.drawPath(line)
        pulse = QPainterPath(QPointF(width - 190, height / 2))
        for dx, dy in ((8, 0), (13, -11), (19, 11), (24, -5), (29, 0), (176, 0)):
            pulse.lineTo(width - 190 + dx, height / 2 + dy)
        glow_path(painter, pulse, theme.ACCENT, 0.7)
        painter.setPen(QPen(colour(theme.ACCENT, 190), 1.2))
        painter.drawPath(pulse)
        painter.setPen(QPen(colour(theme.ACCENT, 45), 1))
        painter.drawLine(0, height - 1, width, height - 1)


_BANNER = Path(__file__).with_name("assets") / "hero_banner.png"

# Rows of the picture that hold the hood, the title, the subtitle and the developer plate.
_KEEP_TOP, _KEEP_BOTTOM = 60, 434


class Hero(CachedArt):
    """Dashboard banner: the supplied picture covering a banner of fixed height.

    Like CSS ``object-fit: cover``: the picture is scaled evenly to fill the banner and what
    does not fit is cut off. The banner is much wider in proportion than the picture, so the cut
    is at the top and bottom. When not all of the important rows fit, the lower ones win, so the
    title and subtitle are always whole and only the top of the hood is trimmed.
    """

    def __init__(self):
        super().__init__()
        self.setFixedHeight(220)
        self.setMinimumWidth(420)
        self.setAccessibleName("VEILFORGE 2.0, Steganography and Image Forensics Tool, developed by YAMAN.REDTEAM")
        self.image = QImage(str(_BANNER))

    def visible_part(self, width: int, height: int) -> QRect:
        """The region of the picture shown in a banner of this size."""
        picture_width, picture_height = self.image.width(), self.image.height()
        if width * picture_height < height * picture_width:  # narrower than the picture
            crop = round(picture_height * width / height)
            return QRect((picture_width - crop) // 2, 0, crop, picture_height)
        crop = round(picture_width * height / width)
        if crop >= _KEEP_BOTTOM - _KEEP_TOP:
            top = (_KEEP_TOP + _KEEP_BOTTOM - crop) // 2
        else:
            top = _KEEP_BOTTOM - crop
        return QRect(0, max(0, min(top, picture_height - crop)), picture_width, crop)

    def draw(self, painter, width, height):
        if self.image.isNull():
            return
        ratio = painter.device().devicePixelRatioF()
        scaled = self.image.copy(self.visible_part(width, height)).scaled(
            round(width * ratio), round(height * ratio),
            Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)
        scaled.setDevicePixelRatio(ratio)
        painter.drawImage(QPointF(0, 0), scaled)


class HudRing(QWidget):
    """Slowly rotating rings around a lock; static when animations are off."""

    def __init__(self, animated):
        super().__init__()
        self.animated = animated  # callable returning the current setting
        self.angle = 0.0
        self.setMinimumSize(230, 190)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._tick)

    def _tick(self) -> None:
        self.angle = (self.angle + 0.6) % 360
        self.update()

    def showEvent(self, event):
        self.apply()
        super().showEvent(event)

    def hideEvent(self, event):
        self.timer.stop()
        super().hideEvent(event)

    def apply(self) -> None:
        if self.animated() and self.isVisible():
            self.timer.start(40)
        else:
            self.timer.stop()

    def paintEvent(self, _event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        radius = min(self.width(), self.height() - 46) / 2 - 8
        centre = QPointF(self.width() / 2, radius + 8)
        glow = QRadialGradient(centre, radius * 1.15)
        glow.setColorAt(0, colour(theme.ACCENT, 70))
        glow.setColorAt(1, colour(theme.ACCENT, 0))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(glow)
        painter.drawEllipse(centre, radius * 1.15, radius * 1.15)
        painter.setBrush(Qt.BrushStyle.NoBrush)

        def arc(r: float, start: float, span: float, width: float, alpha: int, tint: str = theme.ACCENT):
            pen = QPen(colour(tint, alpha), width)
            pen.setCapStyle(Qt.PenCapStyle.FlatCap)
            painter.setPen(pen)
            painter.drawArc(QRectF(centre.x() - r, centre.y() - r, 2 * r, 2 * r), int(start * 16), int(span * 16))

        arc(radius, 0, 360, 1, 55)
        for offset in (0, 120, 240):
            arc(radius * 0.93, self.angle + offset, 70, 3, 200)
            arc(radius * 0.76, -self.angle * 1.6 + offset + 40, 88, 6, 120)
        for index in range(48):
            angle = math.radians(index * 7.5 + self.angle * 0.35)
            direction = QPointF(math.cos(angle), math.sin(angle))
            painter.setPen(QPen(colour(theme.ACCENT, 150 if index % 4 == 0 else 60), 1.2))
            painter.drawLine(centre + direction * radius * 0.83, centre + direction * radius * 0.88)
        arc(radius * 0.60, self.angle * 2.2, 250, 2, 235, theme.ACCENT_BRIGHT)
        arc(radius * 0.50, 0, 360, 1, 80, theme.CYAN)
        size = int(radius * 0.62)
        painter.drawPixmap(int(centre.x() - size / 2), int(centre.y() - size / 2),
                           icons.pixmap("lock", size, theme.ACCENT_BRIGHT, 2.0))
        painter.setFont(display_font(11, spacing=0.6))
        painter.setPen(colour("#cfe3da"))
        painter.drawText(QRectF(0, self.height() - 40, self.width(), 40), Qt.AlignmentFlag.AlignCenter,
                         "Digital Forensics\nAt Your Fingertips")
