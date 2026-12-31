from t7manager import errors
from t7manager.core import protocol
from t7manager.storage import records
from t7manager.operations import password as password_ops
import json
import tempfile
from pathlib import Path
import unittest
from tests.helpers.device import INFO


from tests.helpers.change import ChangeHost


class Tests(unittest.TestCase):
    def test_success_no_secret_in_result(self):
        with tempfile.TemporaryDirectory() as tmp:
            state = Path(tmp)
            h = ChangeHost()
            r = password_ops.execute_password_change(INFO, "TEST", None, state, h)
            self.assertTrue(r["complete"], r)
            self.assertTrue(r["new_password_verified"])
            self.assertFalse((state / "pending.json").exists())
            self.assertNotIn("NewTest9", json.dumps(r))
            self.assertNotIn("OldTest9", json.dumps(r))
            self.assertEqual(len(h.calls), 19)

    def test_interrupt_timeout_failure_at_every_transfer(self):
        for mode in ("interrupt", "timeout", "failed"):
            for index in range(19):
                with self.subTest(
                    mode=mode, index=index
                ), tempfile.TemporaryDirectory() as tmp:
                    state = Path(tmp)
                    h = ChangeHost(index, mode)
                    r = password_ops.execute_password_change(INFO, "TEST", None, state, h)
                    self.assertFalse(r["complete"])
                    self.assertEqual(len(h.calls), index + 1)
                    self.assertFalse((state / "pending.json").exists())
                    self.assertTrue(list((state / "logs").glob("*.json")))
                    self.assertNotIn("NewTest9", json.dumps(r))

    def test_input_cancel_and_existing_pending(self):
        with tempfile.TemporaryDirectory() as tmp:
            state = Path(tmp)
            h = ChangeHost()

            def cancel():
                raise KeyboardInterrupt

            h.change_password_inputs = cancel
            r = password_ops.execute_password_change(INFO, "TEST", None, state, h)
            self.assertEqual(r["error"], "interrupted")
            self.assertFalse((state / "pending.json").exists())
            (state / "pending.json").write_text("{}")
            h = ChangeHost()
            r = password_ops.execute_password_change(INFO, "TEST", None, state, h)
            self.assertTrue(r["complete"], r)
            self.assertEqual(len(h.calls), 19)
            self.assertEqual((state / "pending.json").read_text(), "{}")

    def test_packet_targets_and_value(self):
        for target, suffix in ((19, "01"), (20, "02")):
            p = protocol.password_pin_set(target, b"NewTest9")
            self.assertTrue(
                p.startswith(b"\xf8\xa8" + bytes.fromhex("0000000b000100" + suffix))
            )
            self.assertEqual(p.count(b"NewTest9"), 1)
            self.assertTrue(p.endswith(b"\xf3\xf1\xf3\xf1\xf9" + protocol.TAIL))

    def test_final_report_failure_preserves_device_outcome(self):
        from unittest.mock import patch

        original_save = records.save

        def save(path, value):
            if path.name == "result.json" and value.get("complete"):
                raise OSError("simulated disk full")
            return original_save(path, value)

        with tempfile.TemporaryDirectory() as tmp, patch.object(
            records, "save", side_effect=save
        ):
            state = Path(tmp)
            result = password_ops.execute_password_change(
                INFO, "TEST", state / "report", state, ChangeHost()
            )
            self.assertTrue(result["complete"])
            self.assertTrue(result["commit_confirmed"])
            self.assertEqual(result["result_save_error"], "result_checkpoint_failed")
            self.assertFalse((state / "pending.json").exists())

    def test_explicit_authority_builder_matches_validated_admin1(self):
        credential = b"TestOnly9"
        self.assertEqual(
            protocol.password_authentication_payload(credential, 6),
            protocol.start_session(credential),
        )
        with self.assertRaises(errors.Stop):
            protocol.password_authentication_payload(credential, 8)
