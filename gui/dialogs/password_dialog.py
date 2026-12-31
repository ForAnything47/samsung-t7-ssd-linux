"""Prompt once per operation, then answer the worker's ordered input requests."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QDialog, QDialogButtonBox, QLineEdit, QVBoxLayout)

from ..widgets import label, tr


class PasswordDialog(QDialog):
    def __init__(self, parent, action, target):
        super().__init__(parent)
        self.setWindowTitle({
            'unlock': tr('Unlock SSD', '잠금 해제'),
            'set-password': tr('Turn on protection', '보호 켜기'),
            'remove-password': tr('Turn off protection', '보호 끄기'),
            'change-password': tr('Change password', '비밀번호 변경'),
        }[action])
        self.setObjectName('sheet')
        self.simulated = getattr(parent.runner, 'simulated', False)
        self.resize(440, 240)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(10)
        layout.addWidget(label(self.windowTitle(), 'brand'))
        layout.addWidget(label(target, 'muted', True))
        layout.addWidget(label(tr('Sample values only. Real input is disabled.', '실제 비밀번호 입력은 받지 않습니다. 예시 값만 사용합니다.')
                               if self.simulated else tr(
                                   'Use the SSD password here. Administrator authentication is separate.',
                                   'SSD 비밀번호를 입력하세요. 관리자 인증은 별도로 진행됩니다.'), '', True))
        fields = {'current': tr('Current SSD password', '현재 SSD 비밀번호'),
                  'new': tr('New password', '새 비밀번호'),
                  'confirm': tr('Confirm new password', '새 비밀번호 확인')}
        self.inputs = {}
        for key, title in fields.items():
            if key == 'current' and action == 'set-password':
                continue
            if key != 'current' and action in ('unlock', 'remove-password'):
                continue
            field = QLineEdit()
            field.setEchoMode(QLineEdit.EchoMode.Password)
            field.setAccessibleName(title)
            field.setContextMenuPolicy(Qt.ContextMenuPolicy.NoContextMenu)
            if self.simulated:
                field.setReadOnly(True)
                field.setText('DemoOnly' if key != 'current' else 'Example')
            field.textChanged.connect(self.validate)
            self.inputs[key] = field
            layout.addWidget(label(title))
            layout.addWidget(field)
        self.note = label('', 'muted', True)
        layout.addWidget(self.note)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        self.submit = buttons.button(QDialogButtonBox.StandardButton.Ok)
        self.submit.setText(self.windowTitle())
        self.submit.setObjectName('danger' if action == 'remove-password' else 'primary')
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText(tr('Cancel', '취소'))
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        self.validate()

    def validate(self):
        valid = all(4 <= len(w.text()) <= 16 and all(33 <= ord(c) <= 126 for c in w.text())
                    for w in self.inputs.values())
        message = tr('4–16 printable ASCII characters, no spaces.', '공백 없는 영문·숫자·기호 4~16자')
        if valid and 'new' in self.inputs:
            if self.inputs['new'].text() != self.inputs['confirm'].text():
                message = tr('Passwords do not match.', '새 비밀번호가 일치하지 않습니다.')
                valid = False
            elif 'current' in self.inputs and self.inputs['new'].text() == self.inputs['current'].text():
                message = tr('Choose a different password.', '현재와 다른 비밀번호를 지정하세요.')
                valid = False
        if self.simulated:
            message = tr('Simulation · sample values only', '시뮬레이션 · 예시 값만 사용합니다.')
        self.note.setText(message)
        self.submit.setEnabled(valid)

    def take(self, prompt):
        if next(iter(self.inputs), None) != prompt:
            return None
        field = self.inputs.pop(prompt)
        value = field.text()
        field.blockSignals(True)
        field.clear()
        return value

    def dispose(self):
        for field in self.inputs.values():
            field.blockSignals(True)
            field.clear()
        self.reject()
        self.deleteLater()
