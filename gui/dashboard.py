"""Dashboard shell and presentation of the latest observations for one device."""
from datetime import datetime

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QCheckBox, QFrame, QGraphicsDropShadowEffect, QHBoxLayout, QProgressBar,
    QTabWidget, QVBoxLayout, QWidget,
)

from . import theme
from .base_window import BaseWindow
from .dialogs.smart import SmartDialog
from .formatting import amount
from .tabs import device_info, overview, security, smart
from .widgets import button, label, set_symbol, tr
from .widgets.device_selector import DeviceSelector
from .widgets.icons import drive_image


class Dashboard(BaseWindow):
    def build_layout(self):
        self.resize(760, 680)
        self.icons = []
        canvas = QWidget()
        canvas.setObjectName('canvas')
        self.setCentralWidget(canvas)
        center = QHBoxLayout(canvas)
        center.setContentsMargins(0, 0, 0, 0)
        root = QWidget()
        root.setObjectName('dashboard')
        root.setMaximumWidth(960)
        center.addWidget(root)
        layout = self.dashboard_layout = QVBoxLayout(root)
        layout.setContentsMargins(17, 12, 17, 14)
        layout.setSpacing(9)
        title = QHBoxLayout()
        title.addWidget(label('Samsung T7', 'brand'))
        self.preview_badge = label(tr('Preview', '미리보기'), 'badge')
        title.addWidget(self.preview_badge, 0, Qt.AlignmentFlag.AlignVCenter)
        title.addStretch()
        self.reset_button = button(tr('Refresh devices', '장치 새로고침'), self.refresh_devices, 'tool')
        self.logs_button = button(tr('Operation logs', '작업 기록'), self.open_logs, 'tool')
        self.settings_button = button(tr('Settings', '설정'), self.open_settings, 'tool')
        for control, name in ((self.reset_button, 'refresh'), (self.logs_button, 'history'),
                              (self.settings_button, 'settings')):
            self.icons.append((control, name, 'fg', 16))
            title.addWidget(control)
        layout.addLayout(title)
        divider = QFrame()
        divider.setObjectName('separator')
        divider.setFixedHeight(1)
        layout.addWidget(divider)

        hero = QHBoxLayout()
        hero.setContentsMargins(0, 4, 8, 0)
        hero.setSpacing(14)
        self.art = label()
        self.art.setFixedSize(213, 180)
        self.art.setAlignment(Qt.AlignmentFlag.AlignCenter)
        shadow = QGraphicsDropShadowEffect(self.art)
        shadow.setBlurRadius(14)
        shadow.setOffset(1, 7)
        shadow.setColor(QColor(7, 23, 42, 90))
        self.art.setGraphicsEffect(shadow)
        hero.addWidget(self.art)
        side = QVBoxLayout()
        side.setSpacing(8)
        side.addStretch()
        self.devices = DeviceSelector()
        self.devices.currentIndexChanged.connect(self.select_device)
        self.devices.setFocus(Qt.FocusReason.OtherFocusReason)
        side.addWidget(self.devices)
        side.addSpacing(5)
        line = QHBoxLayout()
        line.addWidget(label(tr('Storage', '저장 공간'), 'storage'))
        line.addStretch()
        self.mount_state = label('', 'mounted')
        self.lock_hint = button(tr('Locked · Open security', '잠김 · 보안 열기'), lambda: self.tabs.setCurrentIndex(3), 'tool')
        line.addWidget(self.lock_hint)
        line.addWidget(self.mount_state)
        side.addLayout(line)
        self.capacity = QProgressBar()
        self.capacity.setRange(0, 1000)
        self.capacity.setTextVisible(False)
        side.addWidget(self.capacity)
        storage = QHBoxLayout()
        self.space = label('', 'muted', True)
        self.free = label('', 'muted')
        storage.addWidget(self.space, 1)
        storage.addWidget(self.free)
        side.addLayout(storage)
        side.addStretch()
        hero.addLayout(side, 1)
        layout.addLayout(hero)
        self.unverified = QCheckBox(tr('Allow operations on this unverified model',
                                       '실기기 검증이 끝나지 않은 모델에서 작업 허용'))
        self.unverified.toggled.connect(self.render)
        layout.addWidget(self.unverified)
        self.tabs = QTabWidget()
        layout.addWidget(self.tabs, 1)
        overview.build(self)
        smart.build(self)
        device_info.build(self)
        security.build(self)
        self.progress = QProgressBar()
        self.progress.setTextVisible(False)
        self.progress.setRange(0, 0)
        layout.addWidget(self.progress)
        footer = QFrame()
        footer.setObjectName('footer')
        status = QHBoxLayout(footer)
        status.setContentsMargins(1, 11, 1, 2)
        self.stamp = label('', 'muted')
        self.message = label('', 'muted', True)
        status.addWidget(self.stamp)
        status.addWidget(self.message, 1)
        layout.addWidget(footer)
        layout.addStretch()
        self.tabs.currentChanged.connect(self.fit_tab)
        self.fit_tab()

    def fit_tab(self):
        # Only scrollable pages need extra height. Keep the footer with the
        # overview and security controls, even in a maximized window.
        expand = self.tabs.currentWidget() in (self.smart_page, self.info_table)
        self.dashboard_layout.setStretchFactor(self.tabs, int(expand))
        self.dashboard_layout.setStretch(self.dashboard_layout.count() - 1, int(not expand))

    def symbol(self, name, tone='blue', size=16, style=''):
        widget = label('', style)
        self.icons.append((widget, name, tone, size))
        return widget

    def show_smart(self):
        if not self.health or not self.selected:
            return
        dialog = SmartDialog(self, self.devices.currentText(), self.sample_time.text(), self.health)
        dialog.exec()
        dialog.deleteLater()

    def update_summary(self):
        info = self.selected or {}
        if info:
            self.art.setPixmap(drive_image(info['model']))
        else:
            self.art.clear()
        storage = info.get('storage', {})
        volumes = storage.get('volumes', [])
        self.mount_state.setText(tr('✓  Mounted', '✓  마운트됨') if volumes else '')
        self.free.clear()
        mounted = [v for v in volumes if v.get('total')]
        if mounted and len(mounted) == len(volumes):
            total = sum(v['total'] for v in mounted)
            used = sum(v['used'] for v in mounted)
            free = sum(v['free'] for v in mounted)
            pct = used * 100 / total
            self.capacity.setValue(round(pct * 10))
            self.space.setText(tr(f'{amount(used)} used ({pct:.1f}%)',
                                  f'{amount(used)} 사용 ({pct:.1f}%)'))
            self.free.setText(tr(f'{amount(free)} free', f'{amount(free)} 남음'))
        else:
            self.capacity.setValue(0)
            self.space.setText(tr('Mounted volume usage unavailable', '마운트된 볼륨 사용량 확인 불가') if info else '—')
        self.update_health({})

    def update_health(self, data):
        self.health = data
        now = datetime.now().astimezone()
        smart.render(self, data, now)
        overview.render(self, data)
        device_info.render(self, data)
        self.stamp.setText(tr('Last read  ', '마지막 조회  ') + now.strftime('%Y.%m.%d %H:%M %Z')
                           if data else '')

    def apply_theme(self, dark):
        self.is_dark = dark
        for widget, name, tone, size in self.icons:
            set_symbol(widget, name, dark, tone, size)
        self.devices.setProperty('darkMode', dark)
        self.setStyleSheet(theme.stylesheet(dark) + theme.dashboard_style(dark))
        if self.log_viewer is not None:
            self.log_viewer.apply_theme(dark)
