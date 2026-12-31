"""Light/dark palette, toolbar icons and theme-independent popup rendering."""
from PySide6.QtCore import Qt, QRectF, QPointF
from PySide6.QtGui import QFontDatabase, QIcon, QPixmap, QPainter, QPen, QColor, QPolygonF
from PySide6.QtWidgets import QComboBox, QProxyStyle, QStyle, QFrame


def detail_icon(kind, color="#243e58"):
    """Theme-independent dark strokes for the explicitly light detail toolbar."""
    pixmap = QPixmap(48, 48)
    pixmap.setDevicePixelRatio(2)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setPen(QPen(QColor(color), 1.7))
    if kind == "copy":
        painter.drawRoundedRect(QRectF(8, 8, 12, 13), 1.5, 1.5)
        painter.drawLine(5, 16, 4, 16)
        painter.drawLine(4, 16, 4, 3)
        painter.drawLine(4, 3, 16, 3)
        painter.drawLine(16, 3, 16, 5)
    else:
        painter.drawRoundedRect(QRectF(3, 3, 18, 18), 1.5, 1.5)
        painter.drawRect(QRectF(7, 3, 10, 6))
        painter.drawRect(QRectF(7, 14, 10, 7))
    painter.end()
    return QIcon(pixmap)


class ComboListStyle(QProxyStyle):
    """Use a list popup, not a platform menu with top/bottom scrollers."""
    def styleHint(self, hint, option=None, widget=None, returnData=None):
        if hint == QStyle.StyleHint.SH_ComboBox_Popup:
            return 0
        return super().styleHint(hint, option, widget, returnData)


class ScenarioCombo(QComboBox):
    def paintEvent(self, event):
        super().paintEvent(event)
        if self.objectName() in ("detailMode", "logDate", "selector", "duration"):
            # Draw the arrow inside the single rounded border. Native styles
            # otherwise paint a separate rectangular button over its edge.
            painter = QPainter(self)
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor("#b8c9dc" if self.property("darkMode") is True else "#60758b"))
            x, y = self.width() - 16, self.height() / 2
            painter.drawPolygon(QPolygonF((QPointF(x - 4, y - 2),
                                           QPointF(x + 4, y - 2),
                                           QPointF(x, y + 2))))

    def showPopup(self):
        # The popup is a separate window: styling the item view alone leaves
        # the native container/scroller background visible on KDE dark themes.
        popup = self.view().window()
        popup.setObjectName("scenarioPopup")
        popup.setAutoFillBackground(True)
        dark = self.property("darkMode") is True
        background, foreground, border = ("#202c3b", "#e3eaf3", "#46566b") if dark else ("#ffffff", "#182b40", "#ccd5df")
        popup.setStyleSheet(f"QWidget {{ background-color: {background}; color: {foreground}; }} "
                            f"QFrame#scenarioPopup {{ border: 1px solid {border}; padding: 0px; margin: 0px; }}")
        if isinstance(popup, QFrame):
            popup.setFrameShape(QFrame.Shape.NoFrame)
        if popup.layout() is not None:
            popup.layout().setContentsMargins(0, 0, 0, 0)
            popup.layout().setSpacing(0)
        super().showPopup()


LIGHT_STYLESHEET = """
            QWidget { background: #f4f6f9; color: #182b40; font-size: 14px; }
            QLabel#title { font-size: 30px; font-weight: 700; }
            QLabel#heading { font-size: 23px; font-weight: 600; }
            QLabel#banner { background: #e2edf9; color: #23507c; padding: 14px; border-radius: 8px; }
            QListWidget, QLineEdit, QComboBox { background: white; border: 1px solid #ccd5df; border-radius: 6px; padding: 10px; }
            QComboBox#detailMode, QComboBox#logDate { padding: 8px 32px 8px 10px; }
            QComboBox#detailMode { min-width: 100px; }
            QComboBox#detailMode::drop-down, QComboBox#logDate::drop-down {
                subcontrol-origin: padding;
                subcontrol-position: top right;
                width: 24px;
                margin: 2px 2px 2px 0px;
                border: none;
                background: transparent;
            }
            QComboBox QAbstractItemView { background: #ffffff; color: #182b40; selection-background-color: #dceafa; selection-color: #182b40; border: 1px solid #ccd5df; padding: 0px; outline: 0; }
            QComboBox QAbstractItemView::item { padding: 8px; }
            QToolButton { background: #e4e9ef; border: 1px solid #bdc9d6; border-radius: 5px; padding: 6px; }
            QToolButton:hover { background: #d4e3f3; }
            QToolButton:pressed { background: #bed4ec; }
            QPlainTextEdit { background: white; border: 1px solid #ccd5df; padding: 10px; }
            QListWidget::item { padding: 12px 4px; }
            QListWidget::item:selected { background: #dceafa; color: #182b40; }
            QPushButton { background: #e4e9ef; border: none; padding: 12px; border-radius: 6px; }
            QPushButton#primary { background: #245f9e; color: white; }
            QPushButton:disabled, QPushButton#primary:disabled { background: #e0e4e9; color: #7b8795; }
            QProgressBar { border: none; background: #e0e7ef; max-height: 6px; }
            QProgressBar::chunk { background: #245f9e; }
        """


