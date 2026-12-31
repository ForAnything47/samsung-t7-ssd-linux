# Source architecture

The application has a shared Python core, a CLI, and an optional PySide6 GUI. Both front ends use the same operation flows and protocol validation.

```text
t7.py                       CLI entry point
t7_gui.py                   GUI entry point
gui_worker.py               Privileged GUI worker with bounded session reuse
t7manager/
  core/
    protocol.py               TCG encoding, parsing and response validation
    health.py                 Optional read-only NVMe health query
    inventory.py              Shared mounted volume and USB link information
    device.py                 Device identity and generation checks
    safety.py                 Usage, mount and local output checks
    transport.py              Device I/O, shared transfer execution and user input adapter
  storage/
    results.py                Initial operation result schema and factory
    records.py                Atomic operation logs and per-device file lock
  paths.py                  Application-root path policy
  credentials.py            Hidden terminal input
  operations/
    unlock.py               Unlock and status flows
    probe.py                Compatibility and credential-structure queries
    password.py             Password change transaction
    security.py             Initial setup and removal transactions
  services/
    execution.py            Shared preflight, dispatch and structured reports
    selection.py            Device matching and connection freshness
  cli/
    main.py                 CLI dispatch, output and optional result export
    parser.py               Command grammar, aliases and help
    selection.py            Device selection and list freshness checks
    commands.py             Host queries and terminal menus
    i18n.py                 English/Korean presentation
    output.py               Human and JSON results
  gui/
    live.py                     Device selection and action dispatch
    dashboard.py                Dashboard shell and tab coordination
    tabs/                       Overview, SMART, device info and security views
    dialogs/                    Password, SMART, activity and settings dialogs
    widgets/                    Device picker, measurements and shared controls
    assets/drives.svg           Device illustrations
    formatting.py               Shared display units and SMART labels
    inventory.py                Unprivileged device list helper
    simulation/                 Dashboard preview and legacy demo
    backend.py                  Privileged worker communication
    base_window.py              Shared settings and text export
    theme.py                    Themes and icons
    details.py                  Human-readable result summaries
    explanations.py             Human-readable failure explanations
```

```mermaid
flowchart TD
    CLI[t7.py] --> Dispatch[Execution service]
    GUI[t7_gui.py] --> Backend[GUI backend]
    Backend --> Worker[Authorized GUI worker]
    Worker --> Health[smartctl read-only query]
    Worker --> Dispatch
    Dispatch --> Ops[Operation flows]
    Ops --> Protocol[TCG protocol validators]
    Ops --> Host[Identity, usage and transport adapter]
    Ops --> Logs[Durable operation log]
    Ops --> Lock[Per-device process lock]
```

The CLI and GUI worker pass a request to the execution service and receive a
structured result. Only the CLI supplies an interactive device picker and
terminal menus. The worker uses the selected serial and a GUI input adapter.
It formats a result event directly. SMART and saved-log requests use the
shared health and record readers. Passwords enter hidden prompts or the GUI's private stdin pipe, never argv or log fields. The operation flow writes a credential-free checkpoint before each SSD transfer. A first failure stops the flow without automatic retransmission. The OS file lock prevents overlapping processes only while a process runs; prior log files do not block later operations.

`paths.BASE` resolves to the application directory containing `t7.py`. Source-tree runs keep application-relative `state/<device-key>/logs/`, `runs/` and `compatibility-runs/`. The Arch package at `/opt/samsung-t7-ssd-linux/` and the Python wheel with its adjacent distribution metadata store those records under `/var/opt/samsung-t7-ssd-linux/` instead. Existing legacy `pending.json` files are neither read nor modified, and no migration is automatic. Installed records are root-owned and shared across users through the authorized GUI worker; host-preflight failures are displayed but do not create a device log.

The offline suite tests protocol parsing, operation ordering, interruption behavior, logging, CLI output and GUI presentation. Mock responses do not establish additional hardware compatibility or power-loss safety.
