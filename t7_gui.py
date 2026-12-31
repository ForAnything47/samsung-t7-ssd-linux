#!/usr/bin/env python3
"""Launch the live dashboard, its simulation (--preview), or the legacy demo (--demo)."""
import sys
import argparse
import resource
from pathlib import Path

# Isolated launch loads only the colocated application modules.
sys.path.insert(0, str(Path(__file__).resolve().parent))


def main():
    parser = argparse.ArgumentParser(description="Unofficial T7 SSD Password Manager")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--preview', action='store_true', help='Preview the dashboard with simulated SSDs')
    mode.add_argument('--demo', action='store_true', help='Use simulated devices; send no SSD commands')
    parser.add_argument('--lang', choices=('ko', 'en'), help='Dashboard language (default: system locale)')
    args = parser.parse_args()
    try:
        from PySide6.QtCore import Qt, QLocale
        from PySide6.QtWidgets import QApplication
    except ModuleNotFoundError as exc:
        if exc.name != "PySide6":
            raise
        print("GUI dependency missing. Install requirements-t7manager.gui.txt in a virtual environment.", file=sys.stderr)
        return 1
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    if args.lang:
        QLocale.setDefault(QLocale(args.lang))
    app = QApplication(sys.argv)
    app.setApplicationName("T7 SSD Password Manager")
    if args.preview:
        from t7manager.gui.simulation.preview import preview_window
        window = preview_window()
    elif args.demo:
        from t7manager.gui.simulation.window import Window
        window = Window()
    else:
        from t7manager.gui.live import LiveWindow
        window = LiveWindow()
    # Destroy the native widget tree on an accepted close while Qt still
    # owns its event loop, before PySide starts interpreter cleanup.
    window.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
