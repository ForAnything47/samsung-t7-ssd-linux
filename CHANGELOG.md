# Changelog

## Unreleased

- Shared structured execution between the CLI and GUI worker. Separated
  dashboard tabs, dialogs and simulations under `t7manager/gui/` and grouped
  offline tests by subsystem. Existing launchers and record locations remain
  unchanged.
- Added Python wheel metadata and checks for packaged modules and artwork.

- Added grouped CLI commands, device selection by serial, path or recent
  list number, bilingual help and shell completions for Bash, Zsh and Fish.
- The CLI and dashboard now read mounted volume statistics independently of
  swap access. New SMART records include measurements and the health verdict.
- Added a device selector, mounted-volume usage, optional NVMe SMART readings,
  explicit protection checks, and context-sensitive password controls.
  The operation log viewer now combines current session results and saved device records.
  Preview settings are temporary.
  Preview the new dashboard without hardware using `t7_gui.py --preview`.

- Split the CLI into `t7.py` and `t7manager/`, retaining explicit commands
  and the `--execute` boundary.
- Added a PySide6 GUI for status, unlock and password management, with separate
  administrator authorization and hidden SSD password input.
- Added root-owned operation logs and a read-only GUI log viewer. Persistent
  pending-file creation and blocking were removed; an OS lock still prevents
  concurrent operations.
- Added a local Arch package with `t7` and `t7-gui` launchers. Code installs to
  `/opt/samsung-t7-ssd-linux/`, and runtime records use
  `/var/opt/samsung-t7-ssd-linux/`.
- Expanded offline tests, English/Korean CLI output and documentation.
