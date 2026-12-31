"""Unprivileged GUI inventory. Only sysfs and mounted filesystem statistics."""
import json
import os
from pathlib import Path
import re
import sys

if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from t7manager import device, safety


def storage(info):
    node = Path(info['sysfs'])
    result = {'size': int((node / 'size').read_text()) * 512}
    for parent in node.parents:
        if (parent / 'idVendor').exists():
            try:
                result['usb_mbps'] = int((parent / 'speed').read_text())
            except (OSError, ValueError):
                pass
            break
    mounts = safety.usage_snapshot(info['device'])['mounts']
    volumes = {}
    for mount in mounts:
        key = mount['device_number']
        if key in volumes:
            continue
        volume = volumes[key] = {'device': mount['device'], 'fs': mount['fstype']}
        path = re.sub(r'\\([0-7]{3})', lambda m: chr(int(m[1], 8)), mount['mountpoint'])
        try:
            number = os.stat(path).st_dev
            if f'{os.major(number)}:{os.minor(number)}' != key:
                continue
            stat = os.statvfs(path)
            volume.update(total=stat.f_blocks * stat.f_frsize,
                          used=(stat.f_blocks - stat.f_bfree) * stat.f_frsize,
                          free=stat.f_bavail * stat.f_frsize)
        except OSError:
            continue
    result['volumes'] = list(volumes.values())
    return result


def inventory():
    candidates = []
    for info in device.list_devices(family=True):
        try:
            seq = device.generation(info)
            extra = storage(info)
            if device.identity(info['device'], family=True) != info or device.generation(info) != seq:
                continue
        except FileNotFoundError:
            continue
        except (OSError, ValueError):
            extra = {}
        candidates.append(dict(info, storage=extra))
    return dict(action='list', complete=True, candidates=candidates, device_commands_sent=False)


if __name__ == '__main__':
    print(json.dumps(inventory()))
