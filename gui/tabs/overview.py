"""Overview cards and counters for the selected SSD."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QVBoxLayout, QWidget

from ..formatting import metric
from ..widgets import button, label, tr
from ..widgets.measurements import LifeRing, Measurement


def build(window):
    pane = QWidget()
    layout = QVBoxLayout(pane)
    layout.setContentsMargins(0, 12, 0, 4)
    layout.setSpacing(13)
    cards = QHBoxLayout()
    cards.setSpacing(12)
    layout.addLayout(cards)
    for index, title in enumerate((tr('Estimated life remaining', '예상 잔여 수명'),
                                   tr('Temperature', '현재 온도'))):
        card = button('', lambda: window.tabs.setCurrentIndex(1), 'metric')
        card.setAccessibleName(title + ' · S.M.A.R.T.')
        card.setCursor(Qt.CursorShape.PointingHandCursor)
        card.setMinimumHeight(146)
        body = QVBoxLayout(card)
        body.setContentsMargins(16, 13, 16, 13)
        header = QHBoxLayout()
        header.addWidget(window.symbol('temp' if index else 'heart', 'muted'))
        header.addWidget(label(title, 'metricTitle'), 1)
        header.addWidget(window.symbol('right', 'muted', 14))
        body.addLayout(header)
        line = QHBoxLayout()
        line.setSpacing(16)
        values = QVBoxLayout()
        values.setSpacing(3)
        values.addStretch()
        if not index:
            window.ring = LifeRing()
            window.verdict = label('', 'health')
            window.wear = label('', 'muted', True)
            line.addWidget(window.ring)
            values.addWidget(window.verdict)
            values.addWidget(window.wear)
        else:
            window.thermometer = window.symbol('temp', size=41, style='thermometer')
            window.thermometer.setFixedSize(66, 66)
            line.addWidget(window.thermometer)
            window.temp = Measurement('number')
            window.sensors = label('', 'muted', True)
            values.addWidget(window.temp)
            values.addWidget(window.sensors)
        values.addStretch()
        line.addLayout(values, 1)
        body.addLayout(line, 1)
        for child in card.findChildren(QLabel):
            child.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        cards.addWidget(card, 1)
    window.counters = []
    stats = QHBoxLayout()
    stats.setSpacing(14)
    stats.setContentsMargins(5, 5, 0, 5)
    for name, title in (('read', tr('Total read', '누적 읽기')), ('write', tr('Total written', '누적 쓰기')),
                        ('clock', tr('Power-on hours', '사용 시간')), ('power', tr('Power cycles', '전원 켠 횟수'))):
        if window.counters:
            rule = QFrame()
            rule.setObjectName('separator')
            rule.setFixedSize(1, 55)
            stats.addWidget(rule)
        column = QVBoxLayout()
        column.setSpacing(4)
        header = QHBoxLayout()
        header.addWidget(window.symbol(name))
        header.addWidget(label(title, 'metricTitle'), 1)
        column.addLayout(header)
        reading = Measurement('reading')
        window.counters.append(reading)
        column.addWidget(reading)
        stats.addLayout(column, 1)
    layout.addLayout(stats)
    window.health_status = label('', 'muted', True)
    layout.addWidget(window.health_status)
    layout.addStretch()
    window.tabs.addTab(pane, tr('Overview', '개요'))


def render(window, data):
    wear = data.get('percentage_used')
    window.ring.remaining = max(0, 100 - wear) if wear is not None else None
    window.ring.setText(f'{window.ring.remaining}%' if wear is not None else '—')
    window.ring.update()
    warning = data.get('passed') is False or bool(data.get('critical_warning'))
    good = data.get('passed') is True and data.get('critical_warning') == 0 and not warning
    window.verdict.setText(tr('Warning', '경고') if warning else tr('Good', '양호') if good else
                         tr('Unknown', '미확인'))
    window.verdict.setObjectName('alert' if warning else 'health' if good else 'muted')
    window.verdict.style().polish(window.verdict)
    window.wear.setText(tr(f'{wear}% used', f'{wear}% 소모') if wear is not None else '—')
    window.temp.setText(metric(data, 'temperature', ' °C'))
    sensors = data.get('sensors', [])
    window.sensors.setText('   '.join(tr(f'Sensor {i} · {v}°C', f'센서 {i} · {v}°C')
                                    for i, v in enumerate(sensors, 1)))
    for target, key, suffix in zip(window.counters,
            ('data_units_read', 'data_units_written', 'power_on_hours', 'power_cycles'),
            ('', '', tr(' h', ' 시간'), tr('', ' 회'))):
        target.setText(metric(data, key, suffix))
    message = ''
    if warning:
        message = tr('SMART warning. Back up and review the health log.', 'SMART 경고가 있습니다. 백업 후 상세 정보를 확인하세요.')
    elif not data and window.selected:
        message = tr('Select Read in the S.M.A.R.T. tab to check drive health.',
                     'S.M.A.R.T. 탭에서 ‘조회하기’를 누르면 건강 정보를 확인할 수 있습니다.')
    window.health_status.setText(message)
    window.health_status.setVisible(bool(message))
    window.health_status.setObjectName('alert' if warning else 'muted')
    window.health_status.style().polish(window.health_status)
