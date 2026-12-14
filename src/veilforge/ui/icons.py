"""Original line icons and logo, drawn from inline SVG."""

from __future__ import annotations

from PySide6.QtCore import QByteArray, QRectF, Qt
from PySide6.QtGui import QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer

from . import theme

_FILE = "<path d='M6 3h8l5 5v13H6Z'/><path d='M14 3v5h5'/>"

_PATHS = {
    "dashboard": "<path d='M3 11.5 12 4l9 7.5'/><path d='M5.5 10v10h5v-6h3v6h5V10'/>",
    "hide": "<path d='M13 19H4a1 1 0 0 1-1-1V5a1 1 0 0 1 1-1h15a1 1 0 0 1 1 1v6'/><path d='M3 15l5-5 4 4'/>"
    "<circle cx='14.5' cy='8.5' r='1.5'/><rect x='14' y='16' width='8' height='6' rx='1'/>"
    "<path d='M16 16v-1.5a2 2 0 0 1 4 0V16'/>",
    "extract": "<circle cx='10' cy='10' r='7'/><path d='M15 15l6 6'/><path d='M7.5 9a3 3 0 0 1 3-2.5'/>",
    "forensics": "<path d='M5 11a7 7 0 0 1 14 0c0 3 .3 5 1 6.5'/><path d='M8 11a4 4 0 0 1 8 0c0 4 .8 6.5 1.8 8.5'/>"
    "<path d='M11 11a1 1 0 0 1 2 0c0 4.5 1 7.500 2.200 10'/><path d='M8 14.5c.2 2.500 1 4.500 2.200 6.5'/>"
    "<path d='M5 14c0 1.500.3 3 .8 4.200'/>",
    "bitplane": "<path d='M12 3 21 8 12 13 3 8Z'/><path d='M3 12.5 12 17.5 21 12.5'/><path d='M3 17 12 22 21 17'/>",
    "metadata": _FILE + "<path d='M9 12h3M9 16h2'/><circle cx='16' cy='16.5' r='3.200'/><path d='M16 16v2M16 14.8v.1'/>",
    "reports": "<path d='M5 20V12M12 20V4M19 20V9'/><path d='M3 21h18'/>",
    "document": _FILE + "<path d='M9 12h7M9 16h7'/>",
    "settings": "<circle cx='12' cy='12' r='3'/><path d='M12 2.500v3M12 18.500v3M2.500 12h3M18.500 12h3M5.300 5.300l2.100 2.100"
    "M16.600 16.600l2.100 2.100M5.300 18.700l2.100-2.100M16.600 7.400l2.100-2.100'/><circle cx='12' cy='12' r='6.500'/>",
    "about": "<circle cx='12' cy='12' r='9'/><path d='M12 11v6M12 7.500v.5'/>",
    "image": "<rect x='3' y='4' width='18' height='16' rx='2'/><circle cx='9' cy='9.500' r='1.600'/>"
    "<path d='M4 18l5-5 4 4 3-3 4 4'/>",
    "upload": "<path d='M12 16V4M7 9l5-5 5 5'/><path d='M4 15v5h16v-5'/>",
    "shield": "<path d='M12 3 20 6v6c0 5-3.500 7.800-8 9-4.500-1.200-8-4-8-9V6Z'/><path d='M8.500 12l2.500 2.500 4.500-5'/>",
    "check": "<circle cx='12' cy='12' r='9'/><path d='M8 12.500l2.800 2.700L16 9.500'/>",
    "warning": "<path d='M12 4 22 20H2Z'/><path d='M12 10v4M12 17v.2'/>",
    "error": "<circle cx='12' cy='12' r='9'/><path d='M9 9l6 6M15 9l-6 6'/>",
    "arrow": "<circle cx='12' cy='12' r='9.500'/><path d='M7.500 12h9M13 8.500l3.500 3.500-3.500 3.500'/>",
    "pulse": "<path d='M2 13h4l2.500-7 4.500 13 3-9 1.500 3H22'/>",
    "lock": "<rect x='5' y='10.500' width='14' height='10.500' rx='1.500'/><path d='M8 10.500V7.500a4 4 0 0 1 8 0v3'/>"
    "<circle cx='12' cy='15' r='1.300'/><path d='M12 16.300v1.700'/>",
    "eye": "<path d='M2 12s3.500-6.500 10-6.500S22 12 22 12s-3.500 6.500-10 6.500S2 12 2 12Z'/><circle cx='12' cy='12' r='2.800'/>",
    "copy": "<rect x='9' y='9' width='11' height='12' rx='1'/><path d='M15 9V4H4v12h5'/>",
    "folder": "<path d='M3 6h6l2 2.500h10V19H3Z'/>",
    "braces": "<path d='M9 4c-3 0-1.500 6-5 8 3.500 2 2 8 5 8M15 4c3 0 1.500 6 5 8-3.500 2-2 8-5 8'/>",
    "globe": "<circle cx='12' cy='12' r='9'/><path d='M3 12h18M12 3c3 2.500 3 15.500 0 18M12 3c-3 2.500-3 15.500 0 18'/>",
}

LOGO_SVG = (
    "<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 64 64'>"
    "<path d='M32 3 57 17v30L32 61 7 47V17Z' fill='#0f1a16' stroke='#14e38a' stroke-width='3.5' "
    "stroke-linejoin='round'/>"
    "<path d='M19 21 32 46 45 21' fill='none' stroke='#4dffb0' stroke-width='6' stroke-linecap='round' "
    "stroke-linejoin='round'/>"
    "<circle cx='32' cy='20' r='3.5' fill='#4dffb0'/></svg>"
)


def _render(svg: str, size: int) -> QPixmap:
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    QSvgRenderer(QByteArray(svg.encode())).render(painter, QRectF(0, 0, size, size))
    painter.end()
    return pixmap


def pixmap(name: str, size: int = 22, colour: str = theme.ACCENT, stroke: float = 1.7) -> QPixmap:
    svg = (
        "<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' "
        f"stroke='{colour}' stroke-width='{stroke}' stroke-linecap='round' stroke-linejoin='round'>{_PATHS[name]}</svg>"
    )
    result = _render(svg, size * 2)
    result.setDevicePixelRatio(2)
    return result


def icon(name: str, colour: str = theme.ACCENT) -> QIcon:
    return QIcon(pixmap(name, 24, colour))


def logo(size: int) -> QPixmap:
    result = _render(LOGO_SVG, size * 2)
    result.setDevicePixelRatio(2)
    return result


def app_icon() -> QIcon:
    result = QIcon()
    for size in (16, 24, 32, 48, 64, 128, 256):
        result.addPixmap(_render(LOGO_SVG, size))
    return result
