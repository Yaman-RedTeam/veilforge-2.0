"""Names and kinds of hidden files. A recovered name comes from whoever made the image."""

from __future__ import annotations

import unicodedata
from pathlib import PurePath

KINDS = {
    "Document": (".pdf", ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx", ".odt", ".ods", ".rtf", ".txt", ".csv"),
    "Photo": (".png", ".jpg", ".jpeg", ".bmp", ".gif", ".tif", ".tiff", ".webp", ".heic"),
    "Audio": (".mp3", ".wav", ".m4a", ".aac", ".flac", ".ogg", ".opus", ".wma"),
    "Video": (".mp4", ".mkv", ".mov", ".avi", ".webm", ".wmv", ".3gp", ".m4v"),
}
# Opening one of these can run code.
_RISKY = frozenset(
    ".exe .com .scr .pif .cpl .dll .msi .msp .bat .cmd .ps1 .psm1 .vbs .vbe .js .jse .wsf .wsh .hta .jar .py "
    ".lnk .url .scf .reg .inf .chm .iso .img .vhd .vhdx .docm .xlsm .pptm .html .htm .svg".split()
)
_RESERVED = frozenset(
    ["CON", "PRN", "AUX", "NUL", *(f"COM{n}" for n in range(1, 10)), *(f"LPT{n}" for n in range(1, 10))]
)


def kind_of(name: str) -> str:
    suffix = PurePath(name).suffix.lower()
    return next((kind for kind, suffixes in KINDS.items() if suffix in suffixes), "File")


def is_risky(name: str) -> bool:
    return PurePath(name).suffix.lower() in _RISKY


def safe_filename(name: str) -> str:
    """A plain Windows file name: no folders, control or direction characters, or device names."""
    name = name.replace("\\", "/").rsplit("/", 1)[-1]
    name = "".join(c for c in name if c not in '<>:"|?*' and not unicodedata.category(c).startswith("C"))
    name = name.strip().rstrip(". ")
    if len(name) > 150:
        suffix = PurePath(name).suffix[:20]
        name = name[: 150 - len(suffix)] + suffix
    if name.split(".")[0].strip().upper() in _RESERVED:
        name = "_" + name
    return name or "recovered.bin"
