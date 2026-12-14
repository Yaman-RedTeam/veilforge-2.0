"""State shared between pages. Nothing here is written to disk."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from PySide6.QtCore import QObject, Signal

from ..core.forensics import AnalysisResult, analyze
from ..core.forensics.planes import channel_arrays
from ..core.images import open_image
from . import workers
from .settings import Settings


@dataclass
class Analysis:
    result: AnalysisResult
    channels: dict


def load_analysis(path) -> Analysis:
    return Analysis(analyze(path), channel_arrays(open_image(path)))


class AppState(QObject):
    analysis_changed = Signal()
    analysis_started = Signal()
    analysis_failed = Signal(str)
    activity_changed = Signal()
    reports_changed = Signal()

    def __init__(self, settings: Settings):
        super().__init__()
        self.settings = settings
        self.analysis: Analysis | None = None
        self.activity: list[tuple[str, str]] = []
        self.counts = {"hidden": 0, "extracted": 0, "analysed": 0, "reports": 0}
        self.analysing = False

    def log(self, text: str, counter: str | None = None) -> None:
        """Record a session event. ``text`` must never contain secrets."""
        if counter:
            self.counts[counter] += 1
        self.activity.insert(0, (datetime.now().strftime("%H:%M:%S"), text))
        del self.activity[50:]
        self.activity_changed.emit()

    def confirm_payload(self, finding) -> None:
        """Add a password-verified finding to the current analysis and refresh every page."""
        result = self.analysis.result
        if all(f.title != finding.title for f in result.findings):
            result.findings.insert(0, finding)
            result.findings.sort(key=lambda f: -f.severity)
            self.log(f"Verified a VEILFORGE message in {result.path.name}")
        self.analysis_changed.emit()

    def analyse(self, path) -> None:
        if self.analysing:
            return
        self.analysing = True
        self.analysis_started.emit()

        def done(analysis: Analysis):
            self.analysing = False
            self.analysis = analysis
            self.log(f"Analysed {analysis.result.path.name}: {analysis.result.verdict}", "analysed")
            self.analysis_changed.emit()

        def failed(message: str):
            self.analysing = False
            self.analysis_failed.emit(message)

        workers.run(lambda: load_analysis(path), done, failed)
