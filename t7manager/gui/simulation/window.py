"""Legacy Qt demo with simulated devices and a local event history."""
import json
from datetime import datetime

from PySide6.QtCore import QTimer, Signal
from PySide6.QtWidgets import (
    QCheckBox, QFormLayout, QHBoxLayout, QLabel, QLineEdit, QListView,
    QListWidget, QPlainTextEdit, QProgressBar, QPushButton, QStyleFactory,
    QToolButton, QVBoxLayout, QWidget,
)

from .. import theme
from ..base_window import BaseWindow
from ..details import summary
from .model import DEVICES, SCENARIOS, STEPS, DemoModel


class Window(BaseWindow):
    details_updated = Signal()

    def __init__(self):
        self._details_window = None
        self.model = DemoModel()
        super().__init__()
        self.setWindowTitle("T7 · GUI demo")
        self.banner.setText("DEMO MODE   ·   Simulated devices only   ·   Use a dummy password")
        self.devices_label.setText("SIMULATED DEVICES")
        self.footer.setText("The demo sends no SSD commands. Real-device operations appear in Device status mode.")
        for device in DEVICES:
            self.devices.addItem(f"{device.model}\n{device.serial} · {device.capacity}")
        self.devices.setCurrentRow(0)
        self.progress.setRange(0, len(STEPS))
        self.set_detail_text("DEMO MODE — no SSD commands are sent.\nReady to simulate an operation.")
        self.timer = QTimer(self)
        self.timer.setInterval(650)
        self.timer.timeout.connect(self.tick)
        self.devices.currentRowChanged.connect(self.reset_demo)
        self.scenario.currentIndexChanged.connect(self.reset_demo)
        self.reset_button.clicked.connect(self.reset_demo)
        self.unverified.toggled.connect(self.set_unverified)
        self.password.textChanged.connect(self.update_start)
        self.password.returnPressed.connect(self.start)
        self.show_password.toggled.connect(lambda show: self.password.setEchoMode(QLineEdit.EchoMode.Normal if show else QLineEdit.EchoMode.Password))
        self.unlock.clicked.connect(self.start)
        self.cancel.clicked.connect(self.cancel_demo)
        self.render()

    def build_layout(self):
        self.resize(960, 640)
        root = QWidget()
        self.setCentralWidget(root)
        layout = QVBoxLayout(root)
        layout.setContentsMargins(30, 24, 30, 24)
        layout.setSpacing(18)
        title = QLabel("Samsung T7")
        title.setObjectName("title")
        title_row = self.title_row = QHBoxLayout()
        title_row.addWidget(title)
        title_row.addStretch()
        self.settings_button = QPushButton('Settings')
        self.settings_button.clicked.connect(self.open_settings)
        title_row.addWidget(self.settings_button)
        layout.addLayout(title_row)
        banner = self.banner = QLabel()
        banner.setObjectName("banner")
        layout.addWidget(banner)
        body = QHBoxLayout()
        layout.addLayout(body, 1)
        left = QVBoxLayout()
        self.devices_label = QLabel()
        left.addWidget(self.devices_label)
        self.devices = QListWidget()
        self.devices.setMaximumWidth(270)
        left.addWidget(self.devices)
        self.reset_button = QPushButton("Reset demo")
        left.addWidget(self.reset_button)
        body.addLayout(left)
        right = QVBoxLayout()
        right.setSpacing(16)
        body.addLayout(right, 1)
        self.heading = QLabel()
        self.heading.setObjectName("heading")
        right.addWidget(self.heading)
        self.details = QLabel()
        right.addWidget(self.details)
        self.build_controls(right)
        self.progress = QProgressBar()
        self.progress.setRange(0, 1)
        self.progress.setTextVisible(False)
        right.addWidget(self.progress)
        self.message = QLabel()
        self.message.setWordWrap(True)
        self.message.setMinimumHeight(76)
        right.addWidget(self.message)
        self.build_details(right)
        footer = self.footer = QLabel()
        footer.setWordWrap(True)
        layout.addWidget(footer)

    def build_controls(self, right):
        form = QFormLayout()
        self.scenario = theme.ScenarioCombo()
        # Fusion's list popup avoids platform menu scroller margins (black
        # strips on some KDE themes). Style the viewport explicitly as well.
        self.popup_style = theme.ComboListStyle(QStyleFactory.create("Fusion"))
        self.scenario.setStyle(self.popup_style)
        self.scenario.setView(QListView())
        self.popup_style.setParent(self.scenario)
        self.scenario.addItems(SCENARIOS)
        form.addRow("Demo scenario", self.scenario)
        right.addLayout(form)
        self.unverified = QCheckBox("Allow unverified model in this simulation")
        right.addWidget(self.unverified)
        self.password = QLineEdit()
        self.password.setEchoMode(QLineEdit.EchoMode.Password)
        self.password.setPlaceholderText("Dummy password only")
        self.password.setAccessibleName("Dummy password")
        self.password.setMaxLength(128)
        right.addWidget(self.password)
        self.show_password = QCheckBox("Show dummy password")
        right.addWidget(self.show_password)
        buttons = self.action_row = QHBoxLayout()
        self.unlock = QPushButton("Simulate unlock")
        self.unlock.setObjectName("primary")
        self.cancel = QPushButton("Cancel simulation")
        buttons.addWidget(self.unlock)
        buttons.addWidget(self.cancel)
        right.addLayout(buttons)

    def build_details(self, right):
        detail_header = QHBoxLayout()
        detail_header.addWidget(QLabel("Operation details"))
        detail_header.addStretch()
        self.detail_mode = theme.ScenarioCombo()
        self.detail_mode.setObjectName("detailMode")
        self.detail_mode.addItems(["Summary", "JSON"])
        self.detail_mode.setAccessibleName("Operation details display mode")
        detail_header.addWidget(self.detail_mode)
        self.detail_entries = []
        self.detail_mode.currentIndexChanged.connect(self.render_details)
        self.copy_details = QToolButton()
        self.copy_details.setIcon(theme.detail_icon("copy"))
        self.copy_details.setToolTip("Copy displayed details")
        self.copy_details.setAccessibleName("Copy displayed details")
        self.copy_details.clicked.connect(self.copy_detail_text)
        self.save_details = QToolButton()
        self.save_details.setIcon(theme.detail_icon("save"))
        self.save_details.setToolTip("Save displayed details as text")
        self.save_details.setAccessibleName("Save displayed details as text")
        self.save_details.clicked.connect(self.save_detail_text)
        detail_header.addWidget(self.copy_details)
        detail_header.addWidget(self.save_details)
        self.open_details = QToolButton()
        self.open_details.setText("Open window")
        self.open_details.setToolTip("Open operation details in a resizable window")
        self.open_details.setAccessibleName("Open operation details window")
        self.open_details.clicked.connect(self.open_details_window)
        detail_header.addWidget(self.open_details)
        right.addLayout(detail_header)
        self.operation_text = QPlainTextEdit()
        self.operation_text.setReadOnly(True)
        self.operation_text.setMinimumHeight(210)
        self.operation_text.setAccessibleName("Operation details")
        self.operation_text.setMaximumBlockCount(0)
        self.set_detail_text("")
        # Give spare vertical space to the details editor, not an empty spacer.
        right.addWidget(self.operation_text, 1)

    def apply_theme(self, dark):
        """Apply palette to the main window and separate popup windows."""
        self.is_dark = dark
        self.setStyleSheet(theme.stylesheet(dark))
        self.scenario.setProperty("darkMode", dark)
        self.detail_mode.setProperty("darkMode", dark)
        icon_color = "#e3eaf3" if dark else "#243e58"
        self.copy_details.setIcon(theme.detail_icon("copy", icon_color))
        self.save_details.setIcon(theme.detail_icon("save", icon_color))
        if self._details_window is not None:
            self._details_window.apply_theme(dark)

    def set_detail_text(self, text):
        self.detail_entries = [("", "Note", text, text)]
        self.render_details()

    def append_detail(self, message):
        self.detail_entries.append((datetime.now().strftime('%H:%M:%S'), "Event", message, message))
        self.render_details()

    def append_report(self, action, report):
        self.detail_entries.append((datetime.now().strftime('%H:%M:%S'), action,
                                    summary(action, report), json.dumps(report, indent=2, ensure_ascii=False)))
        self.render_details()

    def render_details(self, *_):
        if not hasattr(self, 'operation_text'):
            return
        # Keep whole entries; JSON objects are never truncated in the middle.
        self.detail_entries = self.detail_entries[-100:]
        raw = self.detail_mode.currentText() == "JSON"
        blocks = []
        for timestamp, title, human, machine in self.detail_entries:
            blocks.append(f"{'─' * 12} {title.upper()} {timestamp} {'─' * 12}\n" + (machine if raw else human))
        self.operation_text.setPlainText('\n\n'.join(blocks))
        self.operation_text.verticalScrollBar().setValue(self.operation_text.verticalScrollBar().maximum())
        self.details_updated.emit()

    def open_details_window(self):
        if self._details_window is None:
            from .details_window import DetailsWindow
            self._details_window = DetailsWindow(self)
            self._details_window.show()
        else:
            self._details_window.raise_()
            self._details_window.activateWindow()

    def copy_detail_text(self):
        self.copy_text(self.operation_text.toPlainText(), self)

    def save_detail_text(self):
        self.export_detail_text(self.operation_text.toPlainText(), self)

    def reset_demo(self, *_):
        self.timer.stop()
        self.password.clear()
        self.show_password.setChecked(False)
        self.unverified.setChecked(False)
        self.model.reset(DEVICES[self.devices.currentRow()], self.scenario.currentText())
        self.detail_entries.clear()
        self.append_detail(f"Demo reset: {self.model.device.model} / {self.model.scenario}")
        self.append_detail(self.model.message)
        self.render()

    def set_unverified(self, enabled):
        self.model.allow_unverified = enabled
        self.update_start()

    def update_start(self):
        self.unlock.setEnabled(self.model.can_start and bool(self.password.text()))

    def start(self):
        if not self.model.can_start or not self.password.text():
            return
        # Clear the field before progressing. The demo never forwards the value.
        self.password.clear()
        self.show_password.setChecked(False)
        self.model.start()
        self.append_detail("Starting unlock simulation (no SSD commands)")
        self.append_detail(self.model.message)
        self.render()
        self.timer.start()

    def tick(self):
        self.model.advance()
        self.append_detail(self.model.message)
        if not self.model.busy:
            self.timer.stop()
        self.render()

    def cancel_demo(self):
        self.timer.stop()
        self.password.clear()
        was_busy = self.model.busy
        self.model.cancel()
        if was_busy:
            self.append_detail(self.model.message)
        self.render()

    def render(self):
        model = self.model
        self.heading.setText(model.state)
        self.details.setText(f"{model.device.model} · {model.device.capacity}\nSerial: {model.device.serial} · Simulated USB connection")
        self.message.setText(model.message)
        self.progress.setValue(model.step)
        for control in (self.devices, self.scenario, self.reset_button, self.unverified):
            control.setEnabled(not model.busy)
        self.unverified.setVisible(not model.device.verified)
        editable = not model.busy and model.state == "Locked"
        self.password.setEnabled(editable)
        self.show_password.setEnabled(editable)
        self.cancel.setEnabled(model.busy)
        self.update_start()

    def closeEvent(self, event):
        # Safe only because this is a simulation. Real cancellation needs a
        # protocol-aware worker and must preserve uncertain-operation records.
        if self._details_window is not None:
            self._details_window.close()
        self.cancel_demo()
        event.accept()
