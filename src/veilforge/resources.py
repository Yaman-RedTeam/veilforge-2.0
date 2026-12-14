"""Locate bundled text files, both from source and in the packaged build."""

from __future__ import annotations

import sys
from pathlib import Path


def base_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent))
    return Path(__file__).resolve().parents[2]


def read_notice(name: str) -> str:
    try:
        return (base_dir() / name).read_text(encoding="utf-8")
    except OSError:
        return f"{name} was not found. It is available in the project repository."
