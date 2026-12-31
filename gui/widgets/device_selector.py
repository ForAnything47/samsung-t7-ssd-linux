"""Device selection with a two-line label and a visible serial suffix."""
from PySide6.QtCore import Qt, QSize
from PySide6.QtGui import QFont, QColor, QPainter, QFontMetrics
from PySide6.QtWidgets import (QListView, QStyledItemDelegate, QStyleFactory,
                               QStyle, QStyleOptionComboBox)

from .. import theme
from . import tr
from .icons import glyph


class DeviceDelegate(QStyledItemDelegate):
    """Use the same two-line layout for the combo and its list, keeping the serial suffix."""
    def sizeHint(self, option, index):
        return QSize(300, 68)

    def paint(self, painter, option, index):
        colors = theme.colors(self.parent().property('darkMode'))
        selected = index.row() == self.parent().currentIndex()
        rect = option.rect.adjusted(4, 2, -4, -2)
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        hover = option.state & (QStyle.StateFlag.State_Selected | QStyle.StateFlag.State_MouseOver)
        painter.setBrush(QColor(colors['tint' if selected else 'panel' if hover else 'bg']))
        painter.drawRoundedRect(rect, 8, 8)
        index.data(Qt.ItemDataRole.DecorationRole).paint(painter, rect.x()+6, rect.y()+6, 60, 52)
        mark = glyph('check' if selected else 'right', colors['blue'])
        painter.drawPixmap(rect.right()-27, rect.center().y()-8, mark)
        self.draw_device(painter, rect.adjusted(71, 0, -32, 0), index)
        painter.restore()

    def draw_device(self, painter, rect, index):
        colors = theme.colors(self.parent().property('darkMode'))
        data = index.data(Qt.ItemDataRole.UserRole)
        if not data:
            return
        model, size, path, serial = data
        font = self.parent().font()
        font.setBold(True)
        font.setPixelSize(17)
        painter.setFont(font)
        painter.setPen(QColor(colors['fg']))
        x, y = rect.left(), rect.center().y()
        painter.drawText(x, y-3, model)
        width = painter.fontMetrics().horizontalAdvance(model)
        font.setWeight(QFont.Weight.Medium)
        font.setPixelSize(15)
        painter.setFont(font)
        painter.setPen(QColor(colors['muted']))
        painter.drawText(x+width+9, y-3, size)
        font.setPixelSize(14)
        font.setBold(True)
        suffix = serial[-4:]
        space = rect.width() - QFontMetrics(font).horizontalAdvance(suffix)
        font.setWeight(QFont.Weight.Medium)
        painter.setFont(font)
        prefix = painter.fontMetrics().elidedText(
            f'{path} · SN {serial[:-4]}', Qt.TextElideMode.ElideMiddle, max(0, space))
        painter.drawText(x, y+20, prefix)
        width = painter.fontMetrics().horizontalAdvance(prefix)
        font.setBold(True)
        painter.setFont(font)
        painter.setPen(QColor(colors['fg']))
        painter.drawText(x+width, y+20, suffix)


class DeviceSelector(theme.ScenarioCombo):
    def __init__(self):
        super().__init__()
        self.setObjectName('selector')
        self.setAccessibleName(tr('Select SSD', 'SSD 선택'))
        self.setPlaceholderText(tr('Select a device', '장치를 선택하세요'))
        self.setSizeAdjustPolicy(self.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.setMinimumWidth(310)
        self.setFixedHeight(66)
        style = theme.ComboListStyle(QStyleFactory.create('Fusion'))
        style.setParent(self)
        self.setStyle(style)
        self.setView(QListView())
        self.setItemDelegate(DeviceDelegate(self))

    def paintEvent(self, event):
        if self.currentIndex() < 0:
            return super().paintEvent(event)
        painter = QPainter(self)
        option = QStyleOptionComboBox()
        self.initStyleOption(option)
        self.style().drawComplexControl(QStyle.ComplexControl.CC_ComboBox, option, painter, self)
        self.itemDelegate().draw_device(painter, self.rect().adjusted(14, 0, -36, 0),
                                        self.model().index(self.currentIndex(), 0))
        painter.translate(self.width()-20, self.height()/2)
        painter.rotate(90)
        painter.drawPixmap(-8, -8, glyph('right', theme.colors(self.property('darkMode'))['blue']))
        painter.end()
