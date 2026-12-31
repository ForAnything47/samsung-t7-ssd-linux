"""In-memory dashboard simulator. No CLI, worker, settings writes or hardware."""
from PySide6.QtCore import QObject, QTimer, Signal
from PySide6.QtWidgets import QButtonGroup, QHBoxLayout, QWidget

from ..live import LiveWindow
from ..widgets import button, label, tr


class PreviewRunner(QObject):
    completed = Signal(str, dict)
    password_required = Signal()
    simulated = True

    def __init__(self):
        super().__init__()
        self.devices = [
            dict(model='PSSD T7 Shield', device='/dev/demo1', serials=['DEMO-3456'],
                 storage=dict(size=2_000_000_000_000, usb_mbps=10000, volumes=[
                     dict(device='/dev/demo1p1', fs='exFAT', total=2_000_000_000_000,
                          used=1_240_000_000_000, free=760_000_000_000)])),
            dict(model='PSSD T7 Shield', device='/dev/demo2', serials=['DEMO-9012'],
                 storage=dict(size=10**12, usb_mbps=10000, volumes=[
                     dict(device='/dev/demo2p1', fs='ext4', total=10**12, used=375*10**9, free=625*10**9)])),
            dict(model='PSSD T7 Touch', device='/dev/demo3', serials=['DEMO-5678'], storage=dict(size=10**12)),
        ]
        self.modes = {'DEMO-3456': 'enabled', 'DEMO-9012': 'disabled', 'DEMO-5678': 'enabled'}
        self.locked = {'DEMO-5678'}

    def end_session(self):
        pass

    def start(self, action, serial, allow, day=None):
        report = dict(action=action, complete=True, simulated=True)
        if action == 'list':
            report['candidates'] = self.devices
        elif action == 'logs':
            dates = ['2026-12-31', '2026-12-29']
            day = day or dates[0]
            identity = next(d for d in self.devices if d['serials'][0] == serial)
            entries = []
            for i, name in enumerate(['status', 'protection'] if day == dates[0] else ['status']):
                stamp = f'{day}T10:0{i}:00+00:00'
                entries.append(dict(action=name, complete=True, before=dict(locked=False),
                                    identity=identity, run_id=f'demo-{day}-{i}', simulated=True,
                                    started_at=stamp, updated_at=stamp))
            report.update(dates=dates, entries=entries, day=day)
        elif action == 'smart':
            if serial == 'DEMO-3456':
                report['health'] = dict(percentage_used=4, temperature=36, sensors=[36, 37],
                    critical_warning=0, data_units_read=56054688, data_units_written=35937500,
                    power_on_hours=1286, power_cycles=342, unsafe_shutdowns=3, media_errors=0,
                    num_err_log_entries=0, passed=True, available_spare=100, nvme='1.4', firmware='DEMO')
            elif serial == 'DEMO-9012':
                report['health'] = dict(percentage_used=1, temperature=32, critical_warning=0,
                    power_on_hours=418, power_cycles=132, passed=True, available_spare=100)
            else:
                report.update(complete=False, error='smart_unavailable')
        else:
            if action in ('unlock', 'set-password', 'change-password', 'remove-password'):
                self.prompts = {
                    'unlock': ['current'], 'set-password': ['new', 'confirm'],
                    'change-password': ['current', 'new', 'confirm'], 'remove-password': ['current'],
                }[action]
                self.pending = report, serial
                self.next_prompt()
                return
            report['before'] = dict(locked=serial in self.locked)
            if action == 'protection' and serial not in self.locked:
                report['password_security'] = self.modes[serial]
        QTimer.singleShot(0, lambda: self.completed.emit(action, report))

    def next_prompt(self):
        self.prompt = self.prompts.pop(0)
        QTimer.singleShot(0, self.password_required.emit)

    def provide_password(self, value):
        report, serial = self.pending
        action = report['action']
        if value is None:
            report.update(complete=False, error='password_input_cancelled_no_auth_sent')
        elif self.prompts:
            self.next_prompt()
            return
        else:
            if action == 'unlock':
                self.locked.discard(serial)
            else:
                self.modes[serial] = 'disabled' if action == 'remove-password' else 'enabled'
                report.update(password_security=self.modes[serial], new_password_verified=True)
            report.update(after={'locked': False})
        QTimer.singleShot(0, lambda: self.completed.emit(action, report))


class PreviewWindow(LiveWindow):
    """The simulated state switcher is never created on a live window."""
    def __init__(self, runner):
        super().__init__(runner, auto_refresh=False)
        self.examples = QWidget()
        controls = QHBoxLayout(self.examples)
        controls.setContentsMargins(0, 0, 0, 0)
        controls.addWidget(label(tr('Protection example', '보호 상태 예시'), 'muted'))
        self.example_modes = QButtonGroup(self)
        for key, title in (('enabled', tr('On', '켜짐')), ('disabled', tr('Off', '꺼짐')),
                           ('unknown', tr('Unknown', '미확인'))):
            choice = button(title, lambda checked, mode=key: self.choose_example(mode))
            choice.setCheckable(True)
            choice.setProperty('mode', key)
            controls.addWidget(choice)
            self.example_modes.addButton(choice)
        controls.addStretch()
        self.dashboard_layout.insertWidget(0, self.examples)
        self.tabs.currentChanged.connect(self.render)
        self.render()

    def choose_example(self, mode):
        if not self.selected or self.live_busy:
            return
        self.mode = None if mode == 'unknown' else mode
        if self.mode:
            self.runner.modes[self.selected['serials'][0]] = self.mode
            self.locked = False
        self.message.clear()
        self.render()

    def render(self, *_):
        super().render()
        if not hasattr(self, 'examples'):
            return
        self.examples.setVisible(bool(self.tabs.currentIndex() == 3 and self.selected
                                      and self.selected['model'] == 'PSSD T7 Shield' and self.locked is not True))
        self.examples.setEnabled(not self.live_busy)
        for control in self.example_modes.buttons():
            control.setChecked(control.property('mode') == (self.mode or 'unknown'))


def preview_window():
    runner = PreviewRunner()
    window = PreviewWindow(runner)
    window.setWindowTitle(tr('T7 · Simulation only', 'T7 · 시뮬레이션 전용'))
    window.received('list', dict(complete=True, candidates=runner.devices, simulated=True))
    window.devices.setCurrentIndex(0)
    window.received('protection', dict(complete=True, before=dict(locked=False),
                                       password_security='enabled', simulated=True))
    window.read_smart()
    return window
