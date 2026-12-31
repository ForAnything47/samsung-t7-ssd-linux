"""Synthetic smartctl results. Never open a block device."""
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from t7manager import errors
from t7manager.core import health


class HealthTests(unittest.TestCase):
    def test_partial_log_does_not_invent_healthy_values(self):
        data = {'nvme_smart_health_information_log': {
            'percentage_used': False, 'temperature': 0, 'host_reads': '0', 'media_errors': -1}}
        self.assertEqual(health.parse_health(data), {'temperature': 0})
        with self.assertRaises(errors.Stop):
            health.parse_health({})
        with self.assertRaises(errors.Stop):
            health.parse_health({'nvme_smart_health_information_log': {}})

    def query(self, code=0, seq=('1', '1', '1')):
        info = {'model': 'PSSD T7 Shield', 'device': '/dev/fake', 'serials': ['DEMO']}
        data = {'serial_number': 'NOT-FOR-EXPORT', 'nvme_smart_health_information_log': {
            'temperature': 20, 'percentage_used': 0, 'critical_warning': 0}}
        with tempfile.TemporaryDirectory() as tmp, \
                patch.object(health.device, 'find_device', return_value=info), \
                patch.object(health.device, 'generation', side_effect=seq), \
                patch.object(health.records, 'state_for_identity', return_value=Path(tmp)), \
                patch.object(health.safety, 'local_output'), \
                patch.object(health, 'Path', **{'return_value.is_file.return_value': True}), \
                patch.object(health.subprocess, 'run', return_value=subprocess.CompletedProcess(
                    [], code, json.dumps(data).encode(), b'')) as run:
            result = health.read_health('DEMO', False)
            self.assertEqual(run.call_count, 1)
            self.assertEqual(run.call_args.args[0], ['/usr/bin/smartctl', '-i', '-H', '-A', '-j', '/dev/fake'])
            self.assertNotIn('NOT-FOR-EXPORT', str(result))
            saved = health.records.read_operation_logs(info)['entries'][0]
            self.assertEqual(saved.get('health'), result.get('health'))
            self.assertNotIn('NOT-FOR-EXPORT', str(saved))
            return result

    def test_failure_bits_and_generation_change(self):
        self.assertEqual(self.query()['health']['percentage_used'], 0)
        self.assertFalse(self.query(8)['health']['passed'])
        self.assertNotIn('health', self.query(2))
        self.assertNotIn('health', self.query(seq=('1', '1', '2')))
