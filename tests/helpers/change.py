"""Synthetic change fixtures shared by offline tests."""
from t7manager.core import protocol
import subprocess
from tests.helpers.device import FakeHost, START, UNLOCKED


class ChangeHost(FakeHost):
    def __init__(self, stop=None, mode="interrupt"):
        super().__init__()
        self.stop = stop
        self.mode = mode

    def change_password_inputs(self):
        return b"OldTest9", b"NewTest9"

    def run(self, cmd, **kwargs):
        i = len(self.calls)
        self.calls.append((cmd, kwargs))
        if i == self.stop:
            if self.mode == "interrupt":
                raise KeyboardInterrupt
            if self.mode == "timeout":
                raise subprocess.TimeoutExpired(cmd, 45, output=b"NewTest9")
            return subprocess.CompletedProcess(cmd, 2, b"NewTest9", b"OldTest9")
        raw = b""
        if i in (0, 1, 18):
            raw = UNLOCKED
        elif i in (3, 15):
            raw = START.ljust(2048, b"\0")
        elif i in (5, 11):
            raw = protocol.frame(b"\xfb\0" if i == 5 else b"\xfc\0", 4100, 291, 1).ljust(
                2048, b"\0"
            )
        elif i in (7, 9):
            raw = protocol.frame(b"\xf0\xf1\xf9" + protocol.TAIL, 4100, 291, 1).ljust(2048, b"\0")
        elif i in (13, 17):
            raw = protocol.frame(b"\xfa", 4100, 291, 1).ljust(2048, b"\0")
        return subprocess.CompletedProcess(cmd, 0, raw, b"")
