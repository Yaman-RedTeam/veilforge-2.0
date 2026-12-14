"""Painting helpers shared by the custom widgets."""

from __future__ import annotations

from PySide6.QtCore import QEasingCurve, QPointF, QRectF, Qt, QVariantAnimation
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QLinearGradient, QPainter, QPainterPath, QPen

from . import theme


def colour(value: str, alpha: int = 255) -> QColor:
    result = QColor(value)
    result.setAlpha(alpha)
    return result


def display_font(size: float, weight: QFont.Weight = QFont.Weight.Bold, spacing: float = 0.0) -> QFont:
    font = QFont(theme.DISPLAY_FONT)
    font.setPointSizeF(size)
    font.setWeight(weight)
    if spacing:
        font.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, spacing)
    return font


def body_font(size: float) -> QFont:
    font = QFont(theme.BODY_FONT)
    font.setPointSizeF(size)
    return font


def mono_font(size: float) -> QFont:
    font = QFont(theme.MONO_FONT)
    font.setStyleHint(QFont.StyleHint.Monospace)
    font.setPointSizeF(size)
    return font


def brand_width(font: QFont) -> float:
    return QFontMetricsF(font).horizontalAdvance("YAMAN.REDTEAM")


def draw_brand(painter: QPainter, x: float, baseline: float, font: QFont) -> None:
    """The developer name: "YAMAN" in white, ".REDTEAM" in red."""
    painter.setFont(font)
    painter.setPen(colour(theme.BRAND_NAME))
    painter.drawText(QPointF(x, baseline), "YAMAN")
    painter.setPen(colour(theme.CRIMSON))
    painter.drawText(QPointF(x + QFontMetricsF(font).horizontalAdvance("YAMAN"), baseline), ".REDTEAM")


def accent_of(widget) -> str:
    """The module colour of the page this widget sits on."""
    while widget is not None:
        tint = getattr(widget, "module_accent", None)
        if tint:
            return tint
        widget = widget.parentWidget()
    return theme.ACCENT


def chamfer(rect: QRectF, cut: float = 12.0) -> QPainterPath:
    """Rectangle with the top-left and bottom-right corners cut."""
    path = QPainterPath()
    path.moveTo(rect.left() + cut, rect.top())
    path.lineTo(rect.right() - 3, rect.top())
    path.lineTo(rect.right(), rect.top() + 3)
    path.lineTo(rect.right(), rect.bottom() - cut)
    path.lineTo(rect.right() - cut, rect.bottom())
    path.lineTo(rect.left() + 3, rect.bottom())
    path.lineTo(rect.left(), rect.bottom() - 3)
    path.lineTo(rect.left(), rect.top() + cut)
    path.closeSubpath()
    return path


def glow_path(painter: QPainter, path: QPainterPath, tint: str, strength: float = 1.0) -> None:
    """A soft neon halo made of widening translucent strokes."""
    painter.setBrush(Qt.BrushStyle.NoBrush)
    for width, alpha in ((7.0, 10), (4.5, 20), (2.4, 42)):
        painter.setPen(QPen(colour(tint, min(255, int(alpha * strength))), width))
        painter.drawPath(path)


def panel(
    painter: QPainter, rect: QRectF, tint: str = theme.ACCENT, glow: float = 0.0, cut: float = 12.0,
    fill_alpha: int = 215,
) -> None:
    """Draw a translucent "glass" panel with a lit edge and corner brackets."""
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    path = chamfer(rect, cut)
    fill = QLinearGradient(rect.topLeft(), rect.bottomRight())
    fill.setColorAt(0.0, colour("#14252a", fill_alpha))
    fill.setColorAt(0.55, colour("#0a1217", fill_alpha))
    fill.setColorAt(1.0, colour("#0a1a18", fill_alpha))
    painter.fillPath(path, fill)
    if glow > 0:
        glow_path(painter, path, tint, glow)
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.setPen(QPen(colour(tint, int(70 + 110 * min(glow, 1.0))), 1.0))
    painter.drawPath(path)
    painter.setPen(QPen(colour(tint, 235), 2.0))
    painter.drawLine(QPointF(rect.left(), rect.top() + cut), QPointF(rect.left() + cut, rect.top()))
    painter.drawLine(QPointF(rect.left() + cut, rect.top()), QPointF(rect.left() + cut + 22, rect.top()))
    painter.drawLine(QPointF(rect.right(), rect.bottom() - cut), QPointF(rect.right() - cut, rect.bottom()))
    painter.drawLine(QPointF(rect.right() - cut, rect.bottom()), QPointF(rect.right() - cut - 22, rect.bottom()))


class Fader(QVariantAnimation):
    """A 0..1 value that eases towards a target and repaints its widget (hover effects)."""

    def __init__(self, widget, duration: int = 160):
        super().__init__(widget)
        self.value = 0.0
        self.setDuration(duration)
        self.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.valueChanged.connect(self._changed)
        self.widget = widget

    def _changed(self, value) -> None:
        self.value = float(value)
        self.widget.update()

    def to(self, target: float) -> None:
        self.stop()
        self.setStartValue(self.value)
        self.setEndValue(float(target))
        self.start()
