"""Read-only integration tests use a fake runner; no device commands or pkexec."""
import os
import unittest
from unittest.mock import patch
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
try:
    from PySide6.QtCore import QObject, Signal
    from PySide6.QtWidgets import QApplication
    from t7manager.gui.backend import command
    from t7manager.gui.dashboard import tr
    from t7manager.gui.live import LiveWindow
except ModuleNotFoundError as exc:
    if exc.name != 'PySide6':
        raise
    QApplication = None

if QApplication:
    class FakeRunner(QObject):
        completed = Signal(str, dict)
        password_required = Signal()
        def __init__(self):
            super().__init__()
            self.calls = []
        def end_session(self):
            pass
        def start(self, *args):
            self.calls.append(args)


@unittest.skipIf(QApplication is None, 'Optional Qt dependency absent')
class LiveTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        from unittest.mock import patch
        self.pref_load = patch('t7manager.gui.dialogs.preferences.load', return_value=('light', 0))
        self.pref_save = patch('t7manager.gui.dialogs.preferences.save', return_value=True)
        self.pref_load.start()
        self.pref_save.start()
        self.addCleanup(self.pref_load.stop)
        self.addCleanup(self.pref_save.stop)
        self.runner = FakeRunner()
        self.window = LiveWindow(self.runner, auto_refresh=False)

    def tearDown(self):
        self.window.live_busy = False
        self.window.close()
        self.window.deleteLater()
        from PySide6.QtCore import QCoreApplication, QEvent
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)

    def listed(self, model='PSSD T7 Shield'):
        self.window.refresh_devices()
        self.runner.completed.emit('list', {'complete': True, 'candidates': [
            {'model': model, 'device': '/dev/fake', 'serials': ['TEST-SERIAL']}]})

    def protection(self, mode='enabled'):
        self.window.check_protection()
        self.assertEqual(self.runner.calls[-1][0], 'protection')
        self.runner.completed.emit('protection', {'complete': True, 'after': {'locked': False},
                                                   'password_security': mode})

    def test_live_window_has_no_demo_runtime(self):
        from t7manager.gui.base_window import BaseWindow
        from t7manager.gui.simulation.window import Window
        self.assertIsInstance(self.window, BaseWindow)
        self.assertNotIsInstance(self.window, Window)
        for name in ('model', 'timer', 'scenario', 'password'):
            self.assertFalse(hasattr(self.window, name), name)
        self.assertIs(self.window.unlock_row(), self.window.action_row)

    def test_worker_events_dispatch_once_and_validate_result_action(self):
        from t7manager.gui.backend import CliRunner
        from types import SimpleNamespace
        from unittest.mock import Mock
        # Exercise state transitions without creating/replacing native QObjects.
        runner = SimpleNamespace(process=Mock(), operation_dispatched=False,
                                 session_mode=True, authorization_seconds=60,
                                 action='status', busy=True, output=bytearray(), completed=Mock())
        runner.dispatch_initial = lambda: CliRunner.dispatch_initial(runner)
        runner.deliver = lambda report: CliRunner.deliver(runner, report)
        CliRunner.handle_event(runner, {'event': 'session_ready', 'seconds': 60})
        CliRunner.handle_event(runner, {'event': 'worker_started'})
        runner.process.write.assert_called_once_with(b'{"start": true}\n')
        with self.assertRaises(ValueError):
            CliRunner.handle_event(runner, {'event': 'result', 'report': {'action': 'unlock'}})
        runner.completed.emit.assert_not_called()
        report = {'action': 'status', 'complete': True}
        CliRunner.handle_event(runner, {'event': 'result', 'report': report})
        runner.completed.emit.assert_called_once_with('status', report)
        self.assertFalse(runner.busy)

    def test_no_automatic_status_and_single_selection(self):
        self.listed()
        self.assertEqual(len(self.runner.calls), 1)
        self.assertTrue(self.window.unlock.isEnabled())
        self.window.start()
        self.window.start()
        self.assertEqual(len(self.runner.calls), 2)
        self.assertEqual(self.runner.calls[-1], ('status', 'TEST-SERIAL', False))
        self.assertFalse(self.window.devices.isEnabled())
        self.runner.completed.emit('status', {'complete': True, 'before': {'locked': True}})
        self.assertIn(tr('Locked', '잠김'), self.window.heading.text())

    def test_details_window_does_not_dispatch_or_cancel_active_status(self):
        self.listed()
        self.window.start()
        calls = list(self.runner.calls)
        self.assertTrue(self.window.live_busy)
        self.window.open_details_window()
        self.app.processEvents()
        self.assertEqual(self.runner.calls, calls)
        details = self.window.log_viewer
        details.close()
        self.assertIsNone(self.window.log_viewer)
        self.assertTrue(self.window.live_busy)
        self.assertEqual(self.runner.calls, calls)
        self.runner.completed.emit('status', {'complete': True, 'before': {'locked': True}})
        self.assertIn(tr('Locked', '잠김'), self.window.heading.text())

    def test_launcher_destroys_main_window_before_interpreter_shutdown(self):
        import subprocess
        import sys
        from pathlib import Path
        script = """
import sys
from unittest.mock import patch
from PySide6.QtCore import QTimer
from shiboken6 import isValid
from t7_gui import main
if '--demo' in sys.argv:
    from t7manager.gui.simulation.window import Window as window_type
else:
    from t7manager.gui.live import LiveWindow as window_type
original_init = window_type.__init__
windows = []
def start_and_close(window):
    if '--demo' not in sys.argv:
        original_init(window, auto_refresh=False)
    else:
        original_init(window)
    windows.append(window)
    QTimer.singleShot(0, window.close)
with patch.object(window_type, '__init__', start_and_close):
    assert main() == 0
assert len(windows) == 1 and not isValid(windows[0])
if '--demo' in sys.argv:
    assert 't7manager.gui.live' not in sys.modules
else:
    assert 't7manager.gui.simulation' not in sys.modules
"""
        for args in ([], ['--demo']):
            with self.subTest(args=args):
                result = subprocess.run([sys.executable, '-c', script, *args],
                                        cwd=Path(__file__).resolve().parents[2],
                                        capture_output=True, text=True, timeout=15)
                self.assertEqual(result.returncode, 0, result.stderr)

    def test_log_windows_are_destroyed_on_close_and_process_exits_cleanly(self):
        import subprocess
        import sys
        script = """
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import QCoreApplication, QEvent
from t7manager.gui.dialogs.log_viewer import LogViewer
from shiboken6 import isValid
app = QApplication([])
for _ in range(5):
    viewer = LogViewer(lambda day: None)
    viewer.show()
    app.processEvents()
    viewer.close()
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    assert not isValid(viewer), 'Closed log dialog still owns native objects'
"""
        result = subprocess.run([sys.executable, '-c', script], capture_output=True,
                                text=True, timeout=15)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_log_summary_failure_preserves_json_and_next_selection(self):
        from t7manager.gui.dialogs.log_viewer import LogViewer
        viewer = LogViewer(lambda day: None)
        def dispose_viewer():
            viewer.close()
            from PySide6.QtCore import QCoreApplication, QEvent
            QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        self.addCleanup(dispose_viewer)
        bad = {'action': 'status', 'complete': True, 'before': 'invalid',
               'run_id': 'bad', 'started_at': '2026-10-25T12:00:00+00:00'}
        good = {'action': 'status', 'complete': True, 'before': {'locked': True},
                'run_id': 'good', 'started_at': '2026-10-25T12:01:00+00:00'}
        viewer.entries = [good, bad]
        viewer.show_entry(0)
        self.assertIn(tr('Locked', '잠김'), viewer.human.toPlainText())
        viewer.show_entry(1)
        self.assertIn(tr('Summary unavailable', '요약을 표시할 수 없습니다'), viewer.human.toPlainText())
        self.assertNotIn(tr('Locked', '잠김'), viewer.human.toPlainText())
        import json
        self.assertEqual(json.loads(viewer.raw.toPlainText()), bad)
        viewer.show_entry(0)
        self.assertIn(tr('Locked', '잠김'), viewer.human.toPlainText())
        self.assertEqual(json.loads(viewer.raw.toPlainText()), good)

    def test_log_viewer_selects_date_and_reads_without_ssd_operation(self):
        self.listed()
        self.window.open_logs()
        self.assertIsNotNone(self.window.log_viewer)
        self.assertGreaterEqual(self.window.log_viewer.minimumWidth(), 640)
        self.assertGreaterEqual(self.window.log_viewer.days.minimumWidth(), 180)
        self.assertEqual(self.window.log_viewer.days.objectName(), 'logDate')
        self.assertIn('QComboBox#logDate::drop-down', self.window.log_viewer.styleSheet())
        viewer = self.window.log_viewer
        self.assertEqual(viewer.sources.currentIndex(), 0)
        self.assertEqual(viewer.runs.count(), 1)
        viewer.sources.setCurrentIndex(1)
        self.assertTrue(viewer.load_button.isEnabled())
        self.assertEqual([call[0] for call in self.runner.calls], ['list'])
        viewer.load_button.click()
        self.assertFalse(viewer.load_button.isEnabled())
        self.assertEqual(self.runner.calls[-1], ('logs', 'TEST-SERIAL', False, None))
        self.runner.completed.emit('logs', {'action': 'logs', 'complete': True,
            'dates': ['2026-10-11'], 'day': '2026-10-11', 'device_commands_sent': False,
            'entries': [{'action': 'status', 'complete': True, 'run_id': 'a' * 32,
                         'started_at': '2026-10-11T00:00:00+00:00',
                         'updated_at': '2026-10-11T00:00:01+00:00'}]})
        self.assertEqual(self.window.log_viewer.runs.count(), 1)
        self.assertIn('Log ID', self.window.log_viewer.human.toPlainText())
        self.assertEqual(self.runner.calls[-1], ('logs', 'TEST-SERIAL', False, None))
        self.window.log_viewer.days.addItem('2026-10-10')
        self.window.log_viewer.days.setCurrentText('2026-10-10')
        self.assertEqual(self.runner.calls[-1], ('logs', 'TEST-SERIAL', False, '2026-10-10'))
        self.window.log_viewer.close()

    def test_unverified_opt_in_and_error(self):
        self.listed('PSSD T7 Touch')
        self.assertFalse(self.window.unlock.isEnabled())
        self.window.unverified.setChecked(True)
        self.assertTrue(self.window.unlock.isEnabled())
        self.window.start()
        self.runner.completed.emit('status', {'complete': False, 'error_stage': 'host checks', 'error': 'device_in_use'})
        self.assertIn('could not be accepted', self.window.message.text())
        self.assertEqual(len(self.runner.calls), 2)

    def test_refresh_clears_stale_selection(self):
        self.listed()
        self.window.refresh_devices()
        self.runner.completed.emit('list', {'complete': True, 'candidates': []})
        self.assertIsNone(self.window.selected)
        self.assertFalse(self.window.unlock.isEnabled())

    def test_command_allowlist_and_no_shell_interpolation(self):
        with self.assertRaises(ValueError):
            command('erase', 'TEST')
        for action in ('pending-verify', 'pending-archive', 'pending-inspect'):
            with self.subTest(action=action), self.assertRaises(ValueError):
                command(action, 'TEST')
        with patch('t7manager.gui.backend.shutil.which', return_value='/usr/bin/pkexec'):
            program, args = command('status', '--odd;serial', True)
        self.assertEqual(program, '/usr/bin/pkexec')
        self.assertTrue(any(arg.endswith('gui_worker.py') for arg in args))
        self.assertIn('--action=status', args)
        self.assertIn('--serial=--odd;serial', args)
        self.assertIn('--allow-unverified-model', args)
        self.assertNotIn('--save-results', args)
        self.assertNotIn('--execute', command('list')[1])

    def test_password_actions_use_worker_and_busy_controls(self):
        self.listed()
        self.protection()
        for action in ('change-password', 'set-password', 'remove-password'):
            with patch('t7manager.gui.backend.shutil.which', return_value='/usr/bin/pkexec'):
                program, args = command(action, 'TEST')
            self.assertIn('--action=' + action, args)
            self.assertTrue(any(arg.endswith('gui_worker.py') for arg in args))
        self.window.password_operation('change-password')
        self.assertEqual(self.runner.calls[-1], ('change-password', 'TEST-SERIAL', False))
        self.assertTrue(all(not b.isEnabled() for b in self.window.password_buttons.values()))
        self.runner.completed.emit('change-password', {'complete': False, 'error': 'authentication_rejected'})
        self.assertTrue(self.window.protection.isEnabled())
        self.assertFalse(any(b.isEnabled() for b in self.window.password_buttons.values()))

    def test_mode_controls_are_mutually_exclusive_and_discovery_is_not_enough(self):
        self.listed()
        w = self.window
        def allowed():
            return {key for key, b in w.password_buttons.items() if b.isEnabled()}
        self.assertFalse(allowed())
        w.start()
        self.runner.completed.emit('status', {'complete': True,
            'before': {'locked': False, 'locking_enabled': True}})
        self.assertFalse(allowed())
        self.assertFalse(w.protection.isHidden())
        self.protection('disabled')
        self.assertEqual(allowed(), {'set-password'})
        self.assertTrue(w.change_row.isHidden())
        w.password_operation('set-password')
        self.runner.completed.emit('set-password', {'complete': True, 'after': {'locked': False},
                                                     'password_security': 'enabled'})
        self.assertEqual(allowed(), {'remove-password', 'change-password'})
        self.assertFalse(w.change_row.isHidden())
        w.start()
        self.runner.completed.emit('status', {'complete': True, 'before': {'locked': True}})
        self.assertFalse(allowed())
        self.assertTrue(w.real_unlock.isEnabled())
        self.assertFalse(w.protection.isEnabled())

    def test_smart_tab_only_reads_on_explicit_request(self):
        self.listed()
        w = self.window
        w.show()
        self.app.processEvents()
        for control in (w.smart_button, w.smart_details, w.sample_time):
            self.assertFalse(control.isVisible())
        self.assertIn('S.M.A.R.T.', w.health_status.text())
        w.tabs.setCurrentIndex(1)
        self.app.processEvents()
        self.assertEqual(w.tabs.tabText(1), 'S.M.A.R.T.')
        self.assertTrue(w.smart_empty.isVisible())
        self.assertFalse(w.health_table.isVisible())
        self.assertTrue(w.smart_button.isVisible())
        self.assertEqual(w.smart_button.text(), tr('Read', '조회하기'))
        self.assertFalse(w.smart_details.isEnabled())
        self.assertEqual([call[0] for call in self.runner.calls], ['list'])

        w.smart_button.click()
        self.assertFalse(w.smart_button.isEnabled())
        self.runner.completed.emit('smart', {'complete': True, 'health': {'temperature': 36}})
        self.assertFalse(w.smart_empty.isVisible())
        self.assertTrue(w.health_table.isVisible())
        self.assertRegex(w.sample_time.text(), r'\d\d:\d\d:\d\d$')
        self.assertEqual(w.smart_button.text(), tr('Refresh', '새로고침'))
        with patch('t7manager.gui.dialogs.smart.QDialog.exec', return_value=0) as opened:
            w.smart_details.click()
            opened.assert_called_once()
        w.tabs.setCurrentIndex(0)
        self.assertEqual(w.temp.text(), '36 °C')
        w.tabs.setCurrentIndex(1)
        self.app.processEvents()
        self.assertEqual([call[0] for call in self.runner.calls], ['list', 'smart'])
        w.smart_button.click()
        self.assertFalse(w.smart_details.isEnabled())
        self.assertEqual([call[0] for call in self.runner.calls], ['list', 'smart', 'smart'])
        self.runner.completed.emit('smart', {'complete': False, 'error': 'smart_unavailable'})
        self.assertTrue(w.smart_empty.isVisible())
        self.assertFalse(w.smart_details.isEnabled())
        self.assertEqual(w.smart_button.text(), tr('Read', '조회하기'))

    def test_multidrive_selection_resets_mode_and_health(self):
        w = self.window
        self.runner.completed.emit('list', {'complete': True, 'candidates': [
            {'model': 'PSSD T7 Shield', 'device': '/dev/fake' + serial, 'serials': [serial]}
            for serial in ('ONE', 'TWO')]})
        self.assertIsNone(w.selected)
        self.assertFalse(self.runner.calls)
        w.devices.setCurrentIndex(0)
        self.protection()
        w.read_smart()
        self.assertEqual(self.runner.calls[-1], ('smart', 'ONE', False))
        self.assertFalse(w.devices.isEnabled())
        self.runner.completed.emit('smart', {'complete': True, 'health': {
            'percentage_used': 104, 'data_units_written': 15483463}})
        self.assertEqual(w.ring.text(), '0%')
        self.assertEqual(w.counters[1].text(), '7.93 TB')
        self.assertEqual(w.temp.text(), '—')
        self.assertEqual(w.mode, 'enabled')
        w.devices.setCurrentIndex(1)
        self.assertFalse(w.health)
        self.assertEqual(w.ring.text(), '—')
        self.assertIsNone(w.mode)
        self.assertTrue(w.health_table.isHidden())
        self.assertEqual(w.sample_time.text(), tr('Last read  —', '마지막 조회  —'))
        self.assertEqual(w.smart_button.text(), tr('Read', '조회하기'))
        self.assertFalse(w.smart_details.isEnabled())
        self.assertFalse(any(b.isEnabled() for b in w.password_buttons.values()))
        w.read_smart()
        self.assertEqual(self.runner.calls[-1], ('smart', 'TWO', False))
        self.runner.completed.emit('smart', {'complete': False, 'error': 'smartctl_required'})
        self.assertIn('smartmontools', w.message.text())

    def test_preview_completes_modes_with_no_device_runner(self):
        from PySide6.QtWidgets import QMessageBox
        from t7manager.gui.simulation.preview import preview_window
        from t7manager.gui.dialogs.password_dialog import PasswordDialog
        with patch('t7manager.gui.backend.CliRunner.start', side_effect=AssertionError), \
                patch('t7manager.gui.live.QMessageBox.question', return_value=QMessageBox.StandardButton.Yes), \
                patch.object(PasswordDialog, 'exec', return_value=1):
            w = preview_window()
            def settle():
                for _ in range(8):
                    self.app.processEvents()
                self.assertFalse(w.live_busy)
                self.assertIsNone(w.prompt_dialog)
            try:
                settle()
                self.assertTrue(w.health)
                w.check_protection()
                settle()
                self.assertEqual(w.mode, 'enabled')
                for action, expected in (('change-password', 'enabled'),
                                         ('remove-password', 'disabled'), ('set-password', 'enabled')):
                    w.password_buttons[action].click()
                    settle()
                    self.assertEqual(w.mode, expected)
                    self.assertNotIn('DemoOnly', repr(w.session))
            finally:
                w.close()
                w.deleteLater()

    def test_password_form_answers_only_in_prompt_order_and_clears(self):
        from t7manager.gui.dialogs.password_dialog import PasswordDialog
        dialog = PasswordDialog(self.window, 'change-password', 'fake')
        for name, value in [('current', 'Old1234'), ('new', 'New1234'), ('confirm', 'typo')]:
            dialog.inputs[name].setText(value)
        self.assertFalse(dialog.submit.isEnabled())
        dialog.inputs['confirm'].setText('New1234')
        self.assertTrue(dialog.submit.isEnabled())
        self.assertIsNone(dialog.take('new'))
        for name in ('current', 'new', 'confirm'):
            field = dialog.inputs[name]
            self.assertEqual(dialog.take(name), 'Old1234' if name == 'current' else 'New1234')
            self.assertEqual(field.text(), '')
        dialog.dispose()

    def test_remove_confirmation_cancel_sends_no_request(self):
        from PySide6.QtWidgets import QMessageBox
        self.listed()
        self.protection()
        before = len(self.runner.calls)
        with patch('t7manager.gui.live.QMessageBox.question', return_value=QMessageBox.StandardButton.No) as question:
            self.window.password_operation('remove-password')
        question.assert_called_once()
        self.assertEqual(len(self.runner.calls), before)

    def test_pipe_stays_open_between_password_prompts(self):
        from unittest.mock import Mock
        from t7manager.gui.backend import CliRunner
        runner = CliRunner()
        runner.process = Mock()
        runner.busy = True
        for value in ('Old1234', 'New1234', 'New1234'):
            runner.awaiting_password = True
            runner.provide_password(value)
            runner.process.closeWriteChannel.assert_not_called()
        self.assertEqual(runner.process.write.call_count, 3)
        runner.awaiting_password = True
        runner.provide_password(None)
        runner.process.closeWriteChannel.assert_called_once()

    def test_runner_reuses_worker_then_revokes_without_device_io(self):
        import sys
        import time
        from pathlib import Path
        from t7manager.gui.backend import CliRunner
        runner = CliRunner()
        runner.authorization_seconds = 60
        results = []
        runner.completed.connect(lambda action, result: results.append((action, result)))
        script = '''
import json, sys
import gui_worker as worker
identity = {'device': '/dev/fake', 'model': 'PSSD T7 Shield', 'serials': ['TEST']}
worker.execution.execute = lambda action, request, host_adapter: {'action': action, 'complete': True, 'identity': identity}
sys.argv = ['worker', '--action=status', '--serial=TEST', '--session-seconds=60']
raise SystemExit(worker.main())
'''
        def wait_for(count):
            deadline = time.monotonic() + 5
            while len(results) < count and time.monotonic() < deadline:
                self.app.processEvents()
                time.sleep(.01)
            self.assertEqual(len(results), count)
        with patch('t7manager.gui.backend.command', return_value=(sys.executable, ['-u', '-c', script])) as launch:
            try:
                runner.start('status', 'TEST')
                wait_for(1)
                runner.start('status', 'TEST')
                wait_for(2)
                self.assertEqual(launch.call_count, 1)
                runner.end_session()
                runner.start('status', 'TEST')
                wait_for(3)
                self.assertEqual(launch.call_count, 2)
            finally:
                runner.busy = False
                runner.end_session()
        self.assertTrue(all(result['complete'] for _, result in results))

    def test_authorization_cancel_and_lost_worker_result_are_distinct(self):
        from unittest.mock import Mock
        from PySide6.QtCore import QProcess
        from t7manager.gui.backend import CliRunner
        for code, started, cancelled in ((126, False, True), (126, True, False), (127, False, True), (1, True, False)):
            runner = CliRunner()
            runner.busy = True
            runner.action = 'unlock'
            runner.session_mode = False
            runner.operation_dispatched = started
            runner.worker_started = started
            runner.output = bytearray()
            runner.overflow = False
            runner.final_report = None
            results = []
            runner.completed.connect(lambda action, result: results.append(result))
            with patch.object(runner, 'read_output'), patch.object(runner, 'read_error'):
                runner.finished(code, QProcess.ExitStatus.NormalExit)
            self.assertEqual(results[0]['launch_diagnostic']['exit_code'], code)
            self.assertEqual(results[0]['launch_diagnostic']['worker_started_observed'], started)
            if code == 127 and not started:
                self.assertEqual(results[0]['error'], 'authorization_or_launch_failed_before_start')
            self.assertEqual(results[0]['recovery_required'], not cancelled)
            self.assertEqual(results[0]['changes_may_have_occurred'], not cancelled)
            if cancelled and code == 126:
                self.assertEqual(results[0]['error'], 'authorization_cancelled')

    def test_active_operation_blocks_controls_and_window_close(self):
        from PySide6.QtGui import QCloseEvent
        self.listed()
        self.protection()
        self.window.password_operation('change-password')
        self.assertFalse(self.window.settings_button.isEnabled())
        self.assertFalse(self.window.devices.isEnabled())
        event = QCloseEvent()
        self.window.closeEvent(event)
        self.assertFalse(event.isAccepted())
        self.runner.completed.emit('change-password', {'complete': False, 'error': 'password_input_cancelled_no_auth_sent'})
        self.assertTrue(self.window.settings_button.isEnabled())
        self.assertTrue(self.window.devices.isEnabled())

    def test_success_with_storage_warning_visible_in_main_window(self):
        self.listed()
        self.runner.completed.emit('unlock', {
            'action': 'unlock', 'complete': True, 'outcome': 'unlocked',
            'after': {'locked': False}, 'result_save_error': 'result_checkpoint_failed'})
        self.assertIn(tr('Unlocked', '잠금 해제됨'), self.window.heading.text())
        self.assertIn(tr('Log/result saving failed', '기록 저장 실패'), self.window.message.text())

    def test_log_viewer_warns_about_skipped_files_even_without_readable_logs(self):
        self.listed()
        self.window.open_logs()
        self.window.log_viewer.sources.setCurrentIndex(1)
        self.window.log_viewer.load_button.click()
        self.runner.completed.emit('logs', {
            'action': 'logs', 'complete': True, 'dates': [], 'day': None,
            'entries': [], 'skipped_count': 1,
            'warnings': [{'file': 'a' * 32 + '.json', 'reason': 'unreadable_or_invalid_json'}]})
        viewer = self.window.log_viewer
        self.assertIn(tr('1 unreadable log(s) skipped', '기록 1건을 건너뛰었습니다'), viewer.notice.text())
        self.assertIn('a' * 32, viewer.notice.toolTip())
        self.assertEqual(viewer.runs.count(), 0)

    def test_session_works_without_selection_and_follows_results_only_when_checked(self):
        w = self.window
        w.logs_button.click()
        viewer = w.log_viewer
        viewer.sources.setCurrentIndex(1)
        self.assertFalse(viewer.load_button.isEnabled())
        self.assertEqual(self.runner.calls, [])
        self.listed()
        self.assertIsNone(w.log_viewer)
        w.open_logs()
        viewer = w.log_viewer
        viewer.follow.setChecked(False)
        w.start()
        self.assertEqual(viewer.runs.count(), 2)
        self.assertEqual(viewer.runs.currentRow(), 1)
        self.assertFalse(viewer.load_button.isEnabled())
        viewer.follow.setChecked(True)
        self.assertEqual(viewer.runs.currentRow(), 0)
        self.assertIn('"pending": true', viewer.raw.toPlainText())
        self.runner.completed.emit('status', {'complete': True, 'before': {'locked': False}})
        self.assertEqual(viewer.runs.count(), 2)
        self.assertIn('"locked": false', viewer.raw.toPlainText())
        self.assertTrue(viewer.load_button.isEnabled())
        self.assertEqual([c[0] for c in self.runner.calls], ['list', 'status'])

    def test_saved_log_reply_does_not_replace_current_session_or_trigger_extra_load(self):
        self.listed()
        self.window.open_logs()
        viewer = self.window.log_viewer
        viewer.sources.setCurrentIndex(1)
        viewer.load_button.click()
        viewer.sources.setCurrentIndex(0)
        self.runner.completed.emit('logs', {'complete': True, 'dates': ['2026-12-01'], 'day': None})
        self.assertEqual(self.runner.calls[-1], ('logs', 'TEST-SERIAL', False, '2026-12-01'))
        self.runner.completed.emit('logs', {'complete': True, 'dates': ['2026-12-01'], 'day': '2026-12-01',
            'entries': [{'action': 'status', 'complete': True, 'run_id': 'saved-id'}]})
        self.assertNotIn('saved-id', viewer.raw.toPlainText())
        viewer.sources.setCurrentIndex(1)
        self.assertIn('saved-id', viewer.raw.toPlainText())
        self.assertEqual(len(self.runner.calls), 3)
        viewer.refresh_button.click()
        self.runner.completed.emit('logs', {'complete': False})
        self.assertTrue(viewer.load_button.isEnabled())
        self.assertFalse(viewer.raw.toPlainText())

    def test_session_exports_selected_summary_or_json_only(self):
        self.listed()
        w = self.window
        w.start()
        self.runner.completed.emit('status', {'complete': True, 'before': {'locked': True}})
        w.open_logs()
        v = w.log_viewer
        with patch.object(w, 'copy_text') as copy, patch.object(w, 'export_detail_text') as save:
            v.copy.click()
            copy.assert_called_once_with(v.human.toPlainText(), v)
            v.tabs.setCurrentIndex(1)
            v.save.click()
            save.assert_called_once_with(v.raw.toPlainText(), v)
            self.assertNotIn('candidates', v.raw.toPlainText())

    def test_card_navigation_and_no_false_healthy_verdict(self):
        from PySide6.QtWidgets import QPushButton
        self.listed()
        w = self.window
        cards = w.findChildren(QPushButton, 'metric')
        self.assertEqual(len(cards), 2)
        for card in cards:
            w.tabs.setCurrentIndex(0)
            card.click()
            self.assertEqual(w.tabs.currentIndex(), 1)
        self.assertEqual(len(self.runner.calls), 1)
        for data, expected in [({'temperature': 36}, 'muted'), ({'passed': True}, 'muted'),
                               ({'passed': True, 'critical_warning': 0}, 'health'),
                               ({'passed': True, 'critical_warning': 1}, 'alert'),
                               ({'passed': False}, 'alert')]:
            w.update_health(data)
            self.assertEqual(w.verdict.objectName(), expected)

    def test_preview_settings_cancel_and_apply_do_not_persist(self):
        from t7manager.gui.simulation.preview import preview_window
        from t7manager.gui.dialogs.preferences import SettingsDialog
        with patch('t7manager.gui.dialogs.preferences.save', side_effect=AssertionError), patch('t7manager.gui.backend.CliRunner.start', side_effect=AssertionError):
            w = preview_window()
            self.addCleanup(w.deleteLater)
            for _ in range(5):
                self.app.processEvents()
            self.assertFalse(w.settings_button.isHidden())
            dialog = SettingsDialog(w, 'light', 0, w.apply_settings)
            dialog.theme.button(1).click()
            self.assertTrue(w.is_dark)
            dialog.reject()
            self.assertFalse(w.is_dark)
            dialog = SettingsDialog(w, 'light', 0, w.apply_settings)
            dialog.theme.button(1).click()
            dialog.duration.setCurrentIndex(2)
            dialog.apply_selection(close=True)
            self.assertTrue(w.is_dark)
            self.assertEqual(w.authorization_seconds, 300)
            w.open_logs()
            viewer = w.log_viewer
            viewer.sources.setCurrentIndex(1)
            viewer.load_button.click()
            for _ in range(5):
                self.app.processEvents()
            self.assertEqual(viewer.days.count(), 2)
            self.assertTrue(viewer.runs.count())
            self.assertIn('demo-', viewer.raw.toPlainText())
            w.close()

    def test_log_request_cannot_populate_reopened_viewer(self):
        self.listed()
        w = self.window
        w.open_logs()
        w.log_viewer.sources.setCurrentIndex(1)
        w.log_viewer.load_button.click()
        w.log_viewer.close()
        w.open_logs()
        self.runner.completed.emit('logs', {'complete': True, 'dates': ['2026-12-01'], 'day': None})
        self.assertEqual(len(self.runner.calls), 2)
        self.assertFalse(w.log_viewer.loaded)
        self.assertFalse(w.live_busy)

    def test_preview_state_switches_are_exclusive_and_preview_only(self):
        from t7manager.gui.simulation.preview import preview_window
        self.assertFalse(hasattr(self.window, 'example_modes'))
        w = preview_window()
        self.addCleanup(w.deleteLater)
        for _ in range(5):
            self.app.processEvents()
        w.tabs.setCurrentIndex(3)
        choices = {b.property('mode'): b for b in w.example_modes.buttons()}
        for key, op in [('disabled', 'set-password'), ('enabled', 'remove-password'), ('unknown', None)]:
            choices[key].click()
            self.assertEqual(w.protection.isHidden(), bool(op))
            for name in ('set-password', 'remove-password'):
                self.assertEqual(w.password_buttons[name].isHidden(), name != op)
            self.assertEqual(w.change_row.isHidden(), key != 'enabled')
        w.close()

    def test_large_window_keeps_overview_together_and_gives_space_to_readings(self):
        from PySide6.QtCore import QPoint
        from PySide6.QtWidgets import QPushButton
        self.listed()
        w = self.window
        w.update_health(dict(passed=True, critical_warning=0, temperature=36, sensors=[36, 37],
                             percentage_used=4, power_on_hours=1286, power_cycles=342))
        w.show()
        card = w.findChildren(QPushButton, 'metric')[0]

        def y(widget):
            return widget.mapTo(w, QPoint()).y()

        gaps = []
        reading_heights = []
        for width, height in ((760, 680), (1074, 807), (1680, 1050)):
            w.tabs.setCurrentIndex(0)
            w.resize(width, height)
            self.app.processEvents()
            gap = y(w.counters[0]) - y(card) - card.height()
            self.assertGreater(gap, 0)
            self.assertLess(gap, 80)
            self.assertLess(y(w.stamp) - y(w.counters[0]) - w.counters[0].height(), 80)
            gaps.append(gap)
            content = w.dashboard_layout.parentWidget()
            self.assertLessEqual(content.width(), 960)
            self.assertLessEqual(abs(content.x() * 2 + content.width() - w.centralWidget().width()), 1)
            w.tabs.setCurrentIndex(1)
            self.app.processEvents()
            reading_heights.append(w.health_table.height())
        self.assertLess(max(gaps) - min(gaps), 10)
        self.assertGreater(reading_heights[-1], reading_heights[0] + 200)
        self.assertEqual([call[0] for call in self.runner.calls], ['list'])

    def test_text_remains_legible_in_both_themes(self):
        from PySide6.QtGui import QFont
        w = self.window
        w.show()
        for dark in (True, False):
            w.apply_theme(dark)
            self.app.processEvents()
            for caption in (w.sensors, w.space, w.stamp, w.wear, w.mount_state):
                self.assertGreaterEqual(caption.font().pixelSize(), 14)
                self.assertGreaterEqual(caption.font().weight(), QFont.Weight.Medium)
            self.assertGreaterEqual(w.logs_button.font().pixelSize(), 15)
            self.assertGreaterEqual(w.counters[0].font().pixelSize(), 22)
