"""Public CLI grammar. Legacy spellings map to stable engine action IDs."""
import argparse
import difflib
import os
import re
import shutil
import sys
import textwrap

from t7manager import __version__ as VERSION, errors
from . import i18n

NAMES = {
    'list': 'list', 'info': 'info', 'status': 'status', 'unlock': 'unlock',
    'password': 'password', 'password enable': 'set-password',
    'password change': 'change-password', 'password disable': 'remove-password',
    'smart': 'smart', 'logs': 'logs', 'diagnostics doctor': 'doctor',
    'diagnostics probe': 'probe', 'probe-default-credential': 'probe-default-credential',
}
ALIASES = {v: v for v in ('set-password', 'change-password', 'remove-password', 'probe')}
HOST = {'list', 'info', 'doctor', 'logs'}


class Parser(argparse.ArgumentParser):
    def error(self, message):
        raise errors.Stop('invalid_arguments')


class Once(argparse.Action):
    def __call__(self, parser, namespace, values, option_string=None):
        if getattr(namespace, self.dest) is not None or not values.strip():
            raise errors.Stop('invalid_arguments')
        setattr(namespace, self.dest, values)


def parse(argv):
    # No free-form positional operands. Intermixed argparse on Python 3.10
    # can reinterpret options after a leading "--" during its second pass.
    if '--' in argv:
        raise errors.Stop('invalid_arguments')
    p = Parser(prog='t7', add_help=False, allow_abbrev=False)
    p.add_argument('words', nargs='*')
    p.add_argument('--lang', choices=('ko', 'en'))
    p.add_argument('-h', '--help', action='store_true')
    p.add_argument('-V', '--version', action='store_true')
    p.add_argument('--list', action='store_true')
    t = p.add_mutually_exclusive_group()
    t.add_argument('-s', '--serial', action=Once)
    t.add_argument('-d', '--device', action=Once)
    fmt = p.add_mutually_exclusive_group()
    fmt.add_argument('-j', '--json', action='store_true')
    fmt.add_argument('-q', '--quiet', action='store_true')
    fmt.add_argument('-v', '--verbose', action='store_true')
    mode = p.add_mutually_exclusive_group()
    mode.add_argument('--execute', action='store_true')
    mode.add_argument('--dry-run', action='store_true')
    for flag in ('allow-unverified-model', 'save-results', 'all', 'protection'):
        p.add_argument('--' + flag, action='store_true')
    p.add_argument('--date', action=Once)
    p.add_argument('--last', action=Once)
    args = p.parse_intermixed_args(argv)
    if args.list:
        if args.words:
            raise errors.Stop('invalid_arguments')
        args.words = ['list']
    name = ' '.join(args.words)
    if any(not w or ' ' in w for w in args.words):
        raise errors.Stop('invalid_arguments')
    if args.version:
        if args.words or args.execute:
            raise errors.Stop('invalid_arguments')
        return 'version', args
    if not name and args.execute:
        raise errors.Stop('explicit_command_required')
    if name in ('lock', 'relock'):
        raise errors.Stop('direct_relock_unavailable')
    if name == 'diagnostics' and args.help:
        return 'diagnostics', args
    if not name:
        # Retain the historic flags-only preview for scripts (e.g. t7 --json).
        name = 'unlock' if argv and not args.help else 'list'
    action = NAMES.get(name) or ALIASES.get(name)
    if not action:
        err = errors.Stop('invalid_arguments')
        err.suggestion = next(iter(difflib.get_close_matches(name, NAMES, n=1, cutoff=.65)), None)
        raise err
    if args.protection:
        if action != 'status':
            raise errors.Stop('invalid_arguments')
        action = 'protection'
    if action in HOST and (args.execute or args.dry_run or args.save_results or args.allow_unverified_model):
        raise errors.Stop('invalid_arguments')
    if action == 'doctor' and (args.serial or args.device):
        raise errors.Stop('invalid_arguments')
    if args.device and (action == 'list' or not re.fullmatch(r'[1-9][0-9]{0,5}|/dev/sd[a-z]+', args.device)):
        raise errors.Stop('invalid_arguments')
    if args.all and action != 'smart' or args.save_results and action == 'smart':
        raise errors.Stop('invalid_arguments')
    if (args.last or args.date) and action != 'logs':
        raise errors.Stop('invalid_arguments')
    if args.last and not re.fullmatch(r'[1-9][0-9]?|100', args.last):
        raise errors.Stop('invalid_arguments')
    if action == 'password' and args.json:
        raise errors.Stop('invalid_arguments')
    return action, args


