from __future__ import annotations

from PySide6.QtCore import QModelIndex, QPointF, QRectF, QSize, Qt
from PySide6.QtGui import QFontMetricsF, QPainter, QPen, QRadialGradient
from PySide6.QtWidgets import (
    QDialog, QGridLayout, QHBoxLayout, QListWidget, QListWidgetItem, QPushButton, QSizePolicy, QStyle,
    QStyledItemDelegate, QVBoxLayout, QWidget,
)

from .. import icons, theme
from ..art import Hero, HudRing
from ..effects import Fader, body_font, chamfer, colour, display_font, mono_font, panel
from ..widgets import Heading, HudCard, Page, button, label

_ACTIONS = [
    ("hide", "Hide Message", "Embed secret data into an image"),
    ("extract", "Extract Message", "Reveal hidden information"),
    ("forensics", "Image Forensics", "Analyze and inspect image evidence"),
    ("bitplane", "Bit Plane", "Explore bit planes of an image"),
    ("metadata", "Metadata", "View detailed metadata"),
    ("reports", "Reports", "Generate professional reports"),
]
# Each statistic takes the icon and colour of the module that produces it.
_STATS = [
    ("hidden", "Messages Hidden", "hide"),
    ("extracted", "Messages Extracted", "extract"),
    ("analysed", "Images Analyzed", "forensics"),
    ("reports", "Reports Generated", "reports"),
]


class FeatureCard(QPushButton):
    def __init__(self, key: str, title: str, text: str):
        super().__init__()
        self.key, self.title, self.description = key, title, text
        self.setAccessibleName(title)
        self.setToolTip(text)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedHeight(128)
        self.setMinimumWidth(188)
        self.setStyleSheet("background: transparent; border: none;")
        self.fader = Fader(self)

    def sizeHint(self) -> QSize:
        return QSize(230, 128)

    def enterEvent(self, event):
        self.fader.to(1.0)
        super().enterEvent(event)

    def leaveEvent(self, event):
        self.fader.to(0.0)
        super().leaveEvent(event)

    def paintEvent(self, _event):
        painter = QPainter(self)
        hover = max(self.fader.value, 1.0 if self.hasFocus() else 0.0)
        lift = 2 * hover
        area = QRectF(self.rect()).adjusted(4, 4 - lift, -4, -4 - lift)
        tint = theme.MODULE[self.key]
        panel(painter, area, tint, glow=0.3 + 0.9 * hover, cut=14, fill_alpha=225)
        wash = QRadialGradient(area.left() + 40, area.center().y(), area.width() * 0.75)
        wash.setColorAt(0.0, colour(tint, 30 + int(22 * hover)))
        wash.setColorAt(1.0, colour(tint, 0))
        painter.fillPath(chamfer(area, 14), wash)
        if self.isDown():
            painter.fillPath(chamfer(area, 14), colour(tint, 45))
        compact = area.width() < 240
        size = 40 if compact else 52
        left = area.left() + (14 if compact else 20)
        painter.drawPixmap(int(left), int(area.top()) + 22, icons.pixmap(self.key, size, tint, 1.7))
        x = left + size + (12 if compact else 18)
        width = area.right() - x - 10
        painter.setPen(colour("#ffffff"))
        font = display_font(13.5 if not compact else 12, spacing=0.3)
        painter.setFont(font)
        title = QFontMetricsF(font).elidedText(self.title, Qt.TextElideMode.ElideRight, width)
        painter.drawText(QPointF(x, area.top() + 37), title)
        painter.setPen(colour("#a9bdb6"))
        painter.setFont(body_font(9.3 if not compact else 8.8))
        painter.drawText(QRectF(x, area.top() + 50, width - 30, 58), Qt.TextFlag.TextWordWrap, self.description)
        arrow = icons.pixmap("arrow", 28, "#ffffff" if hover > 0.5 else tint, 1.6)
        painter.drawPixmap(int(area.right() - 40 + 3 * hover), int(area.bottom() - 40), arrow)


