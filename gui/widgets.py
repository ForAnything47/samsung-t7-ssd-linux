"""Shared dashboard controls. Device strings are always rendered as plain text."""
from PySide6.QtCore import Qt, QLocale, QSize, QRectF
from PySide6.QtGui import QFont, QColor, QIcon, QPainter, QPixmap, QFontMetrics
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (QLabel, QPushButton, QListView, QStyledItemDelegate,
                                QStyleFactory, QStyle, QStyleOptionComboBox)

from . import theme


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


PATHS = {
    'refresh': 'M20 11a8 8 0 1 0-2.3 6M20 4v7h-7',
    'history': 'M3 5v6h6M3 11a9 9 0 1 1 2 7M12 7v5l3 2',
    'settings': 'M10 2h4l.7 2.2L17 5.5l2.4-.5 2 3.6-1.7 1.9v3l1.7 1.9-2 3.6-2.4-.5-2.3 1.3L14 22h-4l-.7-2.2L7 18.5l-2.4.5-2-3.6 1.7-1.9v-3L2.6 8.6l2-3.6L7 5.5l2.3-1.3Z M15.5 12a3.5 3.5 0 1 1-7 0 3.5 3.5 0 1 1 7 0',
    'heart': 'M20 13a5.5 5.5 0 0 0-8-8 5.5 5.5 0 0 0-8 8l8 8z M2 12h6l2-4 4 8 2-4h6',
    'shield': 'M12 2 3 6v6q1 6 9 10 8-4 9-10V6z M8 12l3 3 5-6',
    'change': 'M4 8a9 9 0 0 1 15-2l2 3m0-6v6h-6M20 16a9 9 0 0 1-15 2l-2-3m0 6v6h6',
    'temp': 'M9 14V5a3 3 0 1 1 6 0v9a5 5 0 1 1-6 0M12 9v9M17 5h3m-3 4h2',
    'read': 'M12 2v14m-6-6 6 6 6-6M3 21h18',
    'write': 'M12 16V2m-6 6 6-6 6 6M3 21h18',
    'clock': 'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0M12 6v6l4 2',
    'power': 'M12 2v10 M6 5a9 9 0 1 0 12 0',
    'right': 'm9 5 7 7-7 7',
    'check': 'm4 13 5 5L20 6',
    'info': 'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0M12 11v6m0-10v.5',
    'lock': 'M5 10h14v11H5z M8 10V7a4 4 0 0 1 8 0v3 M12 14v3',
    'light': 'M17 12a5 5 0 1 1-10 0 5 5 0 1 1 10 0 M12 1v2m0 18v2M1 12h2m18 0h2M4 4l2 2m12 12 2 2M4 20l2-2M18 6l2-2',
    'dark': 'M20.5 14A9 9 0 0 1 10 3.5 9 9 0 1 0 20.5 14Z',
}


def glyph(name, color, size=16):
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24">'
           f'<path d="{PATHS[name]}" fill="none" stroke="{color}" stroke-width="1.7" '
           'stroke-linecap="round" stroke-linejoin="round"/></svg>')
    pixmap = QPixmap(size * 2, size * 2)
    pixmap.setDevicePixelRatio(2)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    QSvgRenderer(svg.encode()).render(painter, QRectF(0, 0, size, size))
    painter.end()
    return pixmap


def set_symbol(widget, name, dark, tone='blue', size=16):
    color = theme.colors(dark)[tone]
    pixmap = glyph(name, color, size)
    if isinstance(widget, QPushButton):
        widget.setIcon(QIcon(pixmap))
    else:
        widget.setPixmap(pixmap)
        widget.setAlignment(Qt.AlignmentFlag.AlignCenter)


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
