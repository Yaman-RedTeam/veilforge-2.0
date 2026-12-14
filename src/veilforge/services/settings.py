"""User preferences. Passwords and messages are never stored."""

from __future__ import annotations

import os
from pathlib import Path

from PySide6.QtCore import QSettings, QStandardPaths

_DEFAULTS = {"report_dir": "", "redact": False, "thumbnail": True, "animations": True}


def data_dir() -> Path:
    override = os.environ.get("VEILFORGE_DATA_DIR")
    base = Path(override) if override else Path(os.environ.get("LOCALAPPDATA", Path.home())) / "VeilForge2"
    base.mkdir(parents=True, exist_ok=True)
    return base


class Settings:
    def __init__(self):
        self.store = QSettings(str(data_dir() / "settings.ini"), QSettings.Format.IniFormat)

    def _bool(self, key: str) -> bool:
        return str(self.store.value(key, _DEFAULTS[key])).lower() in ("true", "1")

    redact = property(lambda self: self._bool("redact"), lambda self, v: self.store.setValue("redact", v))
    thumbnail = property(lambda self: self._bool("thumbnail"), lambda self, v: self.store.setValue("thumbnail", v))
    animations = property(lambda self: self._bool("animations"), lambda self, v: self.store.setValue("animations", v))

    @property
    def report_dir(self) -> Path:
        saved = str(self.store.value("report_dir", ""))
        if saved:
            return Path(saved)
        documents = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.DocumentsLocation)
        return Path(documents or Path.home()) / "VeilForge Reports"

    @report_dir.setter
    def report_dir(self, value) -> None:
        self.store.setValue("report_dir", str(value))

    def reset(self) -> None:
        self.store.clear()
