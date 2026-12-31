"""Shared controls. Device-supplied strings are always rendered as plain text."""
from PySide6.QtCore import Qt, QLocale
from PySide6.QtWidgets import QLabel, QPushButton

from .icons import set_symbol


def tr(en, ko):
    return ko if QLocale().language() == QLocale.Language.Korean else en


def label(text='', name='', wrap=False):
    widget = QLabel()
    widget.setTextFormat(Qt.TextFormat.PlainText)
    widget.setObjectName(name)
    widget.setWordWrap(wrap)
    widget.setText(text)
    return widget


def button(text, slot, name=''):
    widget = QPushButton(text)
    widget.setObjectName(name)
    widget.setAutoDefault(False)
    widget.clicked.connect(slot)
    return widget
