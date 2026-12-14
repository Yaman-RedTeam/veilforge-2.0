"""Run slow functions off the UI thread and deliver the outcome back to it."""

from __future__ import annotations

import logging

from PySide6.QtCore import QObject, QRunnable, QThreadPool, Signal

from ..core.errors import VeilForgeError


class _Signals(QObject):
    done = Signal(object)
    failed = Signal(str)


_alive: set[_Signals] = set()


def friendly_message(error: BaseException) -> str:
    if isinstance(error, (VeilForgeError, ValueError)):
        return str(error)
    if isinstance(error, PermissionError):
        return "Windows denied access to that file or folder."
    if isinstance(error, MemoryError):
        return "Not enough memory for this image."
    if isinstance(error, OSError):
        return f"The file operation failed: {error.strerror or type(error).__name__}."
    return f"Unexpected error ({type(error).__name__}). Details were written to the log."


class _Task(QRunnable):
    def __init__(self, function, signals: _Signals):
        super().__init__()
        self.function, self.signals = function, signals

    def run(self):
        try:
            result = self.function()
        except BaseException as error:  # report everything to the user
            if not isinstance(error, (VeilForgeError, ValueError, OSError)):
                logging.getLogger("veilforge").exception("Background task failed")
            self.signals.failed.emit(friendly_message(error))
        else:
            self.signals.done.emit(result)


def run(function, on_done, on_failed) -> None:
    """Execute ``function()`` in the pool; callbacks run on the calling thread."""
    signals = _Signals()
    _alive.add(signals)

    def finish(callback, value):
        _alive.discard(signals)
        callback(value)

    signals.done.connect(lambda value: finish(on_done, value))
    signals.failed.connect(lambda message: finish(on_failed, message))
    QThreadPool.globalInstance().start(_Task(function, signals))


def busy() -> bool:
    return bool(_alive)
