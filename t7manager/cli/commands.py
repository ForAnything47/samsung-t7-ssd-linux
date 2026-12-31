"""Host queries and terminal-only decisions. No Qt dependency."""
from functools import partial
import os
import shutil
import sys

from t7manager import errors
from t7manager.core import device, inventory
from t7manager.storage import records
from t7manager.services import selection as devices
from . import i18n, selection


def inspect(action, args, report):
    report['device_commands_sent'] = False
    if action == 'doctor':
        tools = {name: shutil.which(name) for name in ('sg_raw', 'findmnt', 'udisksctl', 'smartctl')}
        report.update(tools=tools, administrator=os.geteuid() == 0)
        if any(not tools[name] for name in ('sg_raw', 'findmnt', 'udisksctl')):
            raise errors.Stop('missing_required_tools')
    elif action == 'list':
        candidates = device.list_devices(family=True)
        # Never renumber a filtered subset for later execution.
        report['candidates'] = [d for d in candidates if not args.serial or args.serial in d['serials']]
        report['sizes'] = [selection.capacity(d) for d in report['candidates']]
        report['numbered'] = (bool(candidates) and not args.serial and not args.quiet
                              and selection.remember(candidates))
    else:
        info, stamp = devices.select(report, args.serial, pick=partial(selection.pick_device, args))
        report['identity'] = info
        if action == 'logs':
            if os.geteuid() != 0:
                raise errors.Stop('logs_require_sudo')
            report.update(records.read_operation_logs(info, args.date, last=int(args.last) if args.last else None))
        elif action == 'info':
            seq = device.generation(info)
            details = inventory.storage(info)
            if device.identity(info['device'], family=True) != info or device.generation(info) != seq:
                raise errors.Stop('device_identity_or_generation_changed')
            devices.recheck(stamp)
            report['storage'] = details
    report['complete'] = True


def require_terminal():
    if not sys.stdin.isatty():
        raise errors.Stop('interactive_terminal_required')


def password_menu(report, info):
    if not report.get('complete') or report.get('result_save_error') or report.get('error'):
        return None
    mode = report.get('password_security')
    if mode not in ('enabled', 'disabled'):
        raise errors.Stop('protection_not_verified')
    print(selection.describe(info, selection.capacity(info)), file=sys.stderr)
    if mode == 'enabled':
        options = ['change-password', 'remove-password']
        print(i18n.tr('보호 켜짐 · 1. 비밀번호 변경  2. 보호 끄기'), file=sys.stderr)
    else:
        options = ['set-password']
        print(i18n.tr('보호 꺼짐 · 1. 보호 켜기'), file=sys.stderr)
    return options[selection.choose(i18n.tr('작업 선택 (q 취소): '), len(options))]


def confirm_removal(info):
    require_terminal()
    print(selection.describe(info, selection.capacity(info)), file=sys.stderr)
    print(i18n.tr('비밀번호 없이 파일에 접근할 수 있게 됩니다. 보호를 끌까요? [y/N] '),
          end='', file=sys.stderr, flush=True)
    if sys.stdin.readline().strip().lower() not in ('y', 'yes'):
        raise errors.Stop('selection_cancelled')
