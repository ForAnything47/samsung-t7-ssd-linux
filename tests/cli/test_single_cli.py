"""CLI entry point and relocatable source distribution contract."""
import ast
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from t7manager.cli import main as cli

ROOT = Path(__file__).resolve().parents[2]


class Tests(unittest.TestCase):
    def test_distribution_runs_from_unrelated_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            installed = Path(tmp) / 'application'
            installed.mkdir()
            shutil.copyfile(ROOT / 't7.py', installed / 't7.py')
            shutil.copytree(ROOT / 't7manager', installed / 't7manager',
                            ignore=shutil.ignore_patterns('__pycache__'))
            result = subprocess.run(
                [sys.executable, '-B', '-I', str(installed / 't7.py'), '--lang', 'en', '--help'],
                cwd=tmp, capture_output=True, text=True, check=True,
            )
            self.assertIn('one hidden SSD password entry', result.stdout)
            self.assertIn('an explicit COMMAND and --execute', result.stdout)
            self.assertEqual(sorted(p.name for p in installed.iterdir()), ['t7.py', 't7manager'])
            # Module relocation must not relocate or create safety records.
            check = 'from t7manager.paths import BASE; print(BASE)'
            result = subprocess.run([sys.executable, '-B', '-c', check], cwd=installed,
                                    capture_output=True, text=True, check=True)
            self.assertEqual(result.stdout.strip(), str(installed))
            self.assertFalse((installed / 'state').exists())

    def test_core_imports_have_no_runtime_side_effects(self):
        # A fresh interpreter catches import-time work hidden by cached modules.
        script = """
import importlib
import pkgutil
import sys
from unittest.mock import patch
import t7manager
with patch('subprocess.run', side_effect=AssertionError('unexpected command')), \
     patch('subprocess.Popen', side_effect=AssertionError('unexpected process')), \
     patch('getpass.getpass', side_effect=AssertionError('unexpected prompt')), \
     patch('pathlib.Path.mkdir', side_effect=AssertionError('unexpected directory')), \
     patch('pathlib.Path.write_text', side_effect=AssertionError('unexpected write')):
    def check_package(package):
        for module in pkgutil.iter_modules(package.__path__, package.__name__ + '.'):
            if module.name == 't7manager.gui':
                continue  # Qt is an optional dependency.
            loaded = importlib.import_module(module.name)
            if module.ispkg:
                check_package(loaded)
    check_package(t7manager)
    import gui_worker
    import t7manager.gui.inventory
    assert 't7manager.gui.live' not in sys.modules
assert not any(name.startswith('PySide6') for name in sys.modules)
"""
        subprocess.run([sys.executable, '-B', '-c', script], cwd=ROOT,
                       capture_output=True, text=True, check=True)

    def test_worker_isolated_help_from_unrelated_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            installed = Path(tmp) / 'application'
            installed.mkdir()
            shutil.copyfile(ROOT / 'gui_worker.py', installed / 'gui_worker.py')
            shutil.copytree(ROOT / 't7manager', installed / 't7manager',
                            ignore=shutil.ignore_patterns('__pycache__'))
            result = subprocess.run(
                [sys.executable, '-B', '-I', str(installed / 'gui_worker.py'), '--help'],
                cwd=tmp, capture_output=True, text=True, check=True,
            )
            self.assertIn('--serial', result.stdout)
            self.assertFalse((installed / 'state').exists())

    def test_relocated_inventory_uses_colocated_core(self):
        # Run the inventory launcher in isolated mode with a stub enumerator.
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder) / 'app'
            package = root / 't7manager'
            shutil.copytree(ROOT / 't7manager', package,
                            ignore=shutil.ignore_patterns('__pycache__'))
            (package / 'core/device.py').write_text(
                'def list_devices(*, family): return []\n')
            script = package / 'gui/inventory.py'
            result = subprocess.run([sys.executable, '-B', '-I', script],
                                    cwd=folder, capture_output=True, text=True, check=True)
            self.assertEqual(json.loads(result.stdout), {
                'action': 'list', 'complete': True, 'candidates': [], 'device_commands_sent': False})
            self.assertFalse((root / 'state').exists())

    def test_relock_is_unavailable(self):
        with patch.object(cli, 'diagnostic_cli') as diagnostic, patch('builtins.print'):
            for action in ('lock', 'relock'):
                self.assertEqual(cli.main([action, '--execute']), 1)
            diagnostic.assert_not_called()
        names = set()
        for path in (ROOT / 't7manager').rglob('*.py'):
            names.update(n.name for n in ast.walk(ast.parse(path.read_text()))
                         if isinstance(n, (ast.FunctionDef, ast.ClassDef)))
        self.assertTrue({'execute_relock', 'relock_payloads', 'OfflineRelock'}.isdisjoint(names))

    def test_dispatch(self):
        with patch.object(cli, 'diagnostic_cli', return_value=0) as diagnostic, patch.object(cli, 'list_cli', return_value=0) as listing:
            with patch('builtins.print') as printer:
                cli.main([])
                printer.assert_called()
            listing.assert_called_once()
            diagnostic.assert_not_called()
            cli.main(['status', '--execute'])
            self.assertEqual(diagnostic.call_args.args[0], 'status')
            self.assertTrue(diagnostic.call_args.args[1].execute)
            cli.main(['probe', '--serial', 'TEST'])
            self.assertEqual(diagnostic.call_args.args[0], 'probe')
            self.assertEqual(diagnostic.call_args.args[1].serial, 'TEST')
            cli.main(['list'])
            self.assertEqual(listing.call_count, 2)
