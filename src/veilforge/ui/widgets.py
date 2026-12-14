"""Reusable widgets of the design system."""

from __future__ import annotations

from pathlib import Path

import numpy as np
from PySide6.QtCore import QPointF, QRectF, QSize, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import (
    QDesktopServices, QFontMetrics, QImage, QImageReader, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap,
)
from PySide6.QtWidgets import (
    QBoxLayout, QCheckBox, QFileDialog, QFrame, QGridLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton,
    QScrollArea, QSizePolicy, QVBoxLayout, QWidget,
)

from ..core.images import FILE_FILTER
from . import icons, theme
from .effects import Fader, accent_of, body_font, chamfer, colour, display_font, glow_path, mono_font, panel


def label(text: str = "", name: str = "", wrap: bool = False, selectable: bool = False) -> QLabel:
    widget = QLabel(text)
    widget.setTextFormat(Qt.TextFormat.PlainText)  # file names and metadata are untrusted
    if name:
        widget.setObjectName(name)
    widget.setWordWrap(wrap)
    if selectable:
        widget.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
    return widget


def icon_label(name: str, size: int, stroke: float = 1.7) -> QLabel:
    """An icon that takes its module's colour, or else the colour of the page it is on."""
    widget = label()
    for key, value in (("icon_name", name), ("icon_size", size), ("icon_stroke", stroke)):
        widget.setProperty(key, value)
    widget.setPixmap(icons.pixmap(name, size, theme.MODULE.get(name, theme.ACCENT), stroke))
    return widget


def apply_accent(root: QWidget, tint: str) -> None:
    """Colour a page for its module. Icons that lead to another module keep that module's colour."""
    root.module_accent = tint
    root.setStyleSheet(theme.accent_style(tint))
    for widget in root.findChildren(QWidget):
        if isinstance(widget, DropZone):
            widget.refresh_icon()
        elif isinstance(widget, StatTile):
            widget.set_value(widget.value.text(), widget.value_tint)
        elif isinstance(widget, QLineEdit):
            for action in widget.actions():
                if action.data():
                    action.setIcon(icons.icon(action.data(), tint))
        name = widget.property("icon_name")
        if not name:
            continue
        shade = tint if widget.property("follow_page") else theme.MODULE.get(name, tint)
        if isinstance(widget, QLabel):
            size, stroke = widget.property("icon_size"), widget.property("icon_stroke")
            widget.setPixmap(icons.pixmap(name, size, shade, stroke))
        elif widget.objectName() != "primary":  # primary buttons keep their dark icon
            widget.setIcon(icons.icon(name, shade))


def button(text: str, handler=None, primary: bool = False, icon: str = "") -> QPushButton:
    widget = QPushButton(text)
    widget.setCursor(Qt.CursorShape.PointingHandCursor)
    if primary:
        widget.setObjectName("primary")
    if icon:
        widget.setProperty("icon_name", icon)
        widget.setIcon(icons.icon(icon, "#02150d" if primary else theme.ACCENT))
        widget.setIconSize(QSize(17, 17))
    if handler:
        widget.clicked.connect(lambda _=False: handler())
    return widget


class ElidedLabel(QLabel):
    """One line of text, shortened in the middle when it does not fit (long file names)."""

    def __init__(self, text: str, name: str = ""):
        super().__init__()
        self.setTextFormat(Qt.TextFormat.PlainText)
        if name:
            self.setObjectName(name)
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.full_text = ""
        self.set_full_text(text)

    def set_full_text(self, text: str) -> None:
        self.full_text = text
        self.setToolTip(text.replace("<", "‹"))
        self._fit()

    def _fit(self) -> None:
        self.setText(self.fontMetrics().elidedText(self.full_text, Qt.TextElideMode.ElideMiddle, max(40, self.width())))

    def resizeEvent(self, event):
        self._fit()
        super().resizeEvent(event)


