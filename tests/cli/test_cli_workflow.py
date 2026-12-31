"""Public CLI workflows with synthetic enumeration, temporary state and no hardware."""
from contextlib import ExitStack, redirect_stderr, redirect_stdout
import io
import json
import os
import subprocess
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from t7manager import errors, paths
from t7manager.core import device, health, inventory, safety
from t7manager.storage import records
from t7manager.cli import main as cli, output, parser, selection
from t7manager.operations import password, security, unlock
from tests.helpers.device import FakeHost, INFO, NEW, MountedHost
from tests.helpers.setup import SetupHost, UNLOCKED, DISABLED

SECOND = dict(NEW, serials=['SECOND'])
TOUCH = dict(SECOND, model='PSSD T7 Touch')


class Workflow(unittest.TestCase):
    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        self.root = Path(stack.enter_context(tempfile.TemporaryDirectory()))
        self.runtime = self.root / 'runtime'
        self.home = self.runtime / str(os.getuid())
        self.home.mkdir(parents=True, mode=0o700)
        stack.enter_context(patch.dict(os.environ, {'SUDO_UID': str(os.getuid())}))
        stack.enter_context(patch.object(selection, 'RUNTIME', self.runtime))
        stack.enter_context(patch.object(paths, 'BASE', self.root))
        self.devices = stack.enter_context(patch.object(device, 'list_devices', return_value=[INFO]))
        self.gen = stack.enter_context(patch.object(device, 'generation', return_value='42'))
        self.full_snapshot = safety.usage_snapshot
        self.usage = stack.enter_context(patch.object(safety, 'usage_snapshot', return_value={'idle': True}))
        stack.enter_context(patch.object(safety, 'local_output'))
        stack.enter_context(patch('subprocess.Popen', side_effect=AssertionError('unexpected subprocess')))
        stack.enter_context(patch('shutil.which', return_value='/mock'))
        stack.enter_context(patch('os.geteuid', return_value=0))
        stack.enter_context(patch('os.umask'))
        stack.enter_context(patch('resource.setrlimit'))

    def run_cli(self, *argv, answers=None, status=0):
        stream = io.StringIO(answers or '')
        stream.isatty = lambda: answers is not None
        with patch.object(sys, 'stdin', stream), redirect_stdout(io.StringIO()) as out, redirect_stderr(io.StringIO()) as err:
            rc = cli.main([*argv, '--lang=en'])
        self.assertEqual(rc, status, out.getvalue())
        self.stderr = err.getvalue()
        return out.getvalue()

    def report(self, *argv, **kwargs):
        return json.loads(self.run_cli(*argv, '-j', **kwargs))

    def test_argument_guard_before_selection(self):
        for argv in (['--exe'], ['unlock', '--e'], ['unlock', '--allow'],
                     ['password', 'change', '--execute', '--dry-run'],
                     ['--serial=', 'unlock'], ['-s', 'A', 'info', '--serial', 'B'],
                     ['-s', 'A', 'unlock', '-d', '1'], ['info', '--execute'], ['diagnostics','doctor','-d','1'],
                     ['unlock', '-d', '/dev/sda1'], ['status', '--last', '2'],
                     ['logs', '--last', '101'], ['--execute'], ['--execute', 'unknown'],
                     ['password', '--execute'], ['--execute', 'diagnostics', 'doctor']):
            with self.subTest(argv=argv):
                self.assertFalse(self.report(*argv, status=1)['device_commands_sent'])
        self.assertEqual(self.report('samrt', status=1)['suggestion'], 'smart')
        self.devices.assert_not_called()

    def test_separator_never_reactivates_execute(self):
        # Older argparse versions can reparse a leading "--" in intermixed mode.
        for argv in (['--', 'unlock', '--execute'], ['unlock', '--', '--execute'],
                     ['--', 'password', 'disable', '--execute']):
            with self.subTest(argv=argv), self.assertRaises(errors.Stop):
                parser.parse(argv)

    def test_language_cannot_fill_a_missing_selector_value(self):
        with patch.object(unlock, 'execute_unlock', return_value={'complete': True}) as execute:
            for argv in (['-s', '--lang', 'en', 'TEST'], ['--device', '--lang=ko', INFO['device']]):
                with self.subTest(argv=argv):
                    report = self.report('unlock', *argv, '--execute', status=1)
                    self.assertEqual(report['error'], 'invalid_arguments')
            execute.assert_not_called()
        self.devices.assert_not_called()
        self.assertEqual(self.report('status', '--lang', 'en', '-s', 'TEST')['identity'], INFO)

    def test_command_groups_and_legacy_ids(self):
        for cmd, action in parser.NAMES.items():
            with self.subTest(cmd=cmd):
                self.assertEqual(parser.parse(cmd.split())[0], action)
        for grouped, legacy in [('password enable','set-password'), ('password disable','remove-password'),
                                ('password change','change-password'), ('diagnostics probe','probe')]:
            for argv in ([legacy], grouped.split(), ['-s','TEST',*grouped.split()]):
                r = self.report(*argv)
                self.assertEqual(r['action'], legacy)
                self.assertTrue(r['dry_run'])
                self.assertEqual(r['commands'], [])
        self.assertEqual(json.loads(self.run_cli('-j','status'))['action'], 'status')
        self.assertIn('Host only', self.run_cli('diagnostics','doctor'))
        self.assertEqual(self.run_cli('status','-q'), '')
        self.assertIn('version', self.report('--version'))

    def test_group_help_does_not_touch_devices(self):
        for cmd in [*parser.NAMES, 'diagnostics']:
            for lang in ['ko','en']:
                with self.subTest(cmd=cmd, lang=lang), redirect_stdout(io.StringIO()) as stream:
                    with self.assertRaises(SystemExit) as exc:
                        cli.main(['--lang',lang,*cmd.split(),'--help'])
                    self.assertEqual(exc.exception.code, 0)
                    self.assertIn('사용법' if lang == 'ko' else 'Usage', stream.getvalue())
        self.devices.assert_not_called()

    def test_mixed_models_and_interactive_selection(self):
        self.devices.return_value = [INFO, TOUCH]
        self.assertEqual(self.report('unlock', status=1, answers='1\n')['error'], 'specify_serial_from_list')
        self.assertEqual(self.stderr, '')
        self.assertIn('specify_serial_from_list', self.run_cli('unlock', status=1))
        self.assertIn('unsupported_security_profile', self.run_cli('unlock', answers='2\n', status=1))
        self.assertIn('selection_cancelled', self.run_cli('unlock', answers='q\n', status=1))
        self.assertIn('PSSD T7 Shield', self.run_cli('unlock', answers='1\n'))
        self.assertIn('PSSD T7 Touch', self.stderr)
        self.assertEqual(self.report('-d', INFO['device'], 'status')['identity'], INFO)
        self.devices.return_value = [INFO, NEW]
        self.assertEqual(self.report('unlock','-s','TEST',status=1)['error'],'ambiguous_serial_multiple_devices')

    def test_verified_number_only(self):
        self.devices.return_value = [INFO, SECOND]
        self.assertEqual(self.report('unlock','-d','1',status=1)['error'], 'stale_device_list')
        self.assertTrue(self.report('list')['numbered'])
        self.assertEqual(self.report('unlock','-d','2')['identity'], SECOND)
        self.assertNotIn('TEST',(self.home / selection.INDEX).read_text())
        self.devices.return_value.reverse()
        self.assertEqual(self.report('unlock','-d','2',status=1)['error'], 'stale_device_list')
        self.devices.return_value.reverse()
        self.gen.return_value = '43'
        self.assertEqual(self.report('status','-d','1',status=1)['error'], 'stale_device_list')
        self.report('list')
        os.utime(self.home / selection.INDEX, (1,1))
        self.assertEqual(self.report('status','-d','1',status=1)['error'], 'stale_device_list')

    def test_quiet_list_cannot_renumber_a_previous_selection(self):
        self.devices.return_value = [INFO, SECOND]
        self.assertTrue(self.report('list')['numbered'])
        self.devices.return_value = [SECOND]
        self.assertEqual(self.run_cli('list', '-q'), '')
        with patch.object(unlock, 'execute_unlock', return_value={'complete': True}) as execute:
            result = self.report('unlock', '-d', '1', '--execute', status=1)
            self.assertEqual(result['error'], 'stale_device_list')
            execute.assert_not_called()

    def test_smart_pins_the_selected_path_and_connection(self):
        moved = dict(SECOND, serials=INFO['serials'])
        for resolved in (moved, INFO):
            with self.subTest(resolved=resolved), \
                    patch.object(device, 'find_device', return_value=resolved) as resolve, \
                    patch.object(health.subprocess, 'run') as query:
                self.gen.side_effect = lambda info: '43' if resolve.called and resolved == INFO else '42'
                result = self.report('smart', '-d', INFO['device'], '--execute', status=1)
                query.assert_not_called()
                self.assertEqual(result['error'], 'device_identity_or_generation_changed')
                self.assertEqual(result['identity'], INFO)

    def test_smart_numbered_selection_with_stable_connection(self):
        self.devices.return_value = [INFO, SECOND]
        self.assertTrue(self.report('list')['numbered'])
        data = {'nvme_smart_health_information_log': {'temperature': 24, 'percentage_used': 0}}
        reply = subprocess.CompletedProcess([], 0, json.dumps(data).encode(), b'')
        with patch.object(health, 'Path', **{'return_value.is_file.return_value': True}), \
                patch.object(health.subprocess, 'run', return_value=reply) as query:
            report = self.report('smart', '-d', '2', '--execute')
            query.assert_called_once()
            self.assertEqual(query.call_args.args[0][-1], SECOND['device'])
            self.assertEqual(report['identity'], SECOND)
            self.assertEqual(report['health']['percentage_used'], 0)

    def test_selection_changes_before_dispatch(self):
        self.devices.side_effect = [[INFO, SECOND], [SECOND]]
        with patch.object(unlock, 'execute_unlock') as execute:
            self.assertIn('device_identity_or_generation_changed',
                          self.run_cli('unlock','--execute',answers='2\n',status=1))
            execute.assert_not_called()

    def test_gui_worker_uses_explicit_serial_and_preserves_protection_action(self):
        import gui_worker
        self.devices.return_value = [INFO, SECOND]
        with patch.object(security, 'execute_security_setup',
                          return_value={'complete': True, 'password_security': 'enabled'}) as setup:
            result = gui_worker.device_report('protection', 'TEST', False)
        self.assertEqual(result['action'], 'protection')
        self.assertEqual(result['password_security'], 'enabled')
        self.assertEqual(result['diagnostic']['changes_this_run'], 'none')
        self.assertEqual(setup.call_args.args[:3], ('protection', INFO, 'TEST'))
        self.assertIsInstance(setup.call_args.kwargs['host'], gui_worker.GuiHost)

    def test_worker_matches_cli_without_cli_parsing_or_io(self):
        import gui_worker
        self.devices.return_value = [SECOND, INFO]
        for response, code in (({'complete': True, 'outcome': 'locked'}, 0),
                               ({'complete': False, 'error': 'password_input_cancelled_no_auth_sent'}, 1),
                               ({'complete': False, 'error': 'authentication_rejected'}, 1)):
            with self.subTest(response=response), patch.object(unlock, 'execute_unlock', return_value=response):
                report = self.report('unlock', '--execute', '--serial=TEST', status=code)
                with patch.object(parser, 'parse', side_effect=AssertionError), \
                     patch.object(output, 'display_diagnostic', side_effect=AssertionError), \
                     redirect_stdout(io.StringIO()) as stdout:
                    self.assertEqual(gui_worker.device_report('unlock', 'TEST', False), report)
                    self.assertEqual(stdout.getvalue(), '')

    def test_worker_requires_unique_explicit_serial(self):
        import gui_worker
        for serial, devices, expected in (
            ('', [INFO], 'invalid_arguments'),
            ('   ', [INFO], 'invalid_arguments'),
            ('OTHER', [INFO], 'matching_T7_not_found'),
            ('TEST', [INFO, dict(SECOND, serials=['TEST'])], 'ambiguous_serial_multiple_devices'),
        ):
            self.devices.return_value = devices
            with self.subTest(serial=serial), patch.object(unlock, 'execute_unlock') as execute:
                result = gui_worker.device_report('status', serial, False)
                self.assertFalse(result['complete'])
                self.assertEqual(result['error'], expected)
                execute.assert_not_called()

    def test_info_and_smart(self):
        with patch.object(device,'identity',return_value=INFO), patch.object(inventory,'storage',return_value={
                'size': 2000000000000, 'usb_mbps': 10000, 'volumes': []}):
            self.assertIn('10000 Mbps',self.run_cli('info'))
            self.assertEqual(self.report('info')['storage']['volumes'],[])
        with patch.object(health,'read_health',return_value={'complete':True, 'health':{
                'temperature':0, 'data_units_written':10000000, 'percentage_used':0,
                'firmware':'TEST-FW', 'passed':False}}) as read:
            self.assertTrue(self.report('smart')['dry_run'])
            read.assert_not_called()
            text = self.run_cli('smart','--all','--execute')
            read.assert_called_once_with('TEST', False, expected=(INFO, '42'))
            self.assertIn('5.120 TB',text)
            self.assertIn('FAIL',text)
            self.assertIn('TEST-FW',text)
            self.assertIn('Data read ?',text)
            self.usage.assert_not_called()

    def test_mounted_usage_and_link_speed(self):
        usb = self.root / 'usb'
        disk = usb / 'disk'
        disk.mkdir(parents=True)
        (usb / 'idVendor').write_text('04e8')
        (usb / 'speed').write_text('10000')
        (disk / 'size').write_text('4096')
        location = self.root / 'test mount'
        location.mkdir()
        number = location.stat().st_dev
        mount = {'device_number': f'{os.major(number)}:{os.minor(number)}',
                 'device': '/dev/sdz1', 'fstype': 'test',
                 'mountpoint': str(location).replace(' ', r'\040')}
        mounts = patch.object(safety, 'mounted_volumes', return_value=[mount, mount])
        mounts.start()
        self.addCleanup(mounts.stop)
        self.usage.side_effect = PermissionError('unrelated swapfile')
        data = inventory.storage(dict(INFO, sysfs=str(disk)))
        self.assertEqual(data['size'], 4096 * 512)
        self.assertEqual(data['usb_mbps'], 10000)
        self.assertEqual(len(data['volumes']), 1)
        self.assertGreater(data['volumes'][0]['total'], 0)
        mount['device_number'] = '9999:9999'
        data = inventory.storage(dict(INFO, sysfs=str(disk)))
        self.assertNotIn('free', data['volumes'][0])

    def test_unprivileged_inventory_never_probes_swap(self):
        from t7manager.gui.inventory import inventory as gui_inventory
        disk = self.root / 'sdz'
        (disk / 'holders').mkdir(parents=True)
        (disk / 'size').write_text('4096')
        (disk / 'inflight').write_text('0 0')
        (disk / 'dev').write_text('8:0')
        (self.root / 'self').mkdir()
        (self.root / 'self/mountinfo').write_text('1 0 8:0 / /fake rw - ext4 /dev/sdz rw\n')
        (self.root / 'swaps').write_text('Filename Type Size Used Priority\n/private/swap file 1 0 0\n')
        info = dict(INFO, sysfs=str(disk), device='/dev/sdz')
        self.devices.return_value = [info]
        real_mounts = safety.mounted_volumes
        real_stat = os.stat

        def restricted_stat(path, *args, **kwargs):
            if path == '/private/swap':
                raise PermissionError('restricted swapfile')
            if path == '/fake':
                raise FileNotFoundError()
            return real_stat(path, *args, **kwargs)

        with patch.object(safety, 'mounted_volumes', side_effect=lambda d: real_mounts(d, self.root, self.root)), \
                patch.object(device, 'identity', return_value=info), patch.object(os, 'stat', restricted_stat):
            with self.assertRaises(PermissionError):
                self.full_snapshot('/dev/sdz', self.root, self.root)
            stored = self.report('info')['storage']
            self.assertEqual(gui_inventory()['candidates'][0]['storage'], stored)
            self.assertEqual(stored['size'], 4096 * 512)
            self.assertEqual(stored['volumes'], [{'device': '/dev/sdz', 'fs': 'ext4'}])
            self.usage.assert_not_called()

    def test_numbered_commands_share_one_selector(self):
        self.devices.return_value = [INFO, SECOND]
        self.assertTrue(self.report('list')['numbered'])
        with patch.object(device, 'identity', return_value=SECOND), patch.object(inventory, 'storage', return_value={}):
            for argv in (['info'], ['logs'], ['status','--protection'], ['smart'], ['password','change']):
                for flags in (['-s','SECOND'], ['-d','2'], ['-d', SECOND['device']]):
                    self.assertEqual(self.report(*argv, *flags)['identity'], SECOND)
        self.assertFalse(self.report('list','-s','SECOND')['numbered'])
        (self.home / selection.INDEX).chmod(0o644)
        self.assertEqual(self.report('smart','-d','2',status=1)['error'], 'stale_device_list')

    def test_menu_disconnect_stops_before_changes(self):
        def disconnected(*args, **kwargs):
            self.gen.return_value = '43'
            return {'complete': True, 'password_security': 'enabled'}
        with patch.object(security, 'execute_security_setup', side_effect=disconnected), \
                patch.object(password, 'execute_password_change') as change:
            result = self.run_cli('password', '--execute', answers='1\n', status=1)
            self.assertIn('device_identity_or_generation_changed', result)
            change.assert_not_called()

    def test_verbose_logs_show_saved_health_without_a_new_read(self):
        report = {'identity': INFO, 'action': 'smart', 'complete': True,
                  'health': {'passed': False, 'temperature': 27, 'raw': 'EXCLUDED'}}
        records.operation_checkpoint(records.state_for_identity(INFO), report)
        entry = self.report('logs', '--last', '1')['entries'][0]
        self.assertEqual(entry['health'], {'passed': False, 'temperature': 27})
        text = self.run_cli('logs', '-v')
        self.assertIn('SMART: FAIL', text)
        self.assertIn('27 °C', text)

    def test_logs_across_days(self):
        for day in (1, 2, 3):
            records.operation_checkpoint(records.state_for_identity(INFO), {
                'started_at':f'2026-12-0{day}T12:00:00+00:00','identity':INFO,
                'complete':True,'action':'status','commands':[]})
        r = self.report('logs','--last','2')
        self.assertEqual([e['started_at'][9] for e in r['entries']], ['3','2'])
        self.assertEqual(len(self.report('logs')['entries']),1)
        self.assertEqual(len(self.report('logs','--date',r['dates'][-1])['entries']),1)
        self.assertEqual(self.report('logs','--date','bad',status=1)['error'],'invalid_log_date')

    def test_menu_per_mode_and_cancellation(self):
        for snapshot, choice, target in [(DISABLED,'1','set-password'),(UNLOCKED,'2','remove-password')]:
            host = SetupHost('protection')
            host.snapshot = snapshot
            calls = []
            real = security.execute_security_setup
            def simulate(action, info, serial, out, state):
                calls.append(action)
                return real(action, info, serial, out, state, host if action=='protection' else SetupHost(action))
            with patch.object(security, 'execute_security_setup', side_effect=simulate):
                self.run_cli('password','--execute',answers=choice+'\ny\n')
            self.assertEqual(calls, ['protection',target])
        with patch.object(security, 'execute_security_setup') as setup:
            cancelled = self.report('password','disable','--execute',answers='n\n',status=1)
            self.assertEqual(cancelled['diagnostic']['changes_this_run'], 'none')
            setup.assert_not_called()
            setup.return_value={'complete':True,'before':{'locked':True},'commands':[]}
            self.assertIn('protection_not_verified', self.run_cli('password','--execute',answers='1\n',status=1))
            setup.assert_called_once()
        with patch.object(security, 'execute_security_setup',
                          return_value={'complete':True,'password_security':'enabled'}), \
             patch.object(password, 'execute_password_change',return_value={'complete':True}) as change:
            self.run_cli('password','--execute',answers='1\n')
            change.assert_called_once()

    def test_relink_and_unmount_evidence(self):
        for fail in (True,False):
            r = unlock.execute_unlock(INFO,'TEST','unlock',None,self.root/'state',FakeHost(waitfail=fail))
            log = json.loads(Path(r['log_path']).read_text())
            self.assertFalse(log['after_unlock']['locked'])
            with redirect_stdout(io.StringIO()) as out:
                output.display_diagnostic(r,False)
            if fail:
                self.assertIn('현재 잠금 상태: 확인 불가', out.getvalue())
                self.assertNotIn('잠금 상태: 잠김', out.getvalue())
            else:
                self.assertIn('/dev/sdy1',out.getvalue())
                self.assertEqual(log['identity_after']['device'],'/dev/sdy')
        self.usage.return_value = MountedHost().usage('/dev/sdz')
        self.assertIn('/dev/sdz1', self.run_cli('unlock'))
