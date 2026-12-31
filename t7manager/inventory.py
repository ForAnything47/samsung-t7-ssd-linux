"""Host-only storage details, shared with the dashboard inventory format."""
import os
from pathlib import Path
import re

from . import safety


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
    mounts = safety.mounted_volumes(info['device'])
    volumes = {}
    for mount in mounts:
        key = mount['device_number']
        if key in volumes and 'total' in volumes[key]:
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
