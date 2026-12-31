"""Synthetic probe fixtures shared by offline tests."""
from t7manager.core import protocol
import subprocess

from tests.helpers.device import FakeHost, START, LOCKED

SECRET = b'SyntheticDefaultOnly9'

class ProbeHost(FakeHost):

    def __init__(self, stop=None):
        super().__init__()
        self.stop = stop

    def run(self, cmd, **kwargs):
        index = len(self.calls)
        self.calls.append((cmd, kwargs))
        if index == self.stop:
            raise subprocess.TimeoutExpired(cmd, 45, output=SECRET, stderr=SECRET)
        raw = b''
        if index in (0, 7):
            raw = LOCKED
        elif index == 2:
            raw = START.ljust(2048, b'\x00')
        elif index == 4:
            raw = protocol.frame(b'\xf0\xf0\xf2\x03' + protocol.byte_atom(SECRET) + b'\xf3\xf1\xf1\xf9' + protocol.TAIL, 4100, 291, 1).ljust(2048, b'\x00')
        elif index == 6:
            raw = protocol.frame(b'\xfa', 4100, 291, 1).ljust(2048, b'\x00')
        return subprocess.CompletedProcess(cmd, 0, raw, b'')