def stylesheet(dark):
    """Return the selected palette without changing widget or operation state."""
    stylesheet = LIGHT_STYLESHEET
    if dark:
        colors = {
            "#f4f6f9": "#151e2a", "#182b40": "#e3eaf3",
            "#e2edf9": "#243c56", "#23507c": "#c2dfff",
            "#ffffff": "#202c3b", "#ccd5df": "#46566b",
            "#dceafa": "#334f70", "#e4e9ef": "#2b3a4d",
            "#bdc9d6": "#52647b", "#d4e3f3": "#3b526e",
            "#bed4ec": "#496584", "#245f9e": "#286bb0",
            "#e0e4e9": "#283344", "#7b8795": "#a3adba",
            "#e0e7ef": "#334155",
        }
        for light, replacement in colors.items():
            stylesheet = stylesheet.replace(light, replacement)
        stylesheet = stylesheet.replace("background: white", "background: #202c3b")
    return stylesheet


def colors(dark):
    if dark:
        return dict(bg='#151b24', fg='#edf1fa', muted='#c3cede', panel='#1e2631', border='#334155',
                    blue='#8abaff', tint='#21395c', danger='#ff9393', green='#5adfb7', mint='#163d37')
    return dict(bg='#ffffff', fg='#252931', muted='#485365', panel='#f7f7f9', border='#dfe3eb',
                blue='#2968dd', tint='#eaf2ff', danger='#ce2b40', green='#007b59', mint='#e1f7ef')


