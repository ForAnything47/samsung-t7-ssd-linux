from t7manager.core import protocol
from t7manager.operations import probe as probe_ops
import json
from pathlib import Path
import tempfile
import unittest

from tests.helpers.device import INFO

from tests.helpers.probe import ProbeHost, SECRET


class Tests(unittest.TestCase):
    def test_success_no_credential_persisted(self):
        with tempfile.TemporaryDirectory() as tmp:
            state=Path(tmp);host=ProbeHost()
            result=probe_ops.probe_default_credential(INFO,'TEST',state/'report',state,host)
            self.assertTrue(result['complete'],result)
            self.assertFalse((state/'pending.json').exists())
            self.assertNotIn(SECRET.decode(),json.dumps(result))
            self.assertNotIn(SECRET,(state/'report/result.json').read_bytes())
            self.assertEqual([p.name for p in (state/'report').iterdir()],['result.json'])
    def test_timeout_each_transfer(self):
        for index in range(8):
            with self.subTest(index=index),tempfile.TemporaryDirectory() as tmp:
                state=Path(tmp);host=ProbeHost(index)
                result=probe_ops.probe_default_credential(INFO,'TEST',None,state,host)
                self.assertFalse(result['complete'])
                self.assertEqual(len(host.calls),index+1)
                self.assertNotIn(SECRET.decode(),json.dumps(result))
                self.assertFalse((state/'pending.json').exists())
                self.assertTrue(list((state/'logs').glob('*.json')))
    def test_wrong_column_not_accepted(self):
        response=protocol.Response(4100,291,1,'method',0,(('control',240),('control',240),('control',242),4,SECRET,('control',243),('control',241),('control',241),('control',249)))
        result=protocol.default_credential_structure(response)
        self.assertFalse(result['expected_column_structure'])
        self.assertNotIn(SECRET.decode(),json.dumps(result))