class HudCard(QFrame):
    """A translucent panel with a lit, chamfered edge."""

    def __init__(self, tint: str | None = None, glow: float = 0.0, hover: bool = False):
        super().__init__()
        self.setObjectName("card")
        self.tint, self.glow = tint, glow
        self.fader = Fader(self) if hover else None

    def set_tint(self, tint: str | None, glow: float | None = None) -> None:
        self.tint = tint
        if glow is not None:
            self.glow = glow
        self.update()

    def enterEvent(self, event):
        if self.fader:
            self.fader.to(1.0)
        super().enterEvent(event)

    def leaveEvent(self, event):
        if self.fader:
            self.fader.to(0.0)
        super().leaveEvent(event)

    def paintEvent(self, _event):
        painter = QPainter(self)
        hover = self.fader.value if self.fader else 0.0
        panel(painter, QRectF(self.rect()).adjusted(4, 4, -4, -4), self.tint or accent_of(self),
              self.glow + 0.8 * hover)


class Heading(QWidget):
    """Card title with an icon."""

    def __init__(self, text: str, icon: str = "", tint: str | None = None):
        super().__init__()
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 2)
        layout.setSpacing(9)
        if icon:
            picture = icon_label(icon, 20, 1.9)
            picture.setProperty("follow_page", True)  # a heading glyph is part of its page
            if tint:
                picture = label()
                picture.setPixmap(icons.pixmap(icon, 20, tint, 1.9))
            layout.addWidget(picture)
        self.title = label(text.upper(), "cardTitle")
        layout.addWidget(self.title)
        layout.addStretch()


def card(title: str = "", icon: str = "", tint: str | None = None) -> tuple[HudCard, QVBoxLayout]:
    frame = HudCard(tint)
    layout = QVBoxLayout(frame)
    layout.setContentsMargins(20, 17, 20, 19)
    layout.setSpacing(10)
    if title:
        layout.addWidget(Heading(title, icon, tint))
    return frame, layout


def open_path(path: Path) -> None:
    QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))


def pick_image(parent) -> str:
    return QFileDialog.getOpenFileName(parent, "Choose an image", "", FILE_FILTER)[0]


def to_pixmap(array: np.ndarray) -> QPixmap:
    """Greyscale array to pixmap."""
    data = np.ascontiguousarray(array, dtype=np.uint8)
    image = QImage(data.data, data.shape[1], data.shape[0], data.shape[1], QImage.Format.Format_Grayscale8)
    return QPixmap.fromImage(image.copy())


def load_preview(path: str, side: int = 900) -> QPixmap:
    """Decode a scaled-down preview; returns a null pixmap if the file cannot be read."""
    reader = QImageReader(str(path))
    reader.setAutoTransform(True)
    size = reader.size()
    if size.isValid() and max(size.width(), size.height()) > side:
        reader.setScaledSize(size.scaled(side, side, Qt.AspectRatioMode.KeepAspectRatio))
    return QPixmap.fromImage(reader.read())


class Columns(QWidget):
    """Two panes side by side that stack vertically when the window is narrow."""

    def __init__(self, left: QWidget, right: QWidget, ratio: tuple[int, int] = (1, 1), breakpoint: int = 860):
        super().__init__()
        self.breakpoint, self.ratio = breakpoint, ratio
        self.box = QBoxLayout(QBoxLayout.Direction.LeftToRight, self)
        self.box.setContentsMargins(0, 0, 0, 0)
        self.box.setSpacing(12)
        self.box.addWidget(left, ratio[0])
        self.box.addWidget(right, ratio[1])

    def minimumSizeHint(self) -> QSize:
        hint = super().minimumSizeHint()
        return QSize(min(hint.width(), 420), hint.height())

    def resizeEvent(self, event):
        narrow = event.size().width() < self.breakpoint
        direction = QBoxLayout.Direction.TopToBottom if narrow else QBoxLayout.Direction.LeftToRight
        if self.box.direction() != direction:
            self.box.setDirection(direction)
            for index in range(2):
                self.box.setStretch(index, 0 if narrow else self.ratio[index])
        super().resizeEvent(event)


def column(*widgets, spacing: int = 12, stretch: bool = True) -> QWidget:
    """Stack widgets (and None as a stretch) in a transparent container."""
    holder = QWidget()
    layout = QVBoxLayout(holder)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.setSpacing(spacing)
    for widget in widgets:
        if widget is None:
            layout.addStretch()
        else:
            layout.addWidget(widget)
    if stretch and None not in widgets:
        layout.addStretch()
    return holder


