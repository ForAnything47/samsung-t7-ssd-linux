"""Qt presentation of the most recent observations for one device."""
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import Qt, QRectF
from PySide6.QtGui import QFont, QColor, QPainter, QPen, QPixmap
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (
    QCheckBox, QDialog, QDialogButtonBox, QFrame, QGridLayout, QHBoxLayout,
    QLabel, QGraphicsDropShadowEffect, QProgressBar, QScrollArea,
    QTabWidget, QVBoxLayout, QWidget,
)

from . import theme
from .base_window import BaseWindow
from .widgets import DeviceSelector, button, label, set_symbol, tr


def drive_image(model):
    name = {'PSSD T7 Shield': 'shield', 'PSSD T7 Touch': 'touch'}.get(model, 'classic')
    svg = Path(__file__).with_name('drives.svg').read_bytes()
    renderer = QSvgRenderer(svg.replace(b'href="#shield"', f'href="#{name}"'.encode()))
    pixmap = QPixmap(420, 360)
    pixmap.setDevicePixelRatio(2)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    renderer.render(painter, QRectF(0, 0, 210, 180))
    painter.end()
    return pixmap


def amount(size):
    if size is None:
        return '—'
    if size == 0:
        return '0 B'
    for unit, factor in (('TB', 10**12), ('GB', 10**9), ('MB', 10**6), ('KB', 1000), ('B', 1)):
        if size >= factor:
            return f'{size / factor:.4g} {unit}'
    return '—'


def metric(health, key, suffix=''):
    value = health.get(key)
    if type(value) is not int:
        return '—'
    if key.startswith('data_units_'):
        return f'{value * 512000 / 1e12:,.2f} TB'
    return f'{value:,}{suffix}'


def smart_rows(data):
    sensors = data.get('sensors', [])
    status = {True: tr('Passed', '통과'), False: tr('Failed', '실패')}.get(data.get('passed'), '—')
    return [
        ('S.M.A.R.T.', status),
        (tr('Critical warning', '주요 경고'), metric(data, 'critical_warning')),
        (tr('Endurance used', '수명 소모율'), metric(data, 'percentage_used', '%')),
        (tr('Available spare', '예비 공간'), metric(data, 'available_spare', '%')),
        (tr('Spare threshold', '예비 공간 임계값'), metric(data, 'available_spare_threshold', '%')),
        (tr('Temperature', '온도'), metric(data, 'temperature', ' °C')),
        (tr('Sensors', '온도 센서'), ' · '.join(f'{v} °C' for v in sensors) or '—'),
        (tr('Media and data integrity errors', '미디어 및 데이터 무결성 오류'), metric(data, 'media_errors')),
        (tr('Error log entries', '오류 로그 항목'), metric(data, 'num_err_log_entries')),
        (tr('Unsafe shutdowns', '비정상 종료'), metric(data, 'unsafe_shutdowns')),
        (tr('Total read', '누적 읽기'), metric(data, 'data_units_read')),
        (tr('Total written', '누적 쓰기'), metric(data, 'data_units_written')),
        (tr('Power-on hours', '사용 시간'), metric(data, 'power_on_hours', ' h')),
        (tr('Power cycles', '전원 켠 횟수'), metric(data, 'power_cycles')),
        (tr('Controller busy time', '컨트롤러 작업 시간'), metric(data, 'controller_busy_time', ' min')),
        (tr('Host read commands', '호스트 읽기 명령'), metric(data, 'host_reads')),
        (tr('Host write commands', '호스트 쓰기 명령'), metric(data, 'host_writes')),
        (tr('Warning temperature time', '온도 경고 누적 시간'), metric(data, 'warning_temp_time', ' min')),
        (tr('Critical temperature time', '위험 온도 누적 시간'), metric(data, 'critical_comp_time', ' min')),
    ]


