"""Synthetic stateful SSD and fault injection; never accesses a real device."""
from t7manager.core import protocol

import subprocess

from tests.helpers.device import FakeHost, START, UNLOCKED

DEFAULT = bytes(range(32))
PASSWORD = b"SetTestOnly9"
DISABLED = bytearray(UNLOCKED)
DISABLED[68] &= ~(4 | 16 | 32)
DISABLED = bytes(DISABLED)


class SetupHost(FakeHost):
    def __init__(self, action, fault=None, mode=None):
        super().__init__()
        self.action = action
        self.fault, self.mode = fault, mode
        self.snapshot = UNLOCKED if action == "remove-password" else DISABLED
        self.payload = None
        self.committed = False

    def password(self):
        return PASSWORD

    def new_security_password(self):
        return PASSWORD

    def run(self, cmd, **kwargs):
        index = len(self.calls)
        self.calls.append((cmd, kwargs))
        if index == self.fault:
            if self.mode == "interrupt":
                raise KeyboardInterrupt
            if self.mode == "timeout":
                raise subprocess.TimeoutExpired(
                    cmd, 45, output=DEFAULT, stderr=PASSWORD
                )
            if self.mode == "failed":
                return subprocess.CompletedProcess(cmd, 2, DEFAULT, PASSWORD)
            return subprocess.CompletedProcess(cmd, 0, b"bad", PASSWORD)
        raw = b""
        payload = kwargs["input"]
        if payload:
            self.payload = payload[56:]
        elif "--request=4096" in cmd:
            raw = self.snapshot
        else:
            payload = self.payload
            if bytes.fromhex("000000000000ff02") in payload:
                raw = START
            elif payload.startswith(b"\xf8\xa8" + bytes.fromhex("0000000b00008402")):
                raw = protocol.frame(
                    b"\xf0\xf0\xf2\x03"
                    + protocol.byte_atom(DEFAULT)
                    + b"\xf3\xf1\xf1\xf9"
                    + protocol.TAIL,
                    4100,
                    291,
                    1,
                )
            elif (
                payload.startswith(b"\xf8\xa8" + bytes.fromhex("0000100100000000"))
                and bytes.fromhex("0000000600000016") in payload
            ):
                data = bytearray(144)
                data[2] = 3 if self.snapshot == UNLOCKED else 2
                raw = protocol.frame(
                    b"\xf0" + protocol.byte_atom(bytes(data)) + b"\xf1\xf9" + protocol.TAIL,
                    4100,
                    291,
                    1,
                )
            elif payload[0] in (251, 252):
                raw = protocol.frame(payload[:2], 4100, 291, 1)
                if payload[0] == 252:
                    self.committed = True
                    self.snapshot = (
                        DISABLED if self.action == "remove-password" else UNLOCKED
                    )
            elif payload[0] == 250:
                raw = protocol.frame(b"\xfa", 4100, 291, 1)
            else:
                raw = protocol.frame(b"\xf0\xf1\xf9" + protocol.TAIL, 4100, 291, 1)
            raw = raw.ljust(2048, b"\0")
        return subprocess.CompletedProcess(cmd, 0, raw, b"")
