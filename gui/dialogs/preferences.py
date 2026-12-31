"""Per-user GUI preferences; never store passwords or authorization tokens."""
from PySide6.QtCore import QSettings
from PySide6.QtWidgets import (QButtonGroup, QDialog, QDialogButtonBox, QHBoxLayout,
                               QListView, QStyleFactory, QVBoxLayout)

from PySide6.QtGui import QIcon
from .. import theme as appearance
from ..widgets import tr, label, button, set_symbol

DURATIONS = (0, 60, 300, 900)


def store():
    return QSettings('ForAnything47', 'T7PasswordManager')


def load():
    settings = store()
    theme = settings.value('theme', 'light')
    try:
        seconds = int(settings.value('authorization_seconds', 0))
    except (ValueError, TypeError):
        seconds = 0
    return theme if theme in ('light', 'dark') else 'light', seconds if seconds in DURATIONS else 0


def save(theme, seconds):
    settings = store()
    settings.setValue('theme', theme)
    settings.setValue('authorization_seconds', seconds)
    settings.sync()
    return settings.status() == QSettings.Status.NoError


class SettingsDialog(QDialog):
    def __init__(self, parent, theme, seconds, apply_callback=None):
        super().__init__(parent)
        self.setObjectName('sheet')
        self.setWindowTitle(tr('Settings', '설정'))
        self.preview = getattr(getattr(parent, 'runner', None), 'simulated', False)
        self.apply_callback = apply_callback
        self.applied_dark = theme == 'dark'
        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 18, 22, 18)
        layout.setSpacing(16)
        layout.addWidget(label(self.windowTitle(), 'brand'))
        row = QHBoxLayout()
        row.addWidget(label(tr('Theme', '화면 테마'), 'strong'), 1)
        self.theme = QButtonGroup(self)
        for index, name in enumerate((tr('Light', '라이트'), tr('Dark', '다크'))):
            control = button(name, lambda checked: self.preview_theme())
            control.setCheckable(True)
            self.theme.addButton(control, index)
            control.setChecked(index == int(self.applied_dark))
            row.addWidget(control)
        layout.addLayout(row)
        row = QHBoxLayout()
        row.addWidget(label(tr('Keep administrator authorization', '관리자 인증 유지 시간'), 'strong'), 1)
        self.duration = self.make_combo()
        self.duration.setObjectName('duration')
        self.duration.setAccessibleName(tr('Administrator authorization', '관리자 인증 유지 시간'))
        self.duration.setMinimumWidth(178)
        for name, value in zip((tr('Do not retain', '유지 안 함'), tr('1 minute', '1분'),
                                tr('5 minutes', '5분'), tr('15 minutes', '15분')), DURATIONS):
            self.duration.addItem(name, value)
        self.duration.setCurrentIndex(DURATIONS.index(seconds))
        row.addWidget(self.duration)
        layout.addLayout(row)
        layout.addWidget(label(tr(
            'Applies to this app and SSD from authorization until expiry, device change or exit. '
            'Active operations can finish. SSD passwords are never saved.',
            '인증 시점부터 같은 SSD에만 적용됩니다. 앱을 종료하거나 장치를 바꾸면 인증이 끝납니다. '
            '진행 중인 작업은 완료할 수 있으며 SSD 비밀번호는 저장하지 않습니다.'), 'muted', True))
        self.error = label(tr('Only applies to this preview.', '변경한 설정은 이 미리보기에만 적용됩니다.')
                           if self.preview else '', 'muted', True)
        layout.addWidget(self.error)
        kind = QDialogButtonBox.StandardButton
        self.buttons = QDialogButtonBox(kind.Save | kind.Cancel | (kind.NoButton if self.preview else kind.Apply))
        self.buttons.accepted.connect(lambda: self.apply_selection(close=True))
        if not self.preview:
            self.buttons.button(kind.Apply).clicked.connect(self.apply_selection)
            self.buttons.button(kind.Apply).setText(tr('Apply', '적용'))
        self.buttons.button(kind.Save).setObjectName('primary')
        self.buttons.button(kind.Save).setText(tr('Apply', '적용') if self.preview else tr('Save', '저장'))
        self.buttons.button(kind.Cancel).setText(tr('Cancel', '취소'))
        self.buttons.rejected.connect(self.reject)
        for control in self.buttons.buttons():
            control.setIcon(QIcon())
        layout.addWidget(self.buttons)
        self.update_palette(self.applied_dark)
        # Account for wrapped instructions after the localized font is applied.
        self.ensurePolished()
        width = max(520, layout.minimumSize().width())
        self.setMinimumSize(width, layout.totalHeightForWidth(width))
        self.resize(width, self.minimumHeight())

    def preview_theme(self):
        dark = self.theme.checkedId() == 1
        self.update_palette(dark)
        if self.parent() is not None:
            self.parent().apply_theme(dark)

    def reject(self):
        if self.parent() is not None:
            self.parent().apply_theme(self.applied_dark)
        super().reject()

    def make_combo(self):
        combo = appearance.ScenarioCombo()
        style = appearance.ComboListStyle(QStyleFactory.create('Fusion'))
        style.setParent(combo)
        combo.setStyle(style)
        combo.setView(QListView())
        return combo

    def update_palette(self, dark):
        self.setStyleSheet(appearance.stylesheet(dark) + appearance.dashboard_style(dark))
        self.duration.setProperty('darkMode', dark)
        for index, icon in enumerate(('light', 'dark')):
            set_symbol(self.theme.button(index), icon, dark, 'blue' if index == int(dark) else 'muted')

    def apply_selection(self, checked=False, *, close=False):
        selected = 'dark' if self.theme.checkedId() == 1 else 'light'
        seconds = self.duration.currentData()
        if not self.preview and not save(selected, seconds):
            self.error.setText(tr('Could not save settings. Check your configuration directory.',
                                  '설정을 저장하지 못했습니다. 설정 폴더를 확인하세요.'))
            return
        self.applied_dark = selected == 'dark'
        if self.apply_callback:
            self.apply_callback(selected, seconds)
        self.update_palette(self.applied_dark)
        if not self.preview:
            self.error.setText(tr('Settings applied and saved.', '설정을 적용하고 저장했습니다.'))
        if close:
            self.accept()