class Readings(QScrollArea):
    """Selectable plain text, including for device-supplied strings."""
    def __init__(self):
        super().__init__()
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setWidgetResizable(True)

    def populate(self, rows):
        body = QWidget()
        grid = QGridLayout(body)
        grid.setContentsMargins(3, 4, 10, 4)
        grid.setHorizontalSpacing(24)
        grid.setVerticalSpacing(0)
        for index, (key, value) in enumerate(rows):
            for col, text in enumerate((key, value)):
                cell = label(str(text), 'key' if not col else 'value', True)
                cell.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
                cell.setAlignment(Qt.AlignmentFlag.AlignVCenter |
                                  (Qt.AlignmentFlag.AlignRight if col else Qt.AlignmentFlag.AlignLeft))
                cell.setMinimumHeight(36)
                grid.addWidget(cell, index, col)
        grid.setRowStretch(len(rows), 1)
        self.setWidget(body)


class Measurement(QLabel):
    """Keep the full plain-text value accessible and draw its unit at body size."""
    def __init__(self, style):
        super().__init__()
        self.setObjectName(style)
        self.setTextFormat(Qt.TextFormat.PlainText)

    def paintEvent(self, event):
        number, _, unit = self.text().partition(' ')
        painter = QPainter(self)
        painter.setPen(self.palette().windowText().color())
        font = self.font()
        font.setBold(True)
        painter.setFont(font)
        metrics = painter.fontMetrics()
        y = (self.height() - metrics.height()) // 2 + metrics.ascent()
        painter.drawText(0, y, number)
        font.setPixelSize(18 if self.objectName() == 'number' else 15)
        font.setWeight(QFont.Weight.Medium)
        painter.setFont(font)
        painter.drawText(metrics.horizontalAdvance(number) + 5, y, unit)
        painter.end()