class AccentBar(QWidget):
    def __init__(self):
        super().__init__()
        self.setFixedWidth(12)

    def paintEvent(self, _event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        path = QPainterPath()
        path.addRoundedRect(QRectF(2, 6, 6, self.height() - 12), 1, 1)
        tint = accent_of(self)
        glow_path(painter, path, tint, 1.4)
        painter.fillPath(path, colour(tint))


class Page(QWidget):
    """A scrollable page with a title and subtitle."""

    def __init__(self, title: str, subtitle: str, header: bool = True):
        super().__init__()
        self.setObjectName("page")
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.viewport().setAutoFillBackground(False)
        body = QWidget()
        body.setObjectName("pageBody")
        self.body = QVBoxLayout(body)
        self.body.setContentsMargins(22, 14, 22, 20)
        self.body.setSpacing(12)
        self.header_icon = None
        if header:
            row = QHBoxLayout()
            row.setSpacing(10)
            row.addWidget(AccentBar())
            self.header_icon = label()
            row.addWidget(self.header_icon)
            texts = QVBoxLayout()
            texts.setSpacing(0)
            texts.addWidget(label(title.upper(), "pageTitle"))
            texts.addWidget(label(subtitle, "muted", wrap=True))
            row.addLayout(texts, 1)
            self.body.addLayout(row)
        scroll.setWidget(body)
        body.setAutoFillBackground(False)
        outer.addWidget(scroll)

    def set_module(self, key: str) -> None:
        tint = theme.MODULE[key]
        if self.header_icon:
            self.header_icon.setPixmap(icons.pixmap(key, 40, tint, 1.6))
        apply_accent(self, tint)


class Notice(QLabel):
    """Inline status banner with an icon."""

    COLOURS = {"info": theme.CYAN, "success": theme.ACCENT, "warning": theme.WARNING, "error": theme.DANGER}
    ICONS = {"info": "about", "success": "check", "warning": "warning", "error": "error"}

    def __init__(self):
        super().__init__()
        self.setTextFormat(Qt.TextFormat.PlainText)
        self.setWordWrap(True)
        self.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.kind = ""
        self.hide()

    def show_message(self, text: str, kind: str = "info") -> None:
        tint = colour(self.COLOURS[kind])
        rgb = f"{tint.red()}, {tint.green()}, {tint.blue()}"
        self.kind = kind
        self.setStyleSheet(
            f"background: rgba({rgb}, 22); border: 1px solid rgba({rgb}, 110); border-left: 3px solid rgb({rgb});"
            "border-radius: 4px; padding: 10px 14px 10px 42px;"
        )
        self.setText(text)
        self.show()

    def paintEvent(self, event):
        super().paintEvent(event)
        if self.kind:
            painter = QPainter(self)
            picture = icons.pixmap(self.ICONS[self.kind], 20, self.COLOURS[self.kind], 1.9)
            painter.drawPixmap(14, (self.height() - 20) // 2, picture)


class StatTile(HudCard):
    def __init__(self, caption: str, value: str = "—"):
        super().__init__(hover=True)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 13, 14, 13)
        layout.setSpacing(0)
        self.value = label(value, wrap=True)
        self.value.setFont(display_font(18))
        layout.addWidget(label(caption.upper(), "keyName"))
        layout.addWidget(self.value)
        self.set_value(value)

    def set_value(self, value, tint: str | None = None) -> None:
        self.value_tint = tint
        self.value.setText(str(value))
        tint = tint or theme.mix(accent_of(self), "#ffffff", 0.2)
        self.value.setStyleSheet(f"color: {tint}; font-family: '{theme.DISPLAY_FONT}'; font-size: 18pt;")


class KeyValues(QWidget):
    """Aligned property list; values can be selected and copied."""

    def __init__(self):
        super().__init__()
        self.grid = QGridLayout(self)
        self.grid.setContentsMargins(0, 0, 0, 0)
        self.grid.setHorizontalSpacing(16)
        self.grid.setVerticalSpacing(5)
        self.grid.setColumnStretch(1, 1)
        self.rows: dict[str, str] = {}

    def set_rows(self, rows: list[tuple[str, str]]) -> None:
        while self.grid.count():
            widget = self.grid.takeAt(0).widget()
            widget.hide()
            widget.deleteLater()
        self.rows = dict(rows)
        for index, (name, value) in enumerate(rows):
            key = label(name.upper(), "keyName")
            key.setAlignment(Qt.AlignmentFlag.AlignTop)
            text = label(value, "keyValue", wrap=True, selectable=True)
            text.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
            self.grid.addWidget(key, index, 0)
            self.grid.addWidget(text, index, 1)


class Meter(QWidget):
    """Thin segmented bar showing a 0..1 fraction."""

    def __init__(self):
        super().__init__()
        self.fraction = 0.0
        self.setFixedHeight(10)

    def set_fraction(self, fraction: float) -> None:
        self.fraction = fraction
        self.update()

    def paintEvent(self, _event):
        painter = QPainter(self)
        count = max(10, self.width() // 9)
        lit = 0 if self.fraction <= 0 else max(1, round(min(self.fraction, 1.0) * count))
        tint = theme.DANGER if self.fraction > 1 else accent_of(self)
        step = self.width() / count
        for index in range(count):
            painter.fillRect(QRectF(index * step, 1, step - 2.5, 8), colour(tint, 235 if index < lit else 34))


class ScanBar(QWidget):
    """Indeterminate progress: a light that sweeps across a track."""

    def __init__(self):
        super().__init__()
        self.setFixedHeight(8)
        self.phase = 0.0
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._tick)

    def _tick(self) -> None:
        self.phase = (self.phase + 0.014) % 1.0
        self.update()

    def showEvent(self, event):
        self.timer.start(16)
        super().showEvent(event)

    def hideEvent(self, event):
        self.timer.stop()
        super().hideEvent(event)

    def paintEvent(self, _event):
        painter = QPainter(self)
        tint = accent_of(self)
        painter.fillRect(QRectF(0, 3, self.width(), 2), colour(tint, 45))
        span = self.width() * 0.3
        left = -span + (self.width() + span) * self.phase
        beam = QLinearGradient(left, 0, left + span, 0)
        beam.setColorAt(0.0, colour(tint, 0))
        beam.setColorAt(0.7, colour(theme.mix(tint, "#ffffff", 0.3)))
        beam.setColorAt(1.0, colour(tint, 0))
        painter.fillRect(QRectF(left, 2, span, 4), beam)


class Toggle(QCheckBox):
    """A checkbox drawn as a switch; the whole row is clickable."""

    def __init__(self, text: str):
        super().__init__(text)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMinimumHeight(30)
        self.fader = Fader(self, 140)
        self.toggled.connect(lambda on: self.fader.to(1.0 if on else 0.0))

    def hitButton(self, position) -> bool:
        return self.rect().contains(position)

    def showEvent(self, event):
        self._sync()
        super().showEvent(event)

    def setChecked(self, checked: bool) -> None:
        super().setChecked(checked)
        self._sync()

    def _sync(self) -> None:
        self.fader.stop()
        self.fader.value = 1.0 if self.isChecked() else 0.0
        self.update()

    def sizeHint(self) -> QSize:
        return QSize(60 + QFontMetrics(self.font()).horizontalAdvance(self.text()), 30)

    def minimumSizeHint(self) -> QSize:
        return QSize(160, 30)

    def paintEvent(self, _event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        state = self.fader.value
        track = QRectF(1, self.height() / 2 - 10, 40, 20)
        tint = accent_of(self)
        painter.setPen(QPen(colour(tint, int(80 + 150 * state)) if state else colour("#3a5650"), 1.2))
        painter.setBrush(colour(tint, int(70 * state)))
        painter.drawRoundedRect(track, 10, 10)
        painter.setPen(Qt.PenStyle.NoPen)
        centre = QPointF(track.left() + 10 + 20 * state, track.center().y())
        if state > 0.5:
            painter.setBrush(colour(tint, 60))
            painter.drawEllipse(centre, 11, 11)
        painter.setBrush(colour(theme.mix(tint, "#ffffff", 0.25) if state > 0.5 else "#7d958d"))
        painter.drawEllipse(centre, 7, 7)
        painter.setPen(colour(theme.TEXT))
        painter.setFont(body_font(10))
        area = self.rect().adjusted(52, 0, 0, 0)
        painter.drawText(area, Qt.AlignmentFlag.AlignVCenter | Qt.TextFlag.TextWordWrap, self.text())
        if self.hasFocus():
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(colour(theme.CYAN, 150), 1))
            painter.drawRoundedRect(track.adjusted(-0.5, -2, 0.5, 2), 12, 12)


class ImageView(QWidget):
    """Shows a pixmap scaled to fit, keeping the aspect ratio."""

    def __init__(self, minimum: int = 160, smooth: bool = True, placeholder: str = ""):
        super().__init__()
        self.pixmap: QPixmap | None = None
        self.smooth, self.placeholder = smooth, placeholder
        self.setMinimumHeight(minimum)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

    def set_pixmap(self, pixmap: QPixmap | None) -> None:
        self.pixmap = pixmap
        self.update()

    def paintEvent(self, _event):
        painter = QPainter(self)
        if self.pixmap is None or self.pixmap.isNull():
            painter.setPen(colour(theme.MUTED))
            painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap, self.placeholder)
            return
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, self.smooth)
        ratio = self.pixmap.devicePixelRatio()
        source_width, source_height = self.pixmap.width() / ratio, self.pixmap.height() / ratio
        scale = min(self.width() / source_width, self.height() / source_height)
        width, height = source_width * scale, source_height * scale
        target = QRectF((self.width() - width) / 2, (self.height() - height) / 2, width, height)
        painter.drawPixmap(target, self.pixmap, QRectF(self.pixmap.rect()))


