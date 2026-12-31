"""Vector symbols and product illustrations shared by dashboard widgets."""
from importlib.resources import files

from PySide6.QtCore import Qt, QRectF
from PySide6.QtGui import QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QPushButton

from .. import assets, theme


def drive_image(model):
    name = {'PSSD T7 Shield': 'shield', 'PSSD T7 Touch': 'touch'}.get(model, 'classic')
    svg = files(assets).joinpath('drives.svg').read_bytes()
    renderer = QSvgRenderer(svg.replace(b'href="#shield"', f'href="#{name}"'.encode()))
    pixmap = QPixmap(420, 360)
    pixmap.setDevicePixelRatio(2)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    renderer.render(painter, QRectF(0, 0, 210, 180))
    painter.end()
    return pixmap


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
