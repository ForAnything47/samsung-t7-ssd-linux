"""Dashboard measurement displays."""
from PySide6.QtCore import Qt
from PySide6.QtGui import QFont, QColor, QPainter, QPen
from PySide6.QtWidgets import QLabel


class Measurement(QLabel):
    """Keep the full plain-text value accessible and draw its unit at body size."""
    def __init__(self, style):
        super().__init__()
        self.setObjectName(style)
        self.setTextFormat(Qt.TextFormat.PlainText)

    def paintEvent(self, event):
        number, _, unit = self.text().partition(' ')
        painter = QPainter(self)
        painter.setPen(self.palette().windowText().color())
        font = self.font()
        font.setBold(True)
        painter.setFont(font)
        metrics = painter.fontMetrics()
        y = (self.height() - metrics.height()) // 2 + metrics.ascent()
        painter.drawText(0, y, number)
        font.setPixelSize(18 if self.objectName() == 'number' else 15)
        font.setWeight(QFont.Weight.Medium)
        painter.setFont(font)
        painter.drawText(metrics.horizontalAdvance(number) + 5, y, unit)
        painter.end()


class LifeRing(QLabel):
    def __init__(self):
        super().__init__('—')
        self.setFixedSize(74, 74)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setObjectName('ring')
        self.remaining = None

    def paintEvent(self, event):
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = self.rect().adjusted(5, 5, -5, -5)
        painter.setPen(QPen(QColor('#8498ad55'), 5))
        painter.drawEllipse(rect)
        if self.remaining is not None:
            painter.setPen(QPen(QColor('#0bb489' if self.remaining > 10 else '#df8721'), 5))
            painter.drawArc(rect, 90 * 16, round(-57.6 * self.remaining))
        painter.end()