class StatRow(HudCard):
    def __init__(self, caption: str, icon: str, tint: str):
        super().__init__(tint, glow=0.15, hover=True)
        self.setFixedHeight(70)
        self.setMinimumWidth(176)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(18, 8, 14, 8)
        layout.setSpacing(16)
        picture = label()
        picture.setPixmap(icons.pixmap(icon, 34, tint, 1.7))
        layout.addWidget(picture)
        texts = QVBoxLayout()
        texts.setSpacing(0)
        name = label(caption)
        name.setStyleSheet(f"color: {tint}; font-family: '{theme.DISPLAY_FONT}'; font-size: 10.5pt;")
        self.value = label("0")
        self.value.setStyleSheet(f"font-family: '{theme.DISPLAY_FONT}'; font-size: 19pt; font-weight: 700;")
        texts.addWidget(name)
        texts.addWidget(self.value)
        layout.addLayout(texts, 1)

    def set_value(self, value) -> None:
        self.value.setText(str(value))


class ActivityDelegate(QStyledItemDelegate):
    """Terminal-style row: status icon, green timestamp, message."""

    def paint(self, painter: QPainter, option, index: QModelIndex) -> None:
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = QRectF(option.rect)
        if option.state & QStyle.StateFlag.State_MouseOver:
            painter.fillRect(rect, colour(theme.ACCENT, 20))
        when, text, kind = index.data(Qt.ItemDataRole.UserRole)
        x = rect.left() + 8
        if kind:
            tint = theme.ACCENT if kind == "ok" else theme.CYAN
            name = "check" if kind == "ok" else "about"
            painter.drawPixmap(int(x), int(rect.center().y()) - 8, icons.pixmap(name, 16, tint, 2.0))
            x += 28
        font = mono_font(9.2)
        painter.setFont(font)
        baseline = rect.center().y() + QFontMetricsF(font).capHeight() / 2
        if when:
            painter.setPen(colour(theme.ACCENT))
            painter.drawText(QPointF(x, baseline), f"[{when}]")
            x += QFontMetricsF(font).horizontalAdvance(f"[{when}]") + 16
        painter.setPen(colour("#cfe0d9"))
        shown = QFontMetricsF(font).elidedText(text, Qt.TextElideMode.ElideRight, rect.right() - x - 6)
        painter.drawText(QPointF(x, baseline), shown)
        painter.restore()

    def sizeHint(self, option, index) -> QSize:
        return QSize(100, 29)


def activity_list(entries: list[tuple[str, str]]) -> QListWidget:
    widget = QListWidget()
    widget.setObjectName("activity")
    widget.setMouseTracking(True)
    widget.setItemDelegate(ActivityDelegate(widget))
    widget.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    fill_activity(widget, entries)
    return widget


def fill_activity(widget: QListWidget, entries: list[tuple[str, str]]) -> None:
    widget.clear()
    for when, text in entries:
        kind = "info" if text.startswith(("Application", "Created")) else "ok"
        item = QListWidgetItem()
        item.setData(Qt.ItemDataRole.UserRole, (when, text, kind))
        item.setData(Qt.ItemDataRole.AccessibleTextRole, f"{when} {text}")
        item.setToolTip(f"{when}  {text}".replace("<", "‹"))
        widget.addItem(item)


class ActivityDialog(QDialog):
    def __init__(self, parent, entries: list[tuple[str, str]]):
        super().__init__(parent)
        self.setWindowTitle("Session activity")
        self.resize(660, 440)
        layout = QVBoxLayout(self)
        layout.addWidget(Heading(f"Session activity ({len(entries)})", "pulse"))
        self.list = activity_list(entries)
        layout.addWidget(self.list)
        layout.addWidget(label("Kept in memory only, until you close the app.", "muted"))
        layout.addWidget(button("Close", self.accept))


