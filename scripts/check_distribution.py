"""Compare a wheel or an extracted Arch package with the source manifest."""
import argparse
from configparser import ConfigParser
from email.parser import BytesParser
import hashlib
import json
from pathlib import Path
import re
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
NAME = 'samsung-t7-ssd-linux'
LAUNCHERS = {'t7.py', 't7_gui.py', 'gui_worker.py'}


def check_payload(expected, files, read):
    missing = expected.keys() - files
    extra = files - expected.keys()
    changed = {name for name in expected.keys() & files
               if hashlib.sha256(read(name)).hexdigest() != expected[name]}
    if missing or extra or changed:
        raise SystemExit(f'Payload mismatch: {missing=}, {extra=}, {changed=}')


def check_wheel(path, expected, version):
    with ZipFile(path) as wheel:
        files = {n for n in wheel.namelist() if not n.endswith('/')}
        prefixes = {n.split('/')[0] for n in files if n.endswith('.dist-info/METADATA')}
        if len(prefixes) != 1:
            raise SystemExit('Expected one distribution metadata directory')
        prefix = prefixes.pop() + '/'
        check_payload(expected, {n for n in files if not n.startswith(prefix)}, wheel.read)
        metadata = BytesParser().parsebytes(wheel.read(prefix + 'METADATA'))
        if metadata['Name'] != NAME or metadata['Version'] != version:
            raise SystemExit('Wheel and Arch package identity differ')
        requirements = metadata.get_all('Requires-Dist', [])
        if len(requirements) != 1 or not re.fullmatch(
                r"""PySide6[^;]*;\s*extra\s*==\s*["']gui["']""", requirements[0], re.I):
            raise SystemExit('Expected only the optional PySide6 dependency')
        entry = ConfigParser()
        entry.read_string(wheel.read(prefix + 'entry_points.txt').decode())
        if dict(entry['console_scripts']) != {'t7': 't7manager.cli.main:main', 't7-gui': 't7_gui:main'}:
            raise SystemExit('Unexpected launcher targets')


def check_arch(root, expected, manifest):
    app = root / 'opt' / NAME
    files = {p.relative_to(app).as_posix() for p in app.rglob('*') if p.is_file()}
    check_payload(expected, files, lambda name: (app / name).read_bytes())
    for target, source in {
        'bin/t7': 'arch/t7',
        'bin/t7-gui': 'arch/t7-gui',
        'share/applications/t7.desktop': 'arch/t7.desktop',
        'share/bash-completion/completions/t7': 'completions/t7.bash',
        'share/zsh/site-functions/_t7': 'completions/_t7',
        'share/fish/vendor_completions.d/t7.fish': 'completions/t7.fish',
    }.items():
        path = root / 'usr' / target
        if hashlib.sha256(path.read_bytes()).hexdigest() != manifest['packaging/' + source]:
            raise SystemExit(f'Unexpected packaged file: {target}')
        if target.startswith('bin/') and not path.stat().st_mode & 0o111:
            raise SystemExit(f'Launcher is not executable: {target}')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('artifact', type=Path)
    path = parser.parse_args().artifact
    manifest = json.loads((ROOT / 'SHA256.json').read_text())
    expected = {n: h for n, h in manifest.items() if n in LAUNCHERS or n.startswith('t7manager/')}
    if path.is_dir():
        check_arch(path, expected, manifest)
    else:
        template = (ROOT / 'packaging/arch/PKGBUILD.in').read_text()
        version = re.search(r'^pkgver=(.+)$', template, re.M).group(1)
        check_wheel(path, expected, version)
    print(f'Verified {len(expected)} runtime files in {path.name}.')


if __name__ == '__main__':
    main()
