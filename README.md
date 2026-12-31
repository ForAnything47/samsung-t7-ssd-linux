# Samsung T7 SSD Manager for Linux

**English** · [한국어](docs/README.ko.md)

[Install](#install) · [Dashboard](#dashboard) · [CLI](#cli) · [Unlock](#unlock-and-manage-passwords) · [FAQ](#faq)

[![Offline checks](https://github.com/ForAnything47/samsung-t7-ssd-linux/actions/workflows/offline.yml/badge.svg?branch=main)](https://github.com/ForAnything47/samsung-t7-ssd-linux/actions/workflows/offline.yml)
![Linux](https://img.shields.io/badge/platform-Linux-334155)
![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB)
[![MIT](https://img.shields.io/badge/license-MIT-16865D)](https://github.com/ForAnything47/samsung-t7-ssd-linux/blob/main/LICENSE)

Manage Samsung T7 drives from a Qt dashboard or the terminal. Select a drive by
serial number, check storage and wear, unlock it, and manage password protection.
This unofficial project supports English and Korean.

![Simulated T7 Shield showing 62% storage use, 96% estimated life remaining and 36 °C](docs/images/dashboard-en.png)

*Try the dashboard without a drive or administrator access with `t7-gui --preview`.*

## Model support

| Model | List and identify | SMART and lock status | Unlock and manage passwords |
| --- | --- | --- | --- |
| T7 Shield | Yes | Tested on one 2 TB drive | Tested on the same drive |
| T7 | Yes | Opt-in, unverified | Opt-in, unverified |
| T7 Touch | Yes | Opt-in, unverified | Opt-in, unverified. No fingerprint support. |

For T7 and T7 Touch, the GUI requires **Allow operations on this unverified model**.
For these two models, the CLI requires `--allow-unverified-model` for device commands except
`diagnostics probe`. A successful probe cannot establish password compatibility.
Never test on the only copy of important data. See [validation and limits](#validation-and-limits).

## Install

**Already installed on Arch or CachyOS?** Run `t7-gui` as your desktop user or
`t7 list` in a terminal. Otherwise, choose a setup below. The package names were
checked against distribution indexes. Hardware testing was limited to CachyOS.

<details>
<summary><strong>Arch Linux / CachyOS</strong> · Build and install the local package</summary>

Run these commands as a regular user. The package manager asks for authorization
when needed. The build includes the desktop entry and Bash, Zsh and Fish completions.

```bash
sudo pacman -S --needed base-devel git python sg3_utils util-linux udisks2 smartmontools pyside6 polkit
git clone https://github.com/ForAnything47/samsung-t7-ssd-linux.git
cd samsung-t7-ssd-linux
build_dir=$(mktemp -d)
python3 scripts/prepare_arch.py --out "$build_dir" &&
  (cd "$build_dir" && makepkg -i)
```

Run `t7-gui --preview` to try the dashboard. See the [packaging guide](docs/PACKAGING.md)
for package inspection, upgrades and removal.

</details>

<details>
<summary><strong>Ubuntu 24.04 / Debian 13</strong> · Install dependencies</summary>

```bash
sudo apt update
sudo apt install git python3 python3-venv sg3-utils util-linux udisks2 smartmontools pkexec polkitd libxcb-cursor0
```

On Ubuntu, enable **Universe** if APT cannot find `python3-venv` or
`libxcb-cursor0`. Continue with [Run from source](#run-from-source).

</details>

<details>
<summary><strong>Fedora 44</strong> · Install dependencies</summary>

```bash
sudo dnf install git python3 python3-pip sg3_utils util-linux-core udisks2 smartmontools polkit xcb-util-cursor
```

Continue with [Run from source](#run-from-source).

</details>

### Run from source

Use Linux with Python 3.10 or newer. The CLI uses the Python standard library.
Check the host tools and list connected drives without sending SSD commands.

```bash
git clone https://github.com/ForAnything47/samsung-t7-ssd-linux.git
cd samsung-t7-ssd-linux
python3 t7.py diagnostics doctor
python3 t7.py list
```

For the optional GUI, install PySide6 in a virtual environment. Omit `--preview`
when you want to use connected drives.

```bash
python3 -m venv .venv-gui
.venv-gui/bin/python -m pip install -r requirements-gui.txt
.venv-gui/bin/python t7_gui.py --preview
```

**Run the GUI without sudo.** For live operations, a desktop polkit agent handles
administrator authorization. Enter the SSD password only in the separate SSD prompt.
Use `--lang en` or `--lang ko` to override the system language in either interface.

<details>
<summary>System tools and package references</summary>

Device operations use `sg_raw`, `findmnt` and `udisksctl`. SMART needs
`smartctl` from smartmontools. The CLI does not need Qt. The GUI preview does
not need polkit or a connected drive.

[Arch Linux](https://archlinux.org/packages/extra/x86_64/sg3_utils/) · [Ubuntu 24.04](https://packages.ubuntu.com/noble/sg3-utils) · [Debian 13](https://packages.debian.org/trixie/sg3-utils) · [Fedora](https://packages.fedoraproject.org/pkgs/sg3_utils/sg3_utils/)

</details>

## Dashboard

One drive is selected automatically. With several, match the model and serial in
the picker. Use **Refresh devices** after mounting or reconnecting a drive.
**Settings** controls the theme and how long to retain administrator authorization
for the selected SSD.

- **Storage** shows space used on mounted volumes. **Device info** shows the
  serial number, disk path, capacity and USB link speed.
- **S.M.A.R.T. → Read** works while mounted. **Open details** shows the latest
  sample without another query. Lifetime writes include files you later deleted.
  Estimated life remaining is based on reported wear and cannot predict failure.
- **Operation logs** combines the current session with saved records. Choose
  **Saved logs → Load saved logs** to review past readings for the selected SSD.

<details>
<summary>Preview · S.M.A.R.T. readings</summary>

![SMART tab showing the health verdict, temperature sensors and media errors](docs/images/smart-en.png)

</details>

<details>
<summary>Preview · Password protection enabled</summary>

The **Protection example** controls appear only in preview mode.

![Security tab with Turn off protection and Change password](docs/images/security-en.png)

</details>

<details>
<summary>Preview · Operation history and results</summary>

![Current session with the SMART result selected in the Summary tab](docs/images/logs-en.png)

</details>

See the [GUI guide](docs/GUI-USAGE.md) for settings, authorization and log export.

## CLI

Run `t7 list` as your login user. From a checkout, use `python3 t7.py` in place
of `t7`. The example below uses two simulated drives.

<details>
<summary>Example output · Select the first of two SSDs</summary>

```console
$ t7 list
1. PSSD T7 Shield  /dev/demo1  2000 GB  DEMO-3456
2. PSSD T7 Shield  /dev/demo2  1000 GB  DEMO-9012
Host listing complete; no device commands sent

$ t7 info -d 1
Device: PSSD T7 Shield (/dev/demo1)
Serial: DEMO-3456
Capacity 2000.00 GB
USB 10000 Mbps
/dev/demo1p1 exFAT
Used 1240.00 GB
Available 760.00 GB
Host only · no SSD commands sent
```

</details>

Replace `SERIAL` with the full serial from your own list. You can also use a
whole disk path such as `-d /dev/sdb` or a number such as `-d 1` from the last
unfiltered list. Numbers expire after five minutes. Run `t7 list` again after reconnecting.
For scripts, use a full serial and `--json`.

| Task | Command |
| --- | --- |
| Check local tools | `t7 diagnostics doctor` |
| Inspect capacity and mounted volumes | `t7 info -s SERIAL` |
| Read available SMART fields | `sudo t7 smart -s SERIAL --all --execute` |
| Review the last five records without a new SSD query | `sudo t7 logs -s SERIAL --last 5 -v` |

Device commands require both an explicit command and `--execute`. Without
`--execute`, the CLI previews the plan. Host queries such as `list`, `info`,
`logs` and `diagnostics doctor` never send SSD commands. See the
[CLI reference](docs/CLI-USAGE.md) for flags and password subcommands.

## Unlock and manage passwords

Back up important files. Keep the program and logs off the target SSD.
**Unmount data partitions normally** before checking lock status, unlocking,
probing or changing protection.

1. **Unlock** — Choose **Security → Unlock device** and enter the SSD password
   when prompted. If the small announcement volume is mounted, skip **Refresh status**.
   It can report “device in use”. Only the unlock flow can verify and unmount
   that volume automatically.
2. **Check protection** — On an unlocked, idle drive, choose **Check protection**.
   An unlocked drive may still require a password after reconnection.
3. **Manage the password** — Choose **Turn on protection** when off, or
   **Change password** or **Turn off protection** when on. Disabling protection
   requires confirmation.

In the terminal, preview the plan with `t7 unlock -s SERIAL --dry-run`. Choose
only the operation you need.

| Task | Command |
| --- | --- |
| Check lock state | `sudo t7 status -s SERIAL --execute` |
| Unlock | `sudo t7 unlock -s SERIAL --execute` |
| Verify password protection | `sudo t7 status --protection -s SERIAL --execute` |
| Open the password menu | `sudo t7 password -s SERIAL --execute` |

After unlocking, check the new partition paths, mount the data volume and verify
important files. Unmount it before disconnecting. If the result is uncertain,
review the [operation log](docs/OPERATION-LOGS.md) and check the current state
before trying again. Ctrl+C cannot cancel a request the SSD has already received.

## FAQ

<details>
<summary>Why do I see sample drives, or no drive at all?</summary>

Restart without `--preview` or `--demo`. Run `t7 list` as your login user.
If Linux sees the drive in `lsblk`, choose **Refresh devices** and confirm
the model and serial. With multiple drives, select one explicitly.

</details>

<details>
<summary>Why is SMART blank or unavailable?</summary>

Open **S.M.A.R.T. → Read**. Switching tabs alone does not query the drive.
Check `smartctl` with `t7 diagnostics doctor`. Some USB bridges do not expose
NVMe health data. A dash means a reading was unavailable. A completed query
can still report a failed health check.

</details>

<details>
<summary>What if I get a “device in use” or “stale device list” error?</summary>

For a busy drive, finish file transfers and unmount data volumes normally.
If only the locked announcement volume is mounted, follow the [unlock steps](#unlock-and-manage-passwords).
For `stale_device_list`, run `t7 list` again and verify the serial before selecting
a new number.

</details>

<details>
<summary>Why does the GUI ask for two passwords?</summary>

The desktop prompt authorizes a privileged operation on Linux. The SSD prompt
unlocks the drive or changes its password. If the desktop prompt never appears,
check that polkit and a desktop authentication agent are running.

</details>

## Validation and limits

On CachyOS with one 2 TB T7 Shield, we tested unlocking and setting,
changing and removing passwords through the CLI and installed GUI. Reconnection
and a sample file read succeeded. Whole-drive integrity, deliberate power loss and
recovery from real connection failures remain unverified. See the [validation record](docs/VALIDATION.md).

The tool accepts 4–16 printable ASCII characters excluding spaces. This follows the
analyzed Samsung Magician interface. The protocol limit is unverified. Password
recovery, security bypass, factory reset, fingerprint management and direct
relocking are unsupported.

## Logs and issue reports

Once an operation reaches the device, the app keeps a root-owned JSON log
even without `--save-results`. Packaged installations use
`/var/opt/samsung-t7-ssd-linux/state/`. Source runs use `state/` in the checkout.
Logs omit passwords and raw authentication packets.

Include the drive model and capacity, Linux version, USB connection and driver,
redacted command, error code, stage and last observed state. **Remove serials and
local paths before sharing.** Keep passwords, credentials, authentication packets,
file lists and entire log or result directories private.

## Development

Run the offline checks from the checkout. Use the Python interpreter from your GUI
environment to include the Qt tests. These tests use simulated responses and mock devices.

```bash
python3 scripts/check_manifest.py
QT_QPA_PLATFORM=offscreen python3 -m unittest discover -s tests -p 'test_*.py'
```

[Architecture](docs/ARCHITECTURE.md) · [Wheel and Arch package checks](docs/PACKAGING.md#python-distribution-checks) · [Changelog](CHANGELOG.md) · [MIT license](https://github.com/ForAnything47/samsung-t7-ssd-linux/blob/main/LICENSE)

Development used extensive Codex assistance, static analysis of Samsung Magician
for Windows and user-provided T7 Shield observations. Code and tests may share
incorrect assumptions. Independent external review remains incomplete.

The MIT license applies only to this project's code and documentation.
It excludes Samsung products, trademarks and third-party material. The project
does not distribute Samsung binaries, analysis dumps, runtime records or credentials.