class DashboardPage(Page):
    def __init__(self, state, navigate):
        super().__init__("Dashboard", "", header=False)
        self.state = state
        self.body.setContentsMargins(18, 6, 18, 14)
        self.hero = Hero()
        self.body.addWidget(self.hero)

        self.actions = {}
        self.cards = QGridLayout()
        self.cards.setSpacing(6)
        for key, title, text in _ACTIONS:
            tile = FeatureCard(key, title, text)
            tile.clicked.connect(lambda _=False, k=key: navigate(k))
            self.actions[key] = tile

        activity_frame = HudCard(glow=0.12)
        activity_frame.setMinimumHeight(186)
        inner = QVBoxLayout(activity_frame)
        inner.setContentsMargins(20, 14, 18, 16)
        header = QHBoxLayout()
        header.addWidget(Heading("Recent Activity", "pulse"), 1)
        self.view_all_button = button("View All  →", self.view_all)
        self.view_all_button.setObjectName("link")
        header.addWidget(self.view_all_button)
        inner.addLayout(header)
        self.activity = activity_list([])
        self.activity.setMinimumHeight(96)
        inner.addWidget(self.activity, 1)

        self.main = QWidget()
        main = QVBoxLayout(self.main)
        main.setContentsMargins(0, 0, 0, 0)
        main.setSpacing(8)
        main.addLayout(self.cards)
        main.addWidget(activity_frame, 1)

        self.tiles = {}
        stats = HudCard(glow=0.3)
        outer = QVBoxLayout(stats)
        outer.setContentsMargins(16, 13, 16, 13)
        outer.addWidget(Heading("Session Statistics", "reports"))
        self.stat_grid = QGridLayout()
        self.stat_grid.setSpacing(4)
        outer.addLayout(self.stat_grid)
        for key, caption, module in _STATS:
            self.tiles[key] = StatRow(caption, module, theme.MODULE[module])
        self.ring = HudRing(lambda: state.settings.animations)

        self.side = QWidget()
        side = QVBoxLayout(self.side)
        side.setContentsMargins(0, 0, 0, 0)
        side.setSpacing(8)
        side.addWidget(stats)
        side.addWidget(self.ring, 1)
        self.side.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Expanding)

        self.split = QGridLayout()
        self.split.setSpacing(10)
        self.body.addLayout(self.split, 1)
        self._shape = None
        self._tight = None
        self.arrange(1200)

        state.activity_changed.connect(self.refresh)
        self.refresh()

    def arrange(self, width: int) -> None:
        """Choose one or two columns, and how many cards per row, for this width."""
        beside = width >= 980
        left = width - 36 - (312 if beside else 0)
        columns = 3 if left >= 610 else 2
        stat_columns = 1 if beside else (4 if width >= 800 else 2)
        if self._shape == (beside, columns, stat_columns):
            return
        self._shape = (beside, columns, stat_columns)
        for index, tile in enumerate(self.actions.values()):
            self.cards.addWidget(tile, index // columns, index % columns)
        for column in range(3):
            self.cards.setColumnStretch(column, 1 if column < columns else 0)
        for index, tile in enumerate(self.tiles.values()):
            self.stat_grid.addWidget(tile, index // stat_columns, index % stat_columns)
        self.split.addWidget(self.main, 0, 0)
        self.split.addWidget(self.side, *((0, 1) if beside else (1, 0)))
        self.split.setColumnStretch(0, 1)
        self.split.setColumnStretch(1, 0)
        self.side.setFixedWidth(302) if beside else self.side.setMaximumWidth(16777215)
        if not beside:
            self.side.setMinimumWidth(0)
        self.ring.setVisible(beside)

    def fit_height(self, height: int) -> None:
        """Shrink the banner and statistics on short windows so the page fits without scrolling."""
        tight = height < 830
        if tight == self._tight:
            return
        self._tight = tight
        self.hero.setFixedHeight(188 if tight else 220)
        for tile in self.tiles.values():
            tile.setFixedHeight(62 if tight else 70)
        self.ring.setMinimumHeight(150 if tight else 190)

    def resizeEvent(self, event):
        self.fit_height(event.size().height())
        self.arrange(event.size().width())
        super().resizeEvent(event)

    def refresh(self) -> None:
        for key, tile in self.tiles.items():
            tile.set_value(self.state.counts[key])
        fill_activity(self.activity, self.state.activity)

    def view_all(self) -> None:
        ActivityDialog(self, self.state.activity).exec()
