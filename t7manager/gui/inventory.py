"""Unprivileged GUI inventory. Only sysfs and mounted filesystem statistics."""
import json
from pathlib import Path
import sys

if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from t7manager.core import device
from t7manager.core.inventory import storage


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