class Histogram(QWidget):
    def __init__(self, title: str, counts: list[int], tint: str):
        super().__init__()
        self.title, self.counts, self.tint = title, counts, tint
        self.setMinimumSize(240, 140)
        self.setToolTip(title)

    def paintEvent(self, _event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setFont(mono_font(8.5))
        painter.setPen(colour(self.tint))
        painter.drawText(4, 14, painter.fontMetrics().elidedText(self.title, Qt.TextElideMode.ElideRight, self.width() - 8))
        area = QRectF(2, 22, self.width() - 4, self.height() - 26)
        painter.setPen(QPen(colour(theme.ACCENT, 22), 1))
        for step in range(5):
            y = area.top() + area.height() * step / 4
            painter.drawLine(QPointF(area.left(), y), QPointF(area.right(), y))
        for step in range(9):
            x = area.left() + area.width() * step / 8
            painter.drawLine(QPointF(x, area.top()), QPointF(x, area.bottom()))
        peak = max(self.counts) or 1
        path = QPainterPath(area.bottomLeft())
        for index, count in enumerate(self.counts):
            path.lineTo(area.left() + area.width() * index / 255, area.bottom() - area.height() * count / peak)
        path.lineTo(area.bottomRight())
        fill = QLinearGradient(area.topLeft(), area.bottomLeft())
        fill.setColorAt(0.0, colour(self.tint, 150))
        fill.setColorAt(1.0, colour(self.tint, 20))
        painter.fillPath(path, fill)
        painter.setPen(QPen(colour(self.tint), 1.2))
        painter.drawPath(path)


class HeatMap(ImageView):
    """Block entropy as a dark-to-bright emerald map."""

    def __init__(self):
        super().__init__(minimum=220, smooth=False)

    def set_values(self, values: np.ndarray) -> None:
        level = np.clip(values / 8.0, 0, 1)
        rgb = np.stack([8 + level * 180, 20 + level * 235, 16 + level * 190], axis=2).astype(np.uint8)
        data = np.ascontiguousarray(rgb)
        image = QImage(data.data, data.shape[1], data.shape[0], data.shape[1] * 3, QImage.Format.Format_RGB888)
        self.set_pixmap(QPixmap.fromImage(image.copy()))


class DropZone(QFrame):
    """Choose an image by clicking or dropping a file."""

    selected = Signal(str)

    def __init__(self, prompt: str = "Drop an image here"):
        super().__init__()
        self.setAcceptDrops(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMinimumHeight(112)
        self.active = False
        self.fader = Fader(self)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(22, 16, 22, 16)
        layout.setSpacing(16)
        self.thumb = ImageView(minimum=72)
        self.thumb.setFixedSize(QSize(112, 76))
        self.file_icon = "upload"  # shown until there is a preview
        self.refresh_icon()
        layout.addWidget(self.thumb)
        texts = QVBoxLayout()
        texts.addStretch()
        self.title = ElidedLabel(prompt, "cardTitle")
        self.detail = label("Click or drag a file  ·  PNG, BMP, JPEG or TIFF", "muted", wrap=True)
        self.detail.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        texts.addWidget(self.title)
        texts.addWidget(self.detail)
        texts.addStretch()
        layout.addLayout(texts, 1)
        self.browse_button = button("Browse…", self.browse, icon="folder")
        layout.addWidget(self.browse_button)

    def refresh_icon(self) -> None:
        if self.file_icon:
            self.thumb.set_pixmap(icons.pixmap(self.file_icon, 46, accent_of(self), 1.5))

    def browse(self) -> None:
        path = pick_image(self)
        if path:
            self.selected.emit(path)

    def show_file(self, path: str, detail: str = "") -> None:
        self.title.set_full_text(Path(path).name)
        self.detail.setText(detail or str(path))
        preview = load_preview(path, 300)
        self.file_icon = "image" if preview.isNull() else ""
        self.thumb.set_pixmap(preview)
        self.refresh_icon()

    def _set_active(self, active: bool) -> None:
        self.active = active
        self.fader.to(1.0 if active else 0.0)

    def paintEvent(self, _event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = QRectF(self.rect()).adjusted(4, 4, -4, -4)
        path = chamfer(rect, 14)
        hover = self.fader.value
        tint = accent_of(self)
        painter.fillPath(path, colour("#0c1a1b", 205))
        if hover:
            painter.fillPath(path, colour(tint, int(26 * hover)))
            glow_path(painter, path, tint, hover * (1.4 if self.active else 0.8))
        pen = QPen(colour(tint, int(110 + 130 * hover)), 1.4)
        if not self.active:
            pen.setDashPattern([6, 5])
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(pen)
        painter.drawPath(path)

    def enterEvent(self, _event):
        if self.isEnabled():
            self.fader.to(0.55)

    def leaveEvent(self, _event):
        self.fader.to(0.0)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.browse()

    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls() and event.mimeData().urls()[0].isLocalFile():
            event.acceptProposedAction()
            self._set_active(True)

    def dragLeaveEvent(self, _event):
        self._set_active(False)

    def dropEvent(self, event):
        self._set_active(False)
        self.selected.emit(event.mimeData().urls()[0].toLocalFile())


class PasswordField(QWidget):
    changed = Signal()

    def __init__(self, placeholder: str):
        super().__init__()
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.edit = QLineEdit()
        self.edit.setEchoMode(QLineEdit.EchoMode.Password)
        self.edit.setPlaceholderText(placeholder)
        lock = self.edit.addAction(icons.icon("lock"), QLineEdit.ActionPosition.LeadingPosition)
        lock.setData("lock")
        self.edit.textChanged.connect(lambda _: self.changed.emit())
        self.toggle = button("Show", icon="eye")
        self.toggle.setCheckable(True)
        self.toggle.toggled.connect(self._toggle)
        layout.addWidget(self.edit, 1)
        layout.addWidget(self.toggle)

    def _toggle(self, visible: bool) -> None:
        self.edit.setEchoMode(QLineEdit.EchoMode.Normal if visible else QLineEdit.EchoMode.Password)
        self.toggle.setText("Hide" if visible else "Show")

    def text(self) -> str:
        return self.edit.text()

    def clear(self) -> None:
        self.edit.clear()
        self.toggle.setChecked(False)
