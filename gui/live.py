"""Live dashboard. Only user actions dispatch device operations."""
from copy import deepcopy
from datetime import datetime

from PySide6.QtCore import QTimer, Qt
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QMessageBox

from .backend import CliRunner
from .dashboard import Dashboard, amount, drive_image, tr
from .explanations import failure_explanation
from .dialogs.log_viewer import LogViewer
from .dialogs.password_dialog import PasswordDialog


class LiveWindow(Dashboard):
    def __init__(self, runner=None, auto_refresh=True):
        self.live_busy = False
        self.log_request_view = None
        self.selected = self.log_viewer = self.prompt_dialog = None
        self.mode = self.locked = None
        self.candidates = []
        self.session = []
        self.action = None
        super().__init__()
        self.setWindowTitle('Samsung T7')
        self.runner = runner or CliRunner(self)
        self.runner.completed.connect(self.received)
        self.runner.password_required.connect(self.ask_password)
        self.preview_badge.setVisible(getattr(self.runner, 'simulated', False))
        self.select_device()
        if auto_refresh:
            QTimer.singleShot(0, self.refresh_devices)

    def unlock_row(self):
        return self.action_row

    def start(self):
        self.dispatch('status', self.unlock)

    def unlock_device(self):
        self.dispatch('unlock', self.real_unlock)

    def check_protection(self):
        self.dispatch('protection', self.protection)

    def read_smart(self):
        self.dispatch('smart', self.smart_button)

    def dispatch(self, action, control):
        if self.live_busy or not self.selected or not control.isEnabled():
            return
        self.run(action, self.selected['serials'][0], self.unverified.isChecked())

    def password_operation(self, action):
        control = self.password_buttons[action]
        if self.live_busy or not self.selected or not control.isEnabled():
            return
        if action == 'remove-password':
            answer = QMessageBox.question(
                self, tr('Turn off protection', '보호 끄기'),
                tr('Remove password protection? Anyone with this SSD will be able to access its files.',
                   '비밀번호 보호를 끌까요? 이 SSD를 연결한 사람은 비밀번호 없이 파일을 열 수 있습니다.')
                + '\n\n' + self.devices.currentText(),
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No)
            if answer != QMessageBox.StandardButton.Yes:
                return
        self.dispatch(action, control)

    def clear_prompt(self):
        if self.prompt_dialog:
            self.prompt_dialog.dispose()
            self.prompt_dialog = None

    def ask_password(self):
        if not self.live_busy or self.action not in ('unlock', *self.password_buttons):
            self.runner.provide_password(None)
            return
        if self.prompt_dialog is None:
            dialog = self.prompt_dialog = PasswordDialog(self, self.action, self.devices.currentText())
            accepted = dialog.exec()
            if dialog is not self.prompt_dialog:  # worker exited while the dialog was open
                return
            if not accepted:
                self.clear_prompt()
                self.runner.provide_password(None)
                return
        value = self.prompt_dialog.take(self.runner.prompt)
        if value is None or not self.prompt_dialog.inputs:
            self.clear_prompt()
        self.runner.provide_password(value)
        self.message.setText(tr('Waiting for the SSD. Do not disconnect it.',
                                'SSD 응답을 기다리고 있습니다. 연결을 유지하세요.'))

    def refresh_devices(self):
        if self.live_busy:
            return
        self.devices.blockSignals(True)
        self.devices.clear()
        self.devices.blockSignals(False)
        self.candidates = []
        self.select_device()
        self.run('list')

    def select_device(self, *_):
        self.runner.end_session()
        if self.log_viewer is not None:
            self.log_viewer.close()
        row = self.devices.currentIndex()
        self.selected = self.candidates[row] if 0 <= row < len(self.candidates) else None
        self.devices.setToolTip(self.devices.currentText())
        self.mode = self.locked = None
        self.unverified.setChecked(False)
        self.update_summary()
        if self.selected:
            message = ''
        elif self.candidates:
            message = tr('Select a device by serial number.', '시리얼 번호를 확인하고 장치를 선택하세요.')
        else:
            message = tr('Connect a T7 and refresh devices.', 'T7을 연결한 후 장치를 새로고침하세요.')
        self.message.setText(message)
        self.render()

    def run(self, action, serial=None, allow=False):
        self.live_busy = True
        self.action = action
        self.message.setText(tr('Reading device list…', '장치 목록 조회 중…') if action == 'list' else
                             tr('Waiting for authorization and device response…', '관리자 인증과 장치 응답을 기다리는 중…'))
        self.record(action, None)
        self.render()
        self.runner.authorization_seconds = self.authorization_seconds
        self.runner.start(action, serial, allow)

    def record(self, action, report):
        # Keep a snapshot. Unlock and refresh can change the selected inventory later.
        pending = self.session and self.session[0]['report'] is None and self.session[0]['action'] == action
        if not pending:
            self.session.insert(0, dict(action=action, time=datetime.now().strftime('%H:%M:%S'),
                                        device=self.devices.currentText(), report=None))
            del self.session[100:]
        self.session[0]['report'] = deepcopy(report)
        if self.log_viewer is not None:
            self.log_viewer.refresh_session()

    def open_details_window(self):
        self.open_logs()
        self.log_viewer.sources.setCurrentIndex(0)

    def open_logs(self):
        if self.log_viewer is None:
            self.log_viewer = LogViewer(self.request_logs, self)
            self.log_viewer.finished.connect(lambda _: setattr(self, 'log_viewer', None))
            self.log_viewer.apply_theme(self.is_dark)
            self.log_viewer.set_busy(self.live_busy)
            self.log_viewer.show()
        else:
            self.log_viewer.raise_()
            self.log_viewer.activateWindow()

    def request_logs(self, day):
        if self.live_busy or not self.selected:
            return
        self.live_busy = True
        self.log_request_view = self.log_viewer
        if self.log_viewer is not None:
            self.log_viewer.loading()
        self.render()
        self.runner.authorization_seconds = self.authorization_seconds
        self.runner.start('logs', self.selected['serials'][0], False, day)

    def describe_device(self, row, device):
        model = device['model'].removeprefix('PSSD ')
        size = amount(device.get('storage', {}).get('size'))
        path, serial = device['device'], device['serials'][0]
        title = f'{model}  ·  {path}  ·  {serial}'
        self.devices.setItemText(row, title)
        self.devices.setItemData(row, (model, size if size != '—' else '', path, serial))
        self.devices.setItemData(row, title, Qt.ItemDataRole.ToolTipRole)

    def show_list(self, values):
        self.candidates = [v for v in values if isinstance(v, dict)
            and isinstance(v.get('model'), str) and isinstance(v.get('device'), str)
            and isinstance(v.get('serials'), list) and v['serials']
            and all(isinstance(s, str) and s for s in v['serials'])] if isinstance(values, list) else []
        self.devices.blockSignals(True)
        self.devices.clear()
        for row, v in enumerate(self.candidates):
            self.devices.addItem(QIcon(drive_image(v['model'])), '')
            self.describe_device(row, v)
        self.devices.setCurrentIndex(0 if len(self.candidates) == 1 else -1)
        self.devices.blockSignals(False)
        self.select_device()

    def received(self, action, report):
        self.live_busy = False
        self.action = None
        self.clear_prompt()
        if action == 'logs':
            viewer = self.log_request_view
            self.log_request_view = None
            if viewer is not None and viewer is self.log_viewer:
                viewer.show_report(report)
            self.render()
            return
        self.record(action, report)
        success = report.get('complete') is True
        if action == 'list':
            self.show_list(report.get('candidates', []) if success else [])
            if len(self.candidates) > 1 and self.isVisible():
                self.devices.showPopup()
        elif action == 'smart':
            self.update_health(report.get('health', {}) if success else {})
            self.message.clear()
        else:
            self.mode = self.locked = None
            if success:
                state = report.get('after') or report.get('before') or {}
                if isinstance(state, dict) and type(state.get('locked')) is bool:
                    self.locked = state['locked']
                if self.locked is False:
                    if action == 'change-password' and report.get('new_password_verified') is True:
                        self.mode = 'enabled'
                    elif action in ('protection', 'set-password', 'remove-password'):
                        self.mode = report.get('password_security')
                if action == 'unlock' and report.get('outcome') == 'unlocked':
                    identity = report.get('identity_after')
                    if identity and self.selected and self.selected['serials'][0] in identity['serials']:
                        self.selected.update(identity)
                    self.selected.pop('storage', None)
                    self.describe_device(self.devices.currentIndex(), self.selected)
                    self.devices.setToolTip(self.devices.currentText())
                    self.update_summary()
                    self.message.setText(tr('Unlocked. Refresh the list after mounting your data volume.',
                                            '잠금 해제 완료. 데이터 볼륨을 마운트한 뒤 목록을 새로고침하세요.'))
                else:
                    self.message.setText(tr('Operation complete. States are last observations.',
                                            '작업 완료 · 마지막으로 확인한 상태를 표시합니다.'))
        if not success:
            if report.get('error') in ('matching_T7_not_found', 'device_identity_or_generation_changed',
                                       'ambiguous_serial_multiple_devices'):
                self.mode = self.locked = None
                self.update_health({})
            if report.get('error') == 'smartctl_required':
                message = tr('Install smartmontools to read SMART.', 'SMART 조회에는 smartmontools가 필요합니다.')
            elif report.get('error') == 'smart_unavailable':
                message = tr('SMART data unavailable over this connection.',
                             '현재 연결에서 SMART 정보를 읽을 수 없습니다.')
            else:
                cause, guidance, _ = failure_explanation(action, report)
                message = cause + '\n' + guidance
            self.message.setText(message)
        if report.get('result_save_error'):
            self.message.setText(self.message.text() + '\n' +
                tr('Log/result saving failed. Preserve details. Do not repeat a change just to save its result.',
                   '기록 저장 실패. 작업 기록의 현재 세션에서 결과를 저장하세요. 저장을 위해 같은 변경을 반복하지 마세요.'))
        self.render()

    def render(self, *_):
        unknown = bool(self.selected and self.selected['model'] != 'PSSD T7 Shield')
        self.unverified.setVisible(unknown)
        ready = bool(self.selected) and not self.live_busy and (not unknown or self.unverified.isChecked())
        for control in (self.devices, self.reset_button, self.settings_button, self.unverified):
            control.setEnabled(not self.live_busy)
        if self.log_viewer is not None:
            self.log_viewer.set_busy(self.live_busy)
        self.smart_button.setEnabled(ready)
        self.smart_details.setEnabled(bool(self.health) and not self.live_busy)
        self.unlock.setEnabled(ready)
        self.real_unlock.setEnabled(ready and self.locked is not False)
        self.real_unlock.setVisible(self.locked is not False)
        self.progress.setVisible(self.live_busy)
        self.lock_hint.setVisible(self.locked is True)
        self.mount_state.setVisible(self.locked is not True)
        for control in (self.capacity, self.space, self.free):
            control.setVisible(self.locked is not True)
        self.heading.setText({True: tr('Locked · last observed', '잠김 · 마지막 확인'),
                              False: tr('Unlocked · last observed', '잠금 해제됨 · 마지막 확인'),
                              None: tr('Lock status unknown', '잠금 상태 미확인')}[self.locked])
        on = self.mode == 'enabled'
        off = self.mode == 'disabled'
        check = not (on or off) and self.locked is not True
        self.protection.setVisible(check)
        self.protection.setEnabled(ready and check)
        self.change_row.setVisible(on)
        for key, control in self.password_buttons.items():
            applicable = off if key == 'set-password' else on
            control.setVisible(applicable)
            control.setEnabled(ready and applicable)
        self.protection_title.setText(tr('Password protection', '비밀번호 보호'))
        self.protection_tag.setText(tr('On', '켜짐') if on else tr('Off', '꺼짐') if off else tr('Unconfirmed', '미확인'))
        self.protection_tag.setObjectName('on' if on else 'badge')
        self.protection_tag.style().polish(self.protection_tag)
        if self.locked is True:
            note = tr('Unlock this SSD to manage protection.', '비밀번호를 관리하려면 잠금을 해제하세요.')
        elif on:
            note = tr('Reconnecting requires your password.', '다시 연결할 때 비밀번호가 필요합니다.')
        elif off:
            note = tr('Files are accessible without a password.', '비밀번호 없이 파일을 열 수 있습니다.')
        else:
            note = tr('Check protection before changing it.', '비밀번호 보호가 설정되어 있는지 먼저 확인하세요.')
        self.protection_note.setText(note)

    def closeEvent(self, event):
        if self.live_busy:
            self.statusBar().showMessage('Wait for the active operation or cancel the authorization prompt.', 6000)
            event.ignore()
            return
        if self.log_viewer is not None:
            self.log_viewer.close()
        self.runner.end_session()
        event.accept()
