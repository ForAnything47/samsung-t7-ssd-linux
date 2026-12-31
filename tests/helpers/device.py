"""Synthetic device fixtures shared by offline tests."""
from contextlib import nullcontext
from pathlib import Path
import subprocess

from t7manager.errors import Stop
from t7manager.core.protocol import frame
from t7manager.core.protocol import byte_atom
from t7manager.core.protocol import uint


SECRET = b'FakeOnly!9'
INFO = {'device': '/dev/sdz', 'serials': ['TEST'], 'sysfs': 'old', 'model': 'PSSD T7 Shield'}
NEW = {**INFO, 'device': '/dev/sdy', 'sysfs': 'new'}
LOCKED = (Path(__file__).resolve().parents[1] / 'fixtures/discovery-locked.bin').read_bytes()
UNLOCKED = bytearray(LOCKED)
UNLOCKED[68] = (UNLOCKED[68] | 32) & ~4
UNLOCKED = bytes(UNLOCKED)
START = frame(b'\xf8' + byte_atom(bytes.fromhex('00000000000000ff')) + byte_atom(bytes.fromhex('000000000000ff03')) + b'\xf0' + uint(1) + uint(291) + b'\xf1\xf9\xf0\x00\x00\x00\xf1', 4100)

class FakeHost:

    def __init__(self, fail=None, bad=None, timeout=None, reject=None, unlocked=False, changed=None, waitfail=False, busy=None):
        self.calls = []
        self.password_calls = 0
        self.reenumerated = False
        self.fail = fail
        self.bad = bad
        self.timeout = timeout
        self.reject = reject
        self.unlocked = unlocked
        self.changed = changed
        self.waitfail = waitfail
        self.busy = busy

    def usage(self, device):
        return {'idle': True, 'mounts': [], 'holders': [], 'swaps': [], 'inflight': 0}

    def identify(self, device):
        return NEW if self.reenumerated else INFO

    def gen(self, info):
        return '999' if len(self.calls) == self.changed else '2' if self.reenumerated else '1'

    def idle(self, device):
        if len(self.calls) == self.busy:
            raise Stop('device_in_use')

    def claim(self, device):
        return nullcontext()

    def password(self):
        self.password_calls += 1
        return SECRET

    def partitions(self, info):
        return [{'device': info['device'] + '1', 'size_bytes': 2000000000000}]

    def wait(self, *args):
        if self.waitfail:
            raise Stop('no_new_generation')
        self.reenumerated = True
        return (NEW, '2')

    def run(self, cmd, **kwargs):
        i = len(self.calls)
        self.calls.append((cmd, kwargs))
        if i == self.timeout:
            raise subprocess.TimeoutExpired(cmd, 45, output=SECRET, stderr=SECRET)
        if i == self.fail:
            return subprocess.CompletedProcess(cmd, 2, SECRET, SECRET)
        raw = b''
        if i in (0, 1, 8):
            raw = UNLOCKED if self.unlocked else LOCKED
        if i in (25, 27):
            raw = UNLOCKED
        if i in (3, 10):
            raw = START
        if i == 5:
            raw = frame(b'\xf0' + byte_atom(bytes(144)) + b'\xf1\xf9\xf0\x00\x00\x00\xf1', 4100, 291, 1)
        if i in (7, 24):
            raw = frame(b'\xfa', 4100, 291, 1)
        if i in (12, 22):
            raw = frame(bytes([251 if i == 12 else 252, 1 if i == self.reject else 0]), 4100, 291, 1)
        if i in (14, 16, 18, 20):
            raw = frame(b'\xf0\xf1\xf9\xf0' + bytes([1 if i == self.reject else 0]) + b'\x00\x00\xf1', 4100, 291, 1)
        if i == 10 and i == self.reject:
            raw = frame(b'\xf0\x01\x00\x00\xf1', 4100)
        if i == self.bad:
            raw = SECRET
        return subprocess.CompletedProcess(cmd, 0, raw, SECRET)

MOUNT = {'device': '/dev/sdz1', 'device_number': '8:1', 'mountpoint': '/media/T7', 'root': '/', 'fstype': 'vfat', 'partition': True, 'size_bytes': 34537472}

class MountedHost(FakeHost):
    def __init__(self, mode='ok'):
        super().__init__()
        self.mode = mode
        self.mounted = True
        self.events = []

    def usage(self, device):
        mount = dict(MOUNT)
        if self.mode == 'data':
            mount.update(fstype='exfat', size_bytes=2000000000000)
        if self.mode == 'changed' and self.events:
            mount['device'] = '/dev/sdz2'
        return {'idle': not self.mounted, 'mounts': [mount] if self.mounted else [], 'holders': [], 'swaps': ['/dev/sdz1'] if self.mode == 'swap' else [], 'inflight': 0}

    def idle(self, device):
        if self.mounted:
            raise Stop('still_mounted')
        return super().idle(device)

    def claim(self, device):
        if self.mounted:
            raise Stop('exclusive_busy')
        return nullcontext()

    def run(self, cmd, **kwargs):
        if cmd[0] == 'udisksctl':
            self.events.append('unmount')
            assert '--force' not in cmd and '--block-device' in cmd and ('/dev/sdz1' in cmd)
            if self.mode == 'timeout':
                raise subprocess.TimeoutExpired(cmd, 30)
            if self.mode == 'busy':
                return subprocess.CompletedProcess(cmd, 1, b'', b'busy')
            if self.mode != 'remount':
                self.mounted = False
            return subprocess.CompletedProcess(cmd, 0, b'', b'')
        if self.mounted:
            self.events.append('discovery')
            return subprocess.CompletedProcess(cmd, 0, UNLOCKED if self.mode == 'unlocked' else b'bad' if self.mode == 'malformed' else LOCKED, b'')
        return super().run(cmd, **kwargs)
