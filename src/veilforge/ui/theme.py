"""Design tokens and the Qt style sheet: black and graphite with neon emerald."""

BG = "#080b0f"
SURFACE = "#0d141a"
SURFACE_2 = "#101820"
BORDER = "#1d3a34"
TEXT = "#eaf4ef"
BRAND_NAME = "#ffffff"
MUTED = "#8aa39a"
ACCENT = "#14e38a"
ACCENT_BRIGHT = "#4dffb0"
ACCENT_DARK = "#0b4a33"
CYAN = "#22d3ee"
CRIMSON = "#ff3b5c"
PURPLE = "#b57cff"
BLUE = "#38b6ff"
DANGER = "#ff5470"
WARNING = "#ffc247"
INFO = "#38b6ff"

# One colour per module, used for its icon, highlights and card borders everywhere.
MODULE = {
    "dashboard": "#00ff9d",
    "hide": "#ffd43b",
    "extract": "#168bff",
    "forensics": "#00d9ff",
    "bitplane": "#ff315a",
    "metadata": "#00e5d4",
    "reports": "#ff941f",
    "settings": "#aab4c0",
    "about": "#a66bff",
}

SEVERITY = {"High": DANGER, "Medium": WARNING, "Low": INFO, "Info": MUTED}

# Fonts that ship with Windows; nothing extra is bundled.
DISPLAY_FONT = "Bahnschrift"
BODY_FONT = "Segoe UI"
MONO_FONT = "Cascadia Mono"
MONO_STACK = "'Cascadia Mono', 'Consolas'"

STYLE = f"""
* {{ font-family: '{BODY_FONT}'; font-size: 10pt; color: {TEXT}; }}
QMainWindow, QDialog, QMessageBox {{ background: {BG}; }}
#content, #page, #pageBody, QStackedWidget {{ background: transparent; }}
QScrollArea {{ background: transparent; border: none; }}
QLabel {{ background: transparent; }}
#pageTitle {{ font-family: '{DISPLAY_FONT}'; font-size: 25pt; font-weight: 700; letter-spacing: 1px; }}
#muted {{ color: {MUTED}; }}
#brandBy {{ font-family: '{DISPLAY_FONT}'; color: {ACCENT}; font-size: 9pt; font-weight: 600; letter-spacing: 2px; }}
#cardTitle {{ font-family: '{DISPLAY_FONT}'; font-weight: 700; font-size: 12pt; letter-spacing: 1px; }}
#mono {{ font-family: {MONO_STACK}; color: {MUTED}; font-size: 9pt; }}
#keyName {{ color: {MUTED}; font-size: 9pt; }}
#keyValue {{ font-family: {MONO_STACK}; font-size: 9pt; }}

QPushButton {{ background: rgba(16, 34, 32, 200); border: 1px solid {BORDER}; border-radius: 4px;
    padding: 7px 16px; font-family: '{DISPLAY_FONT}'; font-size: 10.5pt; letter-spacing: 1px; }}
QPushButton:hover {{ border-color: {ACCENT}; background: rgba(20, 227, 138, 38); color: {ACCENT_BRIGHT}; }}
QPushButton:focus {{ border-color: {CYAN}; }}
QPushButton:pressed {{ background: {ACCENT_DARK}; }}
QPushButton:disabled {{ color: #4b605a; border-color: #172421; background: rgba(12, 18, 22, 160); }}
QPushButton:checked {{ background: {ACCENT_DARK}; border-color: {ACCENT}; color: {ACCENT_BRIGHT}; }}
QPushButton#primary {{ background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #0fbf74, stop:1 {ACCENT_BRIGHT});
    color: #02150d; border: 1px solid {ACCENT_BRIGHT}; font-weight: 700; padding: 10px 24px; }}
QPushButton#primary:hover {{ background: {ACCENT_BRIGHT}; color: #02150d; border-color: #c4ffe4; }}
QPushButton#primary:disabled {{ background: rgba(11, 74, 51, 120); color: #5d8a76; border-color: #174433; }}
QPushButton#link {{ background: transparent; border: 1px solid transparent; color: {ACCENT}; padding: 3px 8px; }}
QPushButton#link:hover {{ color: {ACCENT_BRIGHT}; border-color: {BORDER}; }}
QPushButton#chip {{ border-radius: 3px; padding: 4px 12px; font-size: 9.5pt; }}
QPushButton#bit {{ padding: 8px 0; font-family: {MONO_STACK}; font-size: 11pt; }}
QPushButton#bit:checked {{ background: {ACCENT}; color: #02150d; border-color: {ACCENT_BRIGHT}; }}

QLineEdit, QPlainTextEdit, QComboBox {{ background: rgba(4, 8, 11, 215); border: 1px solid {BORDER};
    border-radius: 4px; padding: 7px 10px; selection-background-color: {ACCENT_DARK}; }}
QLineEdit:hover, QPlainTextEdit:hover, QComboBox:hover {{ border-color: #2b5a4f; }}
QLineEdit:focus, QPlainTextEdit:focus, QComboBox:focus {{ border-color: {ACCENT}; }}
#terminal {{ font-family: {MONO_STACK}; font-size: 10pt; color: #b9ffdc; background: rgba(2, 8, 7, 235); }}
#hash {{ font-family: {MONO_STACK}; color: {CYAN}; }}
QComboBox QAbstractItemView {{ background: {SURFACE_2}; selection-background-color: {ACCENT_DARK};
    border: 1px solid {BORDER}; }}
QTableWidget, QListWidget {{ background: rgba(6, 11, 15, 200); border: 1px solid {BORDER}; border-radius: 4px;
    gridline-color: #132420; alternate-background-color: rgba(20, 227, 138, 10); outline: 0; }}
QTableWidget::item {{ padding: 4px 8px; }}
QTableWidget::item:selected, QListWidget::item:selected {{ background: {ACCENT_DARK}; color: {TEXT}; }}
QListWidget::item {{ padding: 7px; border-bottom: 1px solid #111f1c; }}
QListWidget::item:hover {{ background: rgba(20, 227, 138, 22); }}
#activity {{ background: transparent; border: none; }}
#activity::item {{ padding: 3px; border: none; }}
QHeaderView {{ background: transparent; }}
QHeaderView::section {{ background: {SURFACE_2}; border: none; border-bottom: 1px solid {ACCENT_DARK};
    padding: 8px; font-family: '{DISPLAY_FONT}'; font-weight: 600; letter-spacing: 1px; color: {ACCENT}; }}
QTableCornerButton::section {{ background: {SURFACE_2}; border: none; }}
QTextBrowser {{ background: #ffffff; border: 1px solid {BORDER}; border-radius: 4px; color: #17201c; }}
QTabWidget::pane {{ border: 1px solid {BORDER}; border-radius: 4px; top: -1px; background: rgba(9, 15, 20, 190); }}
QTabBar::tab {{ background: transparent; padding: 9px 20px; color: {MUTED}; border-bottom: 2px solid transparent;
    font-family: '{DISPLAY_FONT}'; font-size: 10.5pt; letter-spacing: 1px; }}
QTabBar::tab:hover {{ color: {TEXT}; }}
QTabBar::tab:selected {{ color: {ACCENT_BRIGHT}; border-bottom: 2px solid {ACCENT};
    background: rgba(20, 227, 138, 26); }}
QScrollBar:vertical {{ background: transparent; width: 9px; margin: 0; }}
QScrollBar:horizontal {{ background: transparent; height: 9px; margin: 0; }}
QScrollBar::handle {{ background: #1c3b34; border-radius: 4px; min-height: 30px; min-width: 30px; }}
QScrollBar::handle:hover {{ background: {ACCENT_DARK}; }}
QScrollBar::add-line, QScrollBar::sub-line, QScrollBar::add-page, QScrollBar::sub-page
    {{ background: none; height: 0; width: 0; }}
QToolTip {{ background: {SURFACE_2}; border: 1px solid {ACCENT}; color: {TEXT}; padding: 4px; }}
"""


