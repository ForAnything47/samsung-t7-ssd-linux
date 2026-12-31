# GUI usage

The optional Qt Widgets interface uses the same validation and device operations as the CLI. From a source checkout, install `requirements-gui.txt` in a virtual environment and run `t7_gui.py` as a normal desktop user. A locally installed Arch package provides `t7-gui`. Do not launch the GUI with sudo; a polkit authentication agent authorizes individual device operations.

Run `python3 t7_gui.py --preview --lang ko` to explore the dashboard with simulated devices and read-only sample inputs. This mode never starts the privileged worker. Omit `--preview` for the real dashboard. Use `--lang en` or `--lang ko` for the dashboard, settings, operation history and password form. Some technical diagnostics remain in English. Preview mode uses synthetic results and saved-log examples. Its protection examples, theme and authorization choices are temporary. Copy and Save in the preview leave the clipboard and filesystem unchanged.

## Devices and storage

**Refresh devices** lists host-visible candidates and takes a snapshot of mounted filesystems without sending SSD commands. A single candidate is selected automatically. When several are present, select the intended model and serial. Changing the selection clears previous health and protection observations and ends retained authorization. Refresh after reconnecting or mounting a drive. Usage reflects mounted volumes, which can differ from the disk's physical capacity.

T7 and T7 Touch operations require explicit opt-in. Password operations on those models remain unverified.

## Health

Select a life or temperature card to open **S.M.A.R.T.**, then choose **Read** to request data for the selected SSD. The tab shows the latest readings and their update time. Choose **Refresh** to query again. **Open details** displays the same readings in a larger window. Switching tabs and opening details never trigger a query or an authorization prompt.

Install **smartmontools** for optional SMART queries. The GUI uses the authorized worker to run a single `smartctl -i -H -A -j` query for the selected serial. This query can run on a mounted SSD. It does not start a self-test or modify settings. Some USB bridges do not expose NVMe health data.

Missing readings appear as a dash. Remaining life is calculated from the manufacturer's estimated percentage used, floored at zero. A reported 0% used can include wear below the reporting resolution. The estimate does not predict failure. Host reads and writes are lifetime totals in decimal TB. Filesystem usage and lifetime writes measure different things.

## Security

1. **Refresh status** requests the last observed lock state using Discovery. Unmount data partitions before the query.
2. **Unlock device** requests the current SSD password only if locked. A locked announcement partition may be unmounted by the CLI. Data partitions are never automatically mounted or unmounted by the GUI.
3. **Check protection** is a separate, explicit query. On an unlocked, idle device it cross-checks Discovery against the existing DataStore mode read and verifies the final observation. The query does not request a password or start a settings transaction. An unknown or inconsistent result leaves password changes unavailable.
4. With protection off, **Turn on protection** asks for a new password twice. With protection on, **Change password** requires the current and new passwords and confirmation of the new value. **Turn off protection** requires an extra confirmation and the current password. The backend repeats its checks for each operation.
5. Wait for the result. Once a request has reached the SSD, closing a dialog or interrupting the process cannot guarantee cancellation. A failed or missing result is not proof that settings were unchanged.

The administrator password belongs to the system authentication dialog. The SSD password is requested separately in hidden input. The GUI sends it to the authorized worker through a private pipe, not command-line arguments, environment variables, clipboard or saved logs. Python and Qt cannot guarantee erasure of all in-memory copies.

## Operation logs

Open **Operation logs** in the toolbar. **Current session** shows the latest 100 operations across devices, including pending requests and failures before a device log could be written. The list disappears on exit. Turn off **Select new operations** to keep inspecting an older result. Opening the window and switching tabs require no authorization.

With a device selected, choose **Saved logs** and **Load saved logs** to read its stored records by local date. This may request administrator authorization and sends no SSD commands. Select a result and choose **Summary** or **JSON**. **Copy** and **Save file** export only the displayed view of the selected operation. Check serial numbers and local paths before sharing.

## Settings

**Settings** stores Light/Dark theme and optional administrator session duration in the user's settings. Retention applies only to this app and the same selected SSD, ends on app exit or deadline, and never stores SSD passwords. Every password operation still requests its applicable SSD input.

For a hardware-free interface demonstration, run `.venv-gui/bin/python t7_gui.py --demo` and use only a dummy password. See [operation logs](OPERATION-LOGS.md) and [packaging](PACKAGING.md).