def show_help(action=None):
    ko = i18n.LANGUAGE == 'ko'
    def msg(k, e):
        return k if ko else e
    width = max(44, min(95, shutil.get_terminal_size().columns))
    if ko:
        width = max(32, int(width * .78))
    color = sys.stdout.isatty() and 'NO_COLOR' not in os.environ and os.getenv('TERM') != 'dumb'

    def line(s):
        print(textwrap.fill(s, width=width, break_long_words=False, break_on_hyphens=False))

    def section(title):
        print()
        print(f'\033[1;36m{title}\033[0m' if color else title)

    def row(flag, desc):
        if width < 62 or len(flag) > 24:
            print('  ' + flag)
            print(textwrap.fill(desc, width, initial_indent='    ', subsequent_indent='    ',
                                break_long_words=False, break_on_hyphens=False))
        else:
            print(textwrap.fill(desc, width, initial_indent=f'  {flag:<25}', subsequent_indent=' ' * 27,
                                break_long_words=False, break_on_hyphens=False))

    group = action in ('password', 'diagnostics')
    name = next((k for k, v in NAMES.items() if v == action), action)
    if action == 'protection':
        name = 'status --protection'
    print('Samsung T7 SSD Manager  ' + VERSION)
    print(msg('사용법', 'Usage') + '  t7 ' + (name or '[COMMAND]') + ' [OPTIONS]')
    commands = {
        'list': msg('장치 목록과 번호 확인', 'List devices and selection numbers'),
        'info': msg('용량과 연결 정보, 마운트된 볼륨 사용량', 'Capacity, connection and mounted usage'),
        'status': msg('잠금 상태 확인', 'Check lock state'),
        'unlock': msg('잠긴 SSD의 암호를 숨김 입력하여 해제', 'Unlock with one hidden SSD password entry'),
        'password': msg('보호 상태에 맞는 대화형 메뉴', 'Interactive menu based on verified protection'),
        'password enable': msg('보호 켜기', 'Enable protection'),
        'password change': msg('비밀번호 변경', 'Change password'),
        'password disable': msg('보호 끄기 (확인 필요)', 'Disable protection after confirmation'),
        'smart': msg('온도, 수명 소모율 및 누적 사용량', 'Temperature, endurance used and usage totals'),
        'logs': msg('최근 작업 기록 (sudo 필요)', 'Latest day of operation logs (sudo)'),
        'diagnostics doctor': msg('호스트 도구 및 권한 점검', 'Check local tools and privileges'),
        'diagnostics probe': msg('응답 형식 호환성 진단', 'Check device response compatibility'),
        'probe-default-credential': msg('고급 구조 진단', 'Advanced structure diagnostic'),
    }
    if not action:
        sections = [
            (msg('호스트 조회 · SSD 명령 전송 없음', 'Host queries · no SSD commands'),
             ('list', 'info', 'logs', 'diagnostics doctor')),
            (msg('장치 작업 · 기본은 미리 보기', 'Device operations · preview by default'),
             ('status', 'unlock', 'smart', 'password', 'password enable', 'password change', 'password disable')),
            (msg('고급 진단', 'Advanced diagnostics'), ('diagnostics probe', 'probe-default-credential')),
        ]
        for title, names in sections:
            section(title)
            for cmd in names:
                row(cmd, commands[cmd])
    elif group:
        section(msg('명령', 'Commands'))
        for cmd, desc in commands.items():
            if cmd.split()[0] == action:
                row(cmd, desc)
    elif name in commands:
        line(commands[name])
    if not action:
        line(msg('인자 없이 실행하면 목록과 도움말을 표시합니다.', 'Without arguments, show devices and help.'))
    if action != 'doctor':
        section(msg('장치 선택', 'Device selection'))
        row('-s, --serial SERIAL', msg('전체 시리얼 번호', 'Exact serial number'))
        if action != 'list':
            row('-d, --device ID|PATH', msg('최근 목록 번호(5분) 또는 /dev/sda 등 전체 디스크',
                                          'Recent list number (5 min) or whole disk such as /dev/sda'))
            line(msg('한 대는 자동 선택, 여러 대는 대화형 선택. 자동화 시 -s로 지정하세요.',
                     'One drive is selected automatically. With multiple drives use the menu or -s in scripts.'))
    if not action or action not in HOST:
        section(msg('실행', 'Execution'))
        line(msg('실제 장치 작업에는 명령과 --execute가 모두 필요합니다. sudo로 실행하세요.',
                 'Actual operations require both an explicit COMMAND and --execute. Run with sudo.'))
        row('--dry-run', msg('호스트에서 계획 확인 (기본값)', 'Host-only preview (default)'))
        row('--execute', msg('실제 SSD 명령 전송', 'Send device commands'))
        if action != 'smart':
            row('--save-results', msg('필수 로그 외에 상세 결과 저장', 'Save detailed results in addition to logs'))
        row('--allow-unverified-model', msg('미검증 T7/T7 Touch 명시적 허용', 'Opt in to unverified T7/T7 Touch'))
    if action in (None, 'logs', 'status', 'smart', 'protection'):
        section(msg('명령별 옵션', 'Command options'))
    if action in (None, 'status', 'protection'):
        row('--protection', msg('status에서 비밀번호 보호 상태까지 검증', 'Verify password protection with status'))
    if action in (None, 'smart'):
        row('--all', msg('smart의 전체 측정 항목', 'All available SMART fields'))
    if action in (None, 'logs'):
        row('--date YYYY-MM-DD', msg('로그 날짜 (현지 시간)', 'Local date filter for logs'))
        row('--last N', msg('최근 작업 1~100개', 'Latest 1–100 operations'))
    if action in ('unlock','status','protection','probe','password','probe-default-credential') or action in ALIASES:
        line(msg('사용 중인 데이터 파티션은 먼저 정상적으로 마운트 해제하세요.',
                 'Unmount data partitions normally before use.'))
    if action == 'password':
        line(msg('잠금을 먼저 해제하세요. JSON 출력은 하위 명령을 지정하세요.',
                 'Unlock first. For JSON output, specify a password subcommand.'))
    if action == 'smart':
        line(msg('smartmontools가 필요합니다. 마운트된 SSD도 조회할 수 있습니다.',
                 'Requires smartmontools. Mounted volumes are allowed.'))
    if action == 'logs':
        line(msg('관리자 권한이 필요합니다. SSD에 명령을 보내지 않습니다.',
                 'Requires sudo. No device commands.'))
    section(msg('출력 및 도움말', 'Output and help'))
    if action != 'password':
        row('-j, --json', msg('JSON 하나 출력', 'One JSON object on stdout'))
    row('-v, --verbose', msg('세부 정보', 'Detailed output'))
    row('-q, --quiet', msg('성공 메시지 생략', 'Suppress successful output'))
    row('--lang ko|en', msg('표시 언어 지정', 'Select language'))
    row('-h, --help', msg('명령별 도움말', 'Show command help'))
    if not action:
        row('-V, --version', msg('버전 표시', 'Print version'))
    section(msg('예시', 'Examples'))
    if action:
        example = {'diagnostics': 'diagnostics doctor', 'smart': 'smart --all', 'logs': 'logs --last 5'}.get(action, name)
        host = action in HOST or action == 'diagnostics'
        print('  ' + ('sudo ' if not host or action == 'logs' else '') + 't7 ' + example +
              ('' if action in ('list','doctor','diagnostics') else ' -s SERIAL') + ('' if host else ' --execute'))
    else:
        print('  t7 list\n  t7 info -d 1\n  sudo t7 unlock -s SERIAL --execute\n'
              '  sudo t7 password --execute\n  sudo t7 smart --all --execute\n  sudo t7 logs --last 5')
        section(msg('이전 명령 호환', 'Legacy aliases'))
        line('  --list, set-password, change-password, remove-password, probe')
