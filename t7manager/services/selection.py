"""Select an attached device without prompting or consulting saved paths."""
import hashlib
import json

from t7manager import errors
from t7manager.core import device


def signature(devices):
    # Includes diskseq even if a replug reuses both the device name and serial.
    rows = [(d, device.generation(d)) for d in devices]
    return hashlib.sha256(json.dumps(rows, sort_keys=True).encode()).hexdigest()


def recheck(stamp):
    if stamp and signature(device.list_devices(family=True)) != stamp:
        raise errors.Stop('device_identity_or_generation_changed')


def select(report, serial, *, pick=None):
    """Resolve a unique serial. Only CLI callers can supply a fallback picker."""
    if serial is not None and not serial.strip():
        raise errors.Stop('invalid_arguments')
    if serial is None and pick is None:
        raise errors.Stop('invalid_arguments')
    devices = device.list_devices(family=True)
    if serial is not None:
        selected = [d for d in devices if serial in d['serials']]
        stamp = None
        if len(selected) > 1:
            raise errors.Stop('ambiguous_serial_multiple_devices')
    else:
        selected, stamp = pick(devices)
    if len(selected) != 1:
        report['candidates'] = devices
        raise errors.Stop('specify_serial_from_list' if selected else 'matching_T7_not_found')
    info = selected[0]
    if not info['serials']:
        raise errors.Stop('device_serial_unavailable')
    serial = serial or info['serials'][0]
    if sum(serial in d['serials'] for d in devices) != 1:
        raise errors.Stop('ambiguous_serial_multiple_devices')
    recheck(stamp)
    return info, stamp
