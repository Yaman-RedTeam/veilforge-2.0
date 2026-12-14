from __future__ import annotations

import html

from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import (
    QAbstractItemView, QButtonGroup, QHBoxLayout, QHeaderView, QLineEdit, QTableWidget, QTableWidgetItem,
    QTabWidget,
)

from .. import icons, theme
from ..effects import colour
from ..widgets import Notice, button
from .analysis_base import AnalysisPage

CATEGORIES = ("All", "File", "EXIF", "Camera", "GPS", "XMP")
_GROUP_COLOURS = {
    "File": theme.CYAN, "EXIF": theme.ACCENT, "Camera": theme.PURPLE, "GPS": theme.CRIMSON, "XMP": theme.WARNING,
}


def _table(headers: list[str], stretch: int) -> QTableWidget:
    table = QTableWidget(0, len(headers))
    table.setHorizontalHeaderLabels(headers)
    table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
    table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
    table.verticalHeader().hide()
    table.verticalHeader().setDefaultSectionSize(32)
    table.setShowGrid(False)
    table.setAlternatingRowColors(True)
    header = table.horizontalHeader()
    header.setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
    header.setSectionResizeMode(stretch, QHeaderView.ResizeMode.Stretch)
    return table


def _fill(table: QTableWidget, rows: list[list]) -> None:
    table.setRowCount(len(rows))
    for r, row in enumerate(rows):
        for c, value in enumerate(row):
            item = QTableWidgetItem(str(value))
            item.setToolTip(f"<qt>{html.escape(str(value))}</qt>")  # never interpret metadata as markup
            table.setItem(r, c, item)


class MetadataPage(AnalysisPage):
    def __init__(self, state):
        super().__init__(state, "Metadata", "EXIF, GPS, text fields and the internal layout of the file.")
        self.location = Notice()
        self.body.addWidget(self.location)

        row = QHBoxLayout()
        row.setSpacing(6)
        self.categories = QButtonGroup(self)
        self.chips = {}
        for name in CATEGORIES:
            chip = button(name)
            chip.setObjectName("chip")
            chip.setCheckable(True)
            chip.clicked.connect(lambda _=False: self.apply_filter())
            self.categories.addButton(chip)
            self.chips[name] = chip
            row.addWidget(chip)
        self.chips["All"].setChecked(True)
        row.addStretch()
        self.body.addLayout(row)

        row = QHBoxLayout()
        self.filter = QLineEdit()
        self.filter.setPlaceholderText("Search names and values…")
        search = self.filter.addAction(icons.icon("extract"), QLineEdit.ActionPosition.LeadingPosition)
        search.setData("extract")  # a search glyph here, so it takes this page's colour
        self.filter.textChanged.connect(self.apply_filter)
        self.copy_button = button("Copy rows", self.copy, icon="copy")
        self.copy_button.setEnabled(False)
        self.copy_button.setToolTip("Copy the selected rows, or every visible row")
        row.addWidget(self.filter, 1)
        row.addWidget(self.copy_button)
        self.body.addLayout(row)

        self.tabs = QTabWidget()
        self.tabs.setMinimumHeight(400)
        self.table = _table(["Group", "Name", "Value"], 2)
        self.structure = _table(["Segment", "Offset", "Length (bytes)"], 0)
        self.tabs.addTab(self.table, "Metadata")
        self.tabs.addTab(self.structure, "File structure")
        self.body.addWidget(self.tabs, 1)

    def refresh(self, analysis) -> None:
        result = analysis.result
        _fill(self.table, [[e.group, e.name, e.value] for e in result.metadata])
        for row, entry in enumerate(result.metadata):
            self.table.item(row, 0).setForeground(colour(_GROUP_COLOURS.get(entry.group, theme.MUTED)))
        _fill(self.structure, [[s["name"], s["offset"], s["length"]] for s in result.segments])
        for name, chip in self.chips.items():
            total = sum(1 for e in result.metadata if name == "All" or e.group == name)
            chip.setText(f"{name}  {total}")
            chip.setEnabled(name == "All" or total > 0)
        self.chips["All"].setChecked(True)
        self.tabs.setTabText(0, f"Metadata ({len(result.metadata)})")
        self.copy_button.setEnabled(bool(result.metadata))
        if result.location:
            self.location.show_message(
                f"This image records a GPS position: {result.location[0]}, {result.location[1]}", "warning"
            )
        else:
            self.location.hide()
        self.apply_filter()

    def category(self) -> str:
        checked = self.categories.checkedButton()
        return next(name for name, chip in self.chips.items() if chip is checked)

    def apply_filter(self) -> None:
        needle = self.filter.text().lower()
        category = self.category()
        self.table.clearSelection()
        for row in range(self.table.rowCount()):
            text = " ".join(self.table.item(row, c).text() for c in range(3)).lower()
            wrong_group = category != "All" and self.table.item(row, 0).text() != category
            self.table.setRowHidden(row, needle not in text or wrong_group)

    def copy(self) -> None:
        """Copy the selected rows, or every visible row when nothing is selected."""
        selected = {index.row() for index in self.table.selectionModel().selectedRows()}
        lines = [
            "\t".join(self.table.item(row, c).text() for c in range(3))
            for row in range(self.table.rowCount())
            if not self.table.isRowHidden(row) and (not selected or row in selected)
        ]
        QGuiApplication.clipboard().setText("\n".join(lines))
        self.notice.show_message(f"Copied {len(lines)} rows.", "success")