def dashboard_style(dark):
    # Prefer a family with distinct Korean medium and bold faces when installed.
    families = QFontDatabase.families()
    korean = next((name for name in ('Pretendard', 'Noto Sans KR', 'Noto Sans CJK KR')
                   if name in families), None)
    style = """
    #canvas { background:@bg; }
    #dashboard, #dashboard QWidget, QDialog#sheet, #sheet QWidget { background: @bg; color: @fg; @family font-size:15px; font-weight:500; }
    #dashboard QLabel, #sheet QLabel { background: transparent; }
    #dashboard QLabel#brand, #sheet QLabel#brand { font-size:20px; font-weight:700; }
    #dashboard QLabel#strong, #sheet QLabel#strong { font-weight:700; font-size:16px; }
    #dashboard QLabel#badge, #sheet QLabel#badge { color:@blue; background:@tint; padding:4px 9px; border-radius:11px; font-size:13px; font-weight:500; }
    #dashboard QLabel#muted, #sheet QLabel#muted, QLabel#key { color:@muted; font-size:14px; font-weight:500; }
    #dashboard QLabel#storage, #dashboard QLabel#metricTitle { color:@fg; font-weight:600; font-size:15px; }
    #dashboard QLabel#reading { font-weight:700; font-size:22px; }
    #dashboard QLabel#symbol, #sheet QLabel#symbol { background:@tint; border-radius:10px; }
    #dashboard QLabel#thermometer { background:@tint; border-radius:33px; }
    #dashboard QLabel#shield, #dashboard QLabel#on, #sheet QLabel#on { color:@green; background:@mint; border-radius:10px; padding:2px 8px; font-size:13px; font-weight:500; }
    #dashboard QLabel#health { font-size:21px; font-weight:700; color:@green; }
    #dashboard QLabel#alert, #sheet QLabel#alert { color:@danger; font-weight:600; }
    #dashboard QLabel#mounted { color:@green; font-size:14px; font-weight:500; }
    #dashboard QLabel#number { font-weight:700; font-size:29px; }
    #dashboard QLabel#ring { font-weight:700; font-size:18px; }
    #dashboard QPushButton#metric { background:@panel; border:1px solid @border; border-radius:11px; padding:0; }
    #dashboard QPushButton#metric:hover, #dashboard QPushButton#metric:focus { border-color:@blue; }
    #dashboard QFrame#securityRow, #dashboard QFrame#footer { border-top:1px solid @border; }
    #dashboard QFrame#separator { background:@border; }
    #dashboard QFrame#hint, #sheet QFrame#hint { background:@panel; border-radius:8px; }
    #dashboard QPushButton, #sheet QPushButton { background:@panel; border:1px solid @border; padding:8px 12px; border-radius:7px; font-size:15px; font-weight:500; }
    #dashboard QPushButton#tool { background:transparent; border:1px solid transparent; padding:6px 8px; }
    #dashboard QPushButton#primary, #sheet QPushButton#primary { background:#2564c9; color:white; border-color:#2564c9; }
    #dashboard QPushButton#accent, #dashboard QPushButton:checked, #sheet QPushButton:checked { background:@tint; color:@blue; border-color:@blue; font-weight:600; }
    #dashboard QPushButton#danger { background:@bg; color:@danger; border-color:@danger; font-weight:600; }
    #sheet QPushButton#danger { background:#bc2439; color:white; border-color:#bc2439; }
    #dashboard QPushButton:hover, #dashboard QPushButton:focus, #sheet QPushButton:hover, #sheet QPushButton:focus { border-color:@blue; }
    #dashboard QPushButton#tool:hover, #dashboard QPushButton#tool:focus { background:@panel; border-color:@border; }
    #dashboard QPushButton:disabled, #sheet QPushButton:disabled, #dashboard QPushButton#primary:disabled, #sheet QPushButton#primary:disabled, #sheet QPushButton#danger:disabled { color:@muted; background:@panel; border-color:@border; }
    #dashboard QComboBox#selector { background:@panel; border:1px solid @border; padding:6px 30px 6px 10px; font-weight:700; font-size:16px; border-radius:9px; }
    #dashboard QComboBox#selector:hover, #dashboard QComboBox#selector:focus { border-color:@blue; }
    #sheet QComboBox#duration::drop-down { border:none; width:28px; }
    #dashboard QComboBox#selector::drop-down { border:0; width:25px; }
    #dashboard QProgressBar { border:none; background:@border; min-height:8px; max-height:8px; border-radius:4px; }
    #dashboard QProgressBar::chunk { background:#3981ed; border-radius:4px; }
    #dashboard QScrollBar:vertical, #sheet QScrollBar:vertical { width:9px; background:@panel; }
    #dashboard QScrollBar::handle:vertical, #sheet QScrollBar::handle:vertical { background:@border; min-height:24px; border-radius:4px; }
    #dashboard QScrollBar::add-line:vertical, #dashboard QScrollBar::sub-line:vertical { height:0; }
    #dashboard QTabWidget::pane, #sheet QTabWidget::pane { border:none; border-top:1px solid @border; padding-top:5px; }
    #dashboard QTabBar::tab, #sheet QTabBar::tab { padding:10px 10px; margin-right:14px; color:@muted; border-bottom:3px solid transparent; font-weight:600; font-size:15px; }
    #dashboard QTabBar::tab:selected, #sheet QTabBar::tab:selected { color:@blue; border-bottom-color:@blue; font-weight:700; }
    #dashboard QTabBar::tab:hover, #sheet QTabBar::tab:hover { background:@panel; }
    QLabel#key, QLabel#value { border-bottom:1px solid @border; padding:4px 0; }
    #sheet QListWidget { background:@panel; border:1px solid @border; padding:4px; }
    #sheet QListWidget::item { padding:11px; border-radius:7px; }
    #sheet QListWidget::item:selected { color:@blue; background:@tint; }
    #sheet QTextEdit, #sheet QPlainTextEdit { border:1px solid @border; padding:10px; border-radius:7px; }
    #sheet QLineEdit, #sheet QComboBox { background:@panel; border:1px solid @border; padding:9px 14px; border-radius:7px; }
    #sheet QLineEdit:focus, #sheet QComboBox:focus { border-color:@blue; }
    """
    style = style.replace('@family', f'font-family:"{korean}";' if korean else '')
    for name, value in colors(dark).items():
        style = style.replace('@' + name, value)
    return style
