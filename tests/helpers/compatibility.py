"""Synthetic compatibility fixtures shared by offline tests."""
from contextlib import nullcontext
from pathlib import Path
import subprocess

from t7manager.errors import Stop


INFO = {'device': '/dev/sdz', 'model': 'PSSD T7 Touch', 'serials': ['TEST'], 'sysfs': 'fake'}
RAW = (Path(__file__).resolve().parents[1] / 'fixtures/discovery-locked.bin').read_bytes()

class Host:

    def __init__(self, fail=None, timeout=None, short=None, changed=False, busy=False, raw=RAW):
        self.calls = []
        self.fail = fail
        self.timeout = timeout
        self.short = short
        self.changed = changed
        self.busy = busy
        self.raw = raw

    def identify(self, device):
        return INFO

    def gen(self, info):
        return '2' if self.changed and self.calls else '1'

    def idle(self, device):
        if self.busy:
            raise Stop('busy')

    def claim(self, device):
        return nullcontext()

    def run(self, cmd, **kwargs):
        i = len(self.calls)
        self.calls.append(cmd)
        if i == self.timeout:
            raise subprocess.TimeoutExpired(cmd, 45)
        raw = bytes(36) if i == 0 else self.raw
        if i == self.short:
            raw = raw[:-1]
        return subprocess.CompletedProcess(cmd, 1 if i == self.fail else 0, raw, b'SCSI Status: Good')