class LifeRing(QLabel):
    def __init__(self):
        super().__init__('—')
        self.setFixedSize(74, 74)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setObjectName('ring')
        self.remaining = None

    def paintEvent(self, event):
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = self.rect().adjusted(5, 5, -5, -5)
        painter.setPen(QPen(QColor('#8498ad55'), 5))
        painter.drawEllipse(rect)
        if self.remaining is not None:
            painter.setPen(QPen(QColor('#0bb489' if self.remaining > 10 else '#df8721'), 5))
            painter.drawArc(rect, 90 * 16, round(-57.6 * self.remaining))
        painter.end()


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
        self.build_overview()
        self.build_smart()
        self.info_table = Readings()
        self.tabs.addTab(self.info_table, tr('Device info', '장치 정보'))
        self.build_security()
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

    def build_overview(self):
        pane = QWidget()
        layout = QVBoxLayout(pane)
        layout.setContentsMargins(0, 12, 0, 4)
        layout.setSpacing(13)
        cards = QHBoxLayout()
        cards.setSpacing(12)
        layout.addLayout(cards)
        for index, title in enumerate((tr('Estimated life remaining', '예상 잔여 수명'),
                                       tr('Temperature', '현재 온도'))):
            card = button('', lambda: self.tabs.setCurrentIndex(1), 'metric')
            card.setAccessibleName(title + ' · S.M.A.R.T.')
            card.setCursor(Qt.CursorShape.PointingHandCursor)
            card.setMinimumHeight(146)
            body = QVBoxLayout(card)
            body.setContentsMargins(16, 13, 16, 13)
            header = QHBoxLayout()
            header.addWidget(self.symbol('temp' if index else 'heart', 'muted'))
            header.addWidget(label(title, 'metricTitle'), 1)
            header.addWidget(self.symbol('right', 'muted', 14))
            body.addLayout(header)
            line = QHBoxLayout()
            line.setSpacing(16)
            values = QVBoxLayout()
            values.setSpacing(3)
            values.addStretch()
            if not index:
                self.ring = LifeRing()
                self.verdict = label('', 'health')
                self.wear = label('', 'muted', True)
                line.addWidget(self.ring)
                values.addWidget(self.verdict)
                values.addWidget(self.wear)
            else:
                self.thermometer = self.symbol('temp', size=41, style='thermometer')
                self.thermometer.setFixedSize(66, 66)
                line.addWidget(self.thermometer)
                self.temp = Measurement('number')
                self.sensors = label('', 'muted', True)
                values.addWidget(self.temp)
                values.addWidget(self.sensors)
            values.addStretch()
            line.addLayout(values, 1)
            body.addLayout(line, 1)
            for child in card.findChildren(QLabel):
                child.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
            cards.addWidget(card, 1)
        self.counters = []
        stats = QHBoxLayout()
        stats.setSpacing(14)
        stats.setContentsMargins(5, 5, 0, 5)
        for name, title in (('read', tr('Total read', '누적 읽기')), ('write', tr('Total written', '누적 쓰기')),
                            ('clock', tr('Power-on hours', '사용 시간')), ('power', tr('Power cycles', '전원 켠 횟수'))):
            if self.counters:
                rule = QFrame()
                rule.setObjectName('separator')
                rule.setFixedSize(1, 55)
                stats.addWidget(rule)
            column = QVBoxLayout()
            column.setSpacing(4)
            header = QHBoxLayout()
            header.addWidget(self.symbol(name))
            header.addWidget(label(title, 'metricTitle'), 1)
            column.addLayout(header)
            reading = Measurement('reading')
            self.counters.append(reading)
            column.addWidget(reading)
            stats.addLayout(column, 1)
        layout.addLayout(stats)
        self.health_status = label('', 'muted', True)
        layout.addWidget(self.health_status)
        layout.addStretch()
        self.tabs.addTab(pane, tr('Overview', '개요'))

    def build_smart(self):
        pane = self.smart_page = QWidget()
        layout = QVBoxLayout(pane)
        layout.setContentsMargins(2, 8, 2, 0)
        controls = QHBoxLayout()
        self.sample_time = label('', 'muted')
        self.smart_details = button(tr('Open details', '상세 창 열기'), self.show_smart)
        self.smart_button = button('', self.read_smart, 'primary')
        controls.addWidget(self.sample_time, 1)
        controls.addWidget(self.smart_details)
        controls.addWidget(self.smart_button)
        layout.addLayout(controls)

        self.smart_empty = QWidget()
        empty = QVBoxLayout(self.smart_empty)
        empty.addStretch()
        title = label(tr('No health data yet', '아직 조회한 건강 정보가 없습니다'), 'strong')
        hint = label(tr('Reading health data may require administrator authorization.',
                        '조회할 때 관리자 인증이 필요할 수 있습니다.'), 'muted', True)
        for line in (title, hint):
            line.setAlignment(Qt.AlignmentFlag.AlignCenter)
            empty.addWidget(line)
        empty.addStretch()
        layout.addWidget(self.smart_empty, 1)
        self.smart_heading = label(tr('NVMe health', 'NVMe 건강 정보'), 'strong')
        layout.addWidget(self.smart_heading)
        self.health_table = Readings()
        layout.addWidget(self.health_table, 1)
        self.tabs.addTab(pane, 'S.M.A.R.T.')

    def build_security(self):
        pane = QWidget()
        layout = QVBoxLayout(pane)
        layout.setContentsMargins(6, 0, 6, 5)
        layout.setSpacing(0)
        self.action_row = QHBoxLayout()
        self.action_row.setContentsMargins(10, 12, 10, 12)
        self.action_row.setSpacing(10)
        self.heading = label('', 'muted', True)
        self.action_row.addWidget(label(tr('Password management', '비밀번호 관리'), 'strong'))
        self.action_row.addSpacing(10)
        self.action_row.addWidget(self.heading, 1)
        self.unlock = button(tr('Refresh status', '잠금 상태 조회'), self.start)
        self.real_unlock = button(tr('Unlock device', '잠금 해제'), self.unlock_device, 'primary')
        self.action_row.addWidget(self.unlock)
        self.action_row.addWidget(self.real_unlock)
        layout.addLayout(self.action_row)
        self.protection = button(tr('Check protection', '보호 상태 확인'),
                                 self.check_protection, 'accent')
        self.password_buttons = {}
        for action, title in (('set-password', tr('Turn on protection', '보호 켜기')),
                              ('remove-password', tr('Turn off protection', '보호 끄기')),
                              ('change-password', tr('Change password', '비밀번호 변경'))):
            self.password_buttons[action] = button(
                title, lambda checked=False, op=action: self.password_operation(op),
                'danger' if action == 'remove-password' else 'accent')
        for control in (*self.password_buttons.values(), self.protection):
            control.setMinimumWidth(140)
        for index in range(2):
            row = QFrame()
            row.setObjectName('securityRow')
            line = QHBoxLayout(row)
            line.setContentsMargins(10, 12, 10, 12)
            line.setSpacing(14)
            symbol = (self.symbol('change', size=21, style='symbol') if index else
                      self.symbol('shield', 'green', 21, 'shield'))
            symbol.setFixedSize(39, 39)
            line.addWidget(symbol)
            column = QVBoxLayout()
            column.setSpacing(4)
            line.addLayout(column, 1)
            if index == 0:
                self.protection_title = label('', 'strong', True)
                self.protection_note = label('', 'muted', True)
                titles = QHBoxLayout()
                titles.setSpacing(10)
                titles.addWidget(self.protection_title)
                self.protection_tag = label('', 'badge')
                titles.addWidget(self.protection_tag, 0, Qt.AlignmentFlag.AlignVCenter)
                titles.addStretch()
                column.addLayout(titles)
                column.addWidget(self.protection_note)
                for control in (self.protection, self.password_buttons['set-password'],
                                self.password_buttons['remove-password']):
                    line.addWidget(control)
            else:
                self.change_row = row
                column.addWidget(label(tr('Change password', '비밀번호 변경'), 'strong'))
                column.addWidget(label(tr('Requires the current SSD password.',
                                          '현재 비밀번호를 확인한 뒤 새 비밀번호를 지정합니다.'), 'muted', True))
                line.addWidget(self.password_buttons['change-password'])
            layout.addWidget(row)
        layout.addSpacing(6)
        hint = QFrame()
        hint.setObjectName('hint')
        note = QHBoxLayout(hint)
        note.setContentsMargins(14, 10, 14, 10)
        note.setSpacing(10)
        note.addWidget(self.symbol('info'))
        note.addWidget(label(tr('Unmount data volumes before checking or changing protection.',
                                '보호 상태를 확인하거나 변경하기 전에 데이터 파티션을 마운트 해제하세요.'), 'muted', True), 1)
        layout.addWidget(hint)
        layout.addStretch()
        self.tabs.addTab(pane, tr('Security', '보안'))

    def show_smart(self):
        if not self.health or not self.selected:
            return
        dialog = QDialog(self)
        dialog.setWindowTitle('T7 · S.M.A.R.T.')
        dialog.setObjectName('sheet')
        dialog.resize(550, 640)
        layout = QVBoxLayout(dialog)
        layout.setContentsMargins(18, 18, 18, 18)
        layout.addWidget(label('S.M.A.R.T.', 'brand'))
        layout.addWidget(label(self.devices.currentText(), 'strong', True))
        layout.addWidget(label(self.sample_time.text(), 'muted'))
        readings = Readings()
        readings.populate(smart_rows(self.health))
        layout.addWidget(readings)
        layout.addWidget(label(tr('Remaining life is estimated from reported wear and cannot predict failure.',
                                  '예상 잔여 수명은 보고된 소모율로 계산한 값이며 고장 시점을 예측할 수 없습니다.'), 'muted', True))
        close = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        close.button(QDialogButtonBox.StandardButton.Close).setText(tr('Close', '닫기'))
        close.rejected.connect(dialog.reject)
        layout.addWidget(close)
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
        self.sample_time.setText(tr('Updated', '업데이트') + now.strftime('  %H:%M:%S')
                                 if data else tr('Last read  —', '마지막 조회  —'))
        self.smart_button.setText(tr('Refresh', '새로고침') if data else tr('Read', '조회하기'))
        self.smart_empty.setVisible(not data)
        self.health_table.populate(smart_rows(data) if data else [])
        self.health_table.setVisible(bool(data))
        self.smart_heading.setVisible(bool(data))
        wear = data.get('percentage_used')
        self.ring.remaining = max(0, 100 - wear) if wear is not None else None
        self.ring.setText(f'{self.ring.remaining}%' if wear is not None else '—')
        self.ring.update()
        warning = data.get('passed') is False or bool(data.get('critical_warning'))
        good = data.get('passed') is True and data.get('critical_warning') == 0 and not warning
        self.verdict.setText(tr('Warning', '경고') if warning else tr('Good', '양호') if good else
                             tr('Unknown', '미확인'))
        self.verdict.setObjectName('alert' if warning else 'health' if good else 'muted')
        self.verdict.style().polish(self.verdict)
        self.wear.setText(tr(f'{wear}% used', f'{wear}% 소모') if wear is not None else '—')
        self.temp.setText(metric(data, 'temperature', ' °C'))
        sensors = data.get('sensors', [])
        self.sensors.setText('   '.join(tr(f'Sensor {i} · {v}°C', f'센서 {i} · {v}°C')
                                        for i, v in enumerate(sensors, 1)))
        for target, key, suffix in zip(self.counters,
                ('data_units_read', 'data_units_written', 'power_on_hours', 'power_cycles'),
                ('', '', tr(' h', ' 시간'), tr('', ' 회'))):
            target.setText(metric(data, key, suffix))
        message = ''
        if warning:
            message = tr('SMART warning. Back up and review the health log.', 'SMART 경고가 있습니다. 백업 후 상세 정보를 확인하세요.')
        elif not data and self.selected:
            message = tr('Select Read in the S.M.A.R.T. tab to check drive health.',
                         'S.M.A.R.T. 탭에서 ‘조회하기’를 누르면 건강 정보를 확인할 수 있습니다.')
        self.health_status.setText(message)
        self.health_status.setVisible(bool(message))
        self.health_status.setObjectName('alert' if warning else 'muted')
        self.health_status.style().polish(self.health_status)
        self.stamp.setText(tr('Last read  ', '마지막 조회  ') + now.strftime('%Y.%m.%d %H:%M %Z')
                           if data else '')
        info = self.selected or {}
        storage = info.get('storage', {})
        rows = [(tr('Model', '모델'), info.get('model', '—')),
                (tr('Serial', '시리얼 번호'), ', '.join(info.get('serials', [])) or '—'),
                (tr('Path', '장치 경로'), info.get('device', '—')),
                (tr('Capacity', '용량'), amount(storage.get('size'))),
                ('USB', f"{storage['usb_mbps'] / 1000:g} Gbps" if storage.get('usb_mbps') else '—'),
                (tr('Firmware', '펌웨어'), data.get('firmware', '—')),
                ('NVMe', data.get('nvme', '—'))]
        rows.extend((v['device'], v['fs']) for v in storage.get('volumes', []))
        self.info_table.populate(rows)

    def apply_theme(self, dark):
        self.is_dark = dark
        for widget, name, tone, size in self.icons:
            set_symbol(widget, name, dark, tone, size)
        self.devices.setProperty('darkMode', dark)
        self.setStyleSheet(theme.stylesheet(dark) + theme.dashboard_style(dark))
        if self.log_viewer is not None:
            self.log_viewer.apply_theme(dark)