def mix(first: str, second: str, amount: float) -> str:
    """Blend two "#rrggbb" colours; 0 gives ``first``, 1 gives ``second``."""
    pairs = [(int(first[i:i + 2], 16), int(second[i:i + 2], 16)) for i in (1, 3, 5)]
    return "#" + "".join(f"{round(a + (b - a) * amount):02x}" for a, b in pairs)


def accent_style(tint: str) -> str:
    """The parts of the style sheet that follow a page's module colour."""
    rgb = ", ".join(str(int(tint[i:i + 2], 16)) for i in (1, 3, 5))
    light, dark = mix(tint, "#ffffff", 0.35), mix(tint, BG, 0.68)
    return f"""
QPushButton:hover {{ border-color: {tint}; background: rgba({rgb}, 38); color: {light}; }}
QPushButton:focus {{ border-color: {tint}; }}
QPushButton:pressed {{ background: {dark}; }}
QPushButton:checked {{ background: {dark}; border-color: {tint}; color: {light}; }}
QPushButton:disabled {{ color: #4b605a; border-color: #172421; background: rgba(12, 18, 22, 160); }}
QPushButton#primary {{ background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 {tint}, stop:1 {light});
    color: #05090c; border: 1px solid {light}; }}
QPushButton#primary:hover {{ background: {light}; color: #05090c; }}
QPushButton#primary:disabled {{ background: rgba({rgb}, 45); color: {mix(tint, BG, 0.4)};
    border-color: rgba({rgb}, 80); }}
QPushButton#link {{ background: transparent; border: 1px solid transparent; color: {tint}; }}
QPushButton#link:hover {{ color: {light}; border-color: {dark}; }}
QPushButton#bit:checked {{ background: {tint}; color: #05090c; border-color: {light}; }}
QLineEdit:focus, QPlainTextEdit:focus, QComboBox:focus {{ border-color: {tint}; }}
QLineEdit, QPlainTextEdit, QComboBox {{ selection-background-color: {dark}; }}
QTableWidget::item:selected, QListWidget::item:selected {{ background: {dark}; }}
QListWidget::item:hover {{ background: rgba({rgb}, 22); }}
QHeaderView::section {{ color: {tint}; border-bottom: 1px solid {dark}; }}
QTabBar::tab:selected {{ color: {light}; border-bottom: 2px solid {tint}; background: rgba({rgb}, 26); }}
"""
