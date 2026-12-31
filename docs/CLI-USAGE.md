# CLI usage

The Arch package installs `t7` and completion files for Bash, Zsh and Fish.
In a source checkout, substitute `python3 t7.py` for `t7` in these examples.
The CLI needs no Qt installation. See [GUI usage](GUI-USAGE.md) for the desktop app.

## Start here

```bash
t7 --help
t7 list
t7 info -d 1
t7 unlock -s YOUR_SERIAL --dry-run
t7 diagnostics doctor
```

Bare `t7` shows the device list and help. Use `t7 COMMAND --help` for examples,
`t7 --lang ko --help` for Korean or `t7 --version` for the release version.

## Choose one SSD

| Selector | Meaning |
| --- | --- |
| `-s YOUR_SERIAL`, `--serial YOUR_SERIAL` | Exact, unique serial from the list. Recommended for scripts. |
| `-d /dev/sdb`, `--device /dev/sdb` | Connected T7 whole disk. Partition paths are rejected. |
| `-d 1` | Number from the last unfiltered list, starting at 1. |
| Neither | One SSD is selected automatically. With multiple SSDs choose a number in the terminal, or press Enter or q to cancel. |

All T7 family candidates count, including unverified models. JSON and non-interactive
runs never prompt for device selection. If several SSDs are present, provide one
selector. Selection applies only to the current command.

For numbered selection run `t7 list` as your login user. A list fingerprint is stored
for five minutes in the user's private `/run/user/UID` directory. It contains no
plain serials. The CLI compares current devices and Linux disk generations before
using a number. Re-list after a disconnect, reconnect or expiry. If numbers are
unavailable, use the full serial. A filtered or quiet list does not assign new numbers.

## Host information and operation history

```bash
t7 info -s YOUR_SERIAL
sudo t7 logs -s YOUR_SERIAL --last 5
sudo t7 logs -s YOUR_SERIAL --date 2026-10-01 -v
```

`list`, `info`, `logs` and `diagnostics doctor` do not send SSD commands and
do not take `--execute`. Info reports the exposed capacity, USB link speed when
available and filesystem usage for mounted volumes. A locked drive may expose only
its small announcement volume. Logs require administrator access to the local
[operation records](OPERATION-LOGS.md) and a connected SSD to identify its records.
The default is the most recent local day. Use `--last 1` through `--last 100` to
look across days, or combine with `--date` to limit the search to one day.
Add `-v` to display saved SMART readings when available.

## Device operations

Each of the following commands defaults to a host-only preview. Actual operations
require sudo, an explicit command and the full `--execute` flag. Preview a command by
omitting `--execute` or specifying `--dry-run`. Review the selected serial first.

```bash
sudo t7 status -s YOUR_SERIAL --execute
sudo t7 unlock -s YOUR_SERIAL --execute
sudo t7 status --protection -s YOUR_SERIAL --execute
sudo t7 smart --all -s YOUR_SERIAL --execute
```

- `status` queries the lock state. Add `--protection` to verify the password mode
  on an unlocked SSD. A locked SSD must be unlocked first to verify that mode.
- Unmount data partitions normally before status, unlock, diagnostics probe or
  password operations. Only unlock can automatically unmount a verified locked
  announcement partition. After unlocking check the new disk and partition paths.
  Verify important files using read-only access. Unmount before disconnecting.
- `smart` requires smartmontools and supports mounted drives. It reports available
  SMART measurements including temperature, endurance used and read/write totals.
  A missing value displays as `?`. Use `--all` for additional reported fields.
  JSON includes the available counters in their original units. A completed read
  can report a failed health check. Inspect the health result separately.
- `diagnostics probe` compares INQUIRY and Discovery responses. A profile match
  cannot establish that password operations work on the device.
- T7 and T7 Touch require `--allow-unverified-model` for device operations other
  than the compatibility probe. Identity, usage and response checks still apply.
  Fingerprint operations and direct relocking are unsupported.

## Password management

Use an unlocked, unmounted SSD. The interactive menu verifies protection before
offering enable, or change and disable. An unknown mode stops the menu.
For a specific action, use the corresponding subcommand. Disabling protection
requires a separate confirmation. Pressing Enter at that prompt cancels.

```bash
sudo t7 password -s YOUR_SERIAL --execute
sudo t7 password enable -s YOUR_SERIAL --execute
sudo t7 password change -s YOUR_SERIAL --execute
sudo t7 password disable -s YOUR_SERIAL --execute
```

These are alternatives. Enter passwords only at the hidden terminal prompts.
Keep passwords out of shell arguments and issue reports. The CLI stops on the
first transport, parsing or validation error. After an uncertain result, review
the log and check fresh status before attempting another change. The lock state
alone cannot prove a password change committed. Legacy `pending.json` files remain
untouched.

## Output and compatibility

- Choose one of `-j/--json`, `-v/--verbose` and `-q/--quiet`. JSON writes one
  object to stdout. For password operations with JSON, name the subcommand.
  Hidden password entry and confirmation still require a terminal.
- `--save-results` requests a separate detailed result for security operations
  and probes. SMART writes an operation log only. Redact serials and local paths
  before sharing logs. Host-only previews create no operation record.
- `--lang en|ko` overrides locale detection. Set `NO_COLOR` to disable help colors.
- Existing `--list`, `set-password`, `change-password`, `remove-password`,
  `probe` and `probe-default-credential` remain available. Flags alone such as
  `t7 --json` preserve the legacy unlock preview. Prefer `t7 unlock --dry-run`
  in scripts. Long options must be spelled in full.
