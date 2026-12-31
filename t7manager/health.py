"""Read the selected SSD's NVMe health log through smartmontools."""
import json
from pathlib import Path
import subprocess

from . import device, errors, paths, records, safety

COUNTERS = ('critical_warning', 'temperature', 'available_spare', 'available_spare_threshold',
            'percentage_used', 'data_units_read', 'data_units_written', 'host_reads',
            'host_writes', 'controller_busy_time', 'power_cycles', 'power_on_hours',
            'unsafe_shutdowns', 'media_errors', 'num_err_log_entries',
            'warning_temp_time', 'critical_comp_time')


def parse_health(data):
    if not isinstance(data, dict):
        raise errors.Stop('smart_unavailable')
    log = data.get('nvme_smart_health_information_log')
    if not isinstance(log, dict):
        raise errors.Stop('smart_unavailable')
    # Never treat a missing field as a zero or a passing health check.
    values = {key: log[key] for key in COUNTERS if type(log.get(key)) is int
              and (-273 if key == 'temperature' else 0) <= log[key] < 2**128}
    if not values:
        raise errors.Stop('smart_unavailable')
    sensors = log.get('temperature_sensors')
    if isinstance(sensors, list):
        values['sensors'] = [x for x in sensors[:8] if type(x) is int and -273 <= x <= 1000]
    status = data.get('smart_status')
    if isinstance(status, dict) and type(status.get('passed')) is bool:
        values['passed'] = status['passed']
    version = data.get('nvme_version')
    if isinstance(version, dict) and isinstance(version.get('string'), str):
        values['nvme'] = version['string'][:32]
    if isinstance(data.get('firmware_version'), str):
        values['firmware'] = data['firmware_version'][:64]
    return values


def read_health(serial, allow, *, expected=None):
    """Resolve independently and reject a mismatch with any prior CLI selection."""
    report = dict(action='smart', complete=False, commands=[])
    try:
        info = device.find_device(serial, family=allow)
        if not info:
            raise errors.Stop('matching_T7_not_found')
        seq = device.generation(info)
        if expected is not None and (info, seq) != expected:
            raise errors.Stop('device_identity_or_generation_changed')
        report['identity'] = info
        state = records.state_for_identity(info)
        for path in (paths.BASE, state):
            safety.local_output(path, info)
        # Read-only health queries work on mounted volumes. Serialize against
        # password operations, and never accept a path or flags from the UI.
        with records.run_lock(state):
            try:
                exe = next((p for p in ('/usr/bin/smartctl', '/usr/sbin/smartctl')
                            if Path(p).is_file()), None)
                if not exe:
                    raise errors.Stop('smartctl_required')
                command = dict(name='smartctl', phase='attempting')
                report['commands'].append(command)
                records.operation_checkpoint(state, report)
                if device.find_device(serial, family=allow) != info or device.generation(info) != seq:
                    raise errors.Stop('device_identity_or_generation_changed')
                result = subprocess.run([exe, '-i', '-H', '-A', '-j', info['device']],
                                        stdin=subprocess.DEVNULL, capture_output=True,
                                        timeout=20, check=False)
                command.update(phase='returned', returncode=result.returncode)
                if device.find_device(serial, family=allow) != info or device.generation(info) != seq:
                    raise errors.Stop('device_identity_or_generation_changed')
                # Bits 3..7 report health conditions, not command failures.
                if result.returncode < 0 or result.returncode & 7:
                    raise errors.Stop('smart_unavailable')
                health = parse_health(json.loads(result.stdout))
                if result.returncode & 8:
                    health['passed'] = False
                report.update(complete=True, health=health)
            except (subprocess.TimeoutExpired, OSError, ValueError):
                report['error'] = 'smart_unavailable'
            except errors.Stop as exc:
                report['error'] = str(exc)
            try:
                records.operation_checkpoint(state, report)
            except (OSError, errors.Stop):
                report['result_save_error'] = 'result_checkpoint_failed'
    except (OSError, ValueError, errors.Stop) as exc:
        report['error'] = str(exc) if isinstance(exc, errors.Stop) else 'smart_unavailable'
    return report
