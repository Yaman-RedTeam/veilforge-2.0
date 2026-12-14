"""Base for pages that display the shared forensic analysis."""

from __future__ import annotations

from ..widgets import DropZone, Notice, Page, ScanBar


class AnalysisPage(Page):
    def __init__(self, state, title: str, subtitle: str):
        super().__init__(title, subtitle)
        self.state = state
        self.drop = DropZone("Drop an image to analyse")
        self.drop.selected.connect(state.analyse)
        self.body.addWidget(self.drop)
        self.progress = ScanBar()
        self.progress.hide()
        self.body.addWidget(self.progress)
        self.notice = Notice()
        self.body.addWidget(self.notice)
        state.analysis_started.connect(self._started)
        state.analysis_failed.connect(self._failed)
        state.analysis_changed.connect(self._changed)

    def _started(self) -> None:
        self.progress.show()
        self.drop.setEnabled(False)
        self.notice.show_message("Analysing…")

    def _failed(self, message: str) -> None:
        self.progress.hide()
        self.drop.setEnabled(True)
        self.notice.show_message(message, "error")

    def _changed(self) -> None:
        self.progress.hide()
        self.drop.setEnabled(True)
        self.notice.hide()
        result = self.state.analysis.result
        self.drop.show_file(str(result.path), f"{result.format} · {result.width}×{result.height} · {result.path}")
        self.refresh(self.state.analysis)

    def refresh(self, analysis) -> None:
        raise NotImplementedError
