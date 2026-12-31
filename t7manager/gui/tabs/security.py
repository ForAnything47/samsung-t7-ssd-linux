"""Security controls. The live window gates actions on the last verified state."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFrame, QHBoxLayout, QVBoxLayout, QWidget

from ..widgets import button, label, tr


def build(window):
    pane = QWidget()
    layout = QVBoxLayout(pane)
    layout.setContentsMargins(6, 0, 6, 5)
    layout.setSpacing(0)
    window.action_row = QHBoxLayout()
    window.action_row.setContentsMargins(10, 12, 10, 12)
    window.action_row.setSpacing(10)
    window.heading = label('', 'muted', True)
    window.action_row.addWidget(label(tr('Password management', '비밀번호 관리'), 'strong'))
    window.action_row.addSpacing(10)
    window.action_row.addWidget(window.heading, 1)
    window.unlock = button(tr('Refresh status', '잠금 상태 조회'), window.start)
    window.real_unlock = button(tr('Unlock device', '잠금 해제'), window.unlock_device, 'primary')
    window.action_row.addWidget(window.unlock)
    window.action_row.addWidget(window.real_unlock)
    layout.addLayout(window.action_row)
    window.protection = button(tr('Check protection', '보호 상태 확인'),
                             window.check_protection, 'accent')
    window.password_buttons = {}
    for action, title in (('set-password', tr('Turn on protection', '보호 켜기')),
                          ('remove-password', tr('Turn off protection', '보호 끄기')),
                          ('change-password', tr('Change password', '비밀번호 변경'))):
        window.password_buttons[action] = button(
            title, lambda checked=False, op=action: window.password_operation(op),
            'danger' if action == 'remove-password' else 'accent')
    for control in (*window.password_buttons.values(), window.protection):
        control.setMinimumWidth(140)
    for index in range(2):
        row = QFrame()
        row.setObjectName('securityRow')
        line = QHBoxLayout(row)
        line.setContentsMargins(10, 12, 10, 12)
        line.setSpacing(14)
        symbol = (window.symbol('change', size=21, style='symbol') if index else
                  window.symbol('shield', 'green', 21, 'shield'))
        symbol.setFixedSize(39, 39)
        line.addWidget(symbol)
        column = QVBoxLayout()
        column.setSpacing(4)
        line.addLayout(column, 1)
        if index == 0:
            window.protection_title = label('', 'strong', True)
            window.protection_note = label('', 'muted', True)
            titles = QHBoxLayout()
            titles.setSpacing(10)
            titles.addWidget(window.protection_title)
            window.protection_tag = label('', 'badge')
            titles.addWidget(window.protection_tag, 0, Qt.AlignmentFlag.AlignVCenter)
            titles.addStretch()
            column.addLayout(titles)
            column.addWidget(window.protection_note)
            for control in (window.protection, window.password_buttons['set-password'],
                            window.password_buttons['remove-password']):
                line.addWidget(control)
        else:
            window.change_row = row
            column.addWidget(label(tr('Change password', '비밀번호 변경'), 'strong'))
            column.addWidget(label(tr('Requires the current SSD password.',
                                      '현재 비밀번호를 확인한 뒤 새 비밀번호를 지정합니다.'), 'muted', True))
            line.addWidget(window.password_buttons['change-password'])
        layout.addWidget(row)
    layout.addSpacing(6)
    hint = QFrame()
    hint.setObjectName('hint')
    note = QHBoxLayout(hint)
    note.setContentsMargins(14, 10, 14, 10)
    note.setSpacing(10)
    note.addWidget(window.symbol('info'))
    note.addWidget(label(tr('Unmount data volumes before checking or changing protection.',
                            '보호 상태를 확인하거나 변경하기 전에 데이터 파티션을 마운트 해제하세요.'), 'muted', True), 1)
    layout.addWidget(hint)
    layout.addStretch()
    window.tabs.addTab(pane, tr('Security', '보안'))
