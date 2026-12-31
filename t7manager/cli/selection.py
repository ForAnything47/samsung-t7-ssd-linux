"""Host-only selection. Never use stored paths or serials to open an SSD."""
import hashlib
import json
import os
from pathlib import Path
import secrets
import stat
import sys
import time

from t7manager import device, errors
from . import i18n


RUNTIME = Path('/run/user')
INDEX = 'samsung-t7-ssd-linux.list'
MAX_AGE = 300


def capacity(info):
    try:
        return int((Path(info['sysfs']) / 'size').read_text()) * 512
    except (OSError, ValueError, KeyError):
        return None


def describe(info, size):
    capacity_text = f'{size / 1e9:.0f} GB' if size else '?'
    return f"{info['model']}  {info['device']}  {capacity_text}  {', '.join(info['serials'])}"


def signature(devices):
    # Includes diskseq even if a replug reuses both the device name and serial.
    rows = [(d, device.generation(d)) for d in devices]
    return hashlib.sha256(json.dumps(rows, sort_keys=True).encode()).hexdigest()


def runtime_uid():
    if os.getuid() == 0 and os.environ.get('SUDO_UID'):
        return int(os.environ['SUDO_UID'])
    return os.getuid()


def remember(devices):
    """Cache only a fingerprint in the listing user's private login runtime."""
    try:
        uid = runtime_uid()
        if uid != os.getuid():
            return False  # sudo only consumes the ordinary user's list
        stamp = signature(devices)
        directory = RUNTIME / str(uid)
        meta = directory.lstat()
        if not stat.S_ISDIR(meta.st_mode) or meta.st_uid != uid or meta.st_mode & 0o077:
            return False
        temp = directory / (INDEX + '.' + secrets.token_hex(8))
        with os.fdopen(os.open(temp, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), 'w') as f:
            f.write(stamp)
        os.replace(temp, directory / INDEX)
        return True
    except (OSError, KeyError, ValueError):
        return False


def verify_number(stamp):
    try:
        uid = runtime_uid()
        folder = os.open(RUNTIME / str(uid), os.O_DIRECTORY | os.O_NOFOLLOW | os.O_RDONLY)
        try:
            meta = os.fstat(folder)
            if meta.st_uid != uid or meta.st_mode & 0o077:
                raise errors.Stop('stale_device_list')
            fd = os.open(INDEX, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW, dir_fd=folder)
            try:
                st = os.fstat(fd)
                if (stat.S_ISREG(st.st_mode) and st.st_uid == uid and st.st_nlink == 1
                        and not st.st_mode & 0o077 and 0 <= time.time() - st.st_mtime <= MAX_AGE
                        and os.read(fd, 65) == stamp.encode()):
                    return
            finally:
                os.close(fd)
        finally:
            os.close(folder)
    except (OSError, ValueError):
        pass
    raise errors.Stop('stale_device_list')


def choose(prompt, count):
    print(prompt, file=sys.stderr, end='', flush=True)
    answer = sys.stdin.readline().strip()
    if answer.lower() in ('', 'q'):
        raise errors.Stop('selection_cancelled')
    if answer not in [str(i) for i in range(1, count + 1)]:
        raise errors.Stop('invalid_selection')
    return int(answer) - 1


def select(args, report):
    devices = device.list_devices(family=True)
    selected = devices
    stamp = None
    if args.serial:
        selected = [d for d in devices if args.serial in d['serials']]
    elif args.device and not args.device.isdecimal():
        selected = [d for d in devices if d['device'] == args.device]
    elif args.device:
        stamp = signature(devices)
        verify_number(stamp)
        index = int(args.device) - 1
        selected = devices[index:index + 1]
    elif len(devices) > 1 and not args.json and sys.stdin.isatty():
        stamp = signature(devices)
        for i, candidate in enumerate(devices, 1):
            print(f'{i}. {describe(candidate, capacity(candidate))}', file=sys.stderr)
        idx = choose(i18n.tr('장치 선택 (q 취소): '), len(devices))
        selected = [devices[idx]]
    if args.serial and len(selected) > 1:
        raise errors.Stop('ambiguous_serial_multiple_devices')
    if len(selected) != 1:
        report['candidates'] = devices
        raise errors.Stop('specify_serial_from_list' if selected else 'matching_T7_not_found')
    info = selected[0]
    if not info['serials']:
        raise errors.Stop('device_serial_unavailable')
    serial = args.serial or info['serials'][0]
    if sum(serial in d['serials'] for d in devices) != 1:
        raise errors.Stop('ambiguous_serial_multiple_devices')
    if args.device and stamp is None:
        stamp = signature(devices)
    if stamp:
        recheck(stamp)
    return info, stamp


def recheck(stamp):
    if stamp and signature(device.list_devices(family=True)) != stamp:
        raise errors.Stop('device_identity_or_generation_changed')
