"""Scrollable key/value display for device and SMART data."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFrame, QGridLayout, QScrollArea, QWidget

from . import label


class Readings(QScrollArea):
    """Selectable plain text, including for device-supplied strings."""
    def __init__(self):
        super().__init__()
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setWidgetResizable(True)

    def populate(self, rows):
        body = QWidget()
        grid = QGridLayout(body)
        grid.setContentsMargins(3, 4, 10, 4)
        grid.setHorizontalSpacing(24)
        grid.setVerticalSpacing(0)
        for index, (key, value) in enumerate(rows):
            for col, text in enumerate((key, value)):
                cell = label(str(text), 'key' if not col else 'value', True)
                cell.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
                cell.setAlignment(Qt.AlignmentFlag.AlignVCenter |
                                  (Qt.AlignmentFlag.AlignRight if col else Qt.AlignmentFlag.AlignLeft))
                cell.setMinimumHeight(36)
                grid.addWidget(cell, index, col)
        grid.setRowStretch(len(rows), 1)
        self.setWidget(body)
