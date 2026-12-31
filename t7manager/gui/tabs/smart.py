"""SMART tab with explicit read and detail actions."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QHBoxLayout, QVBoxLayout, QWidget

from ..formatting import smart_rows
from ..widgets import button, label, tr
from ..widgets.readings import Readings


def build(window):
    pane = window.smart_page = QWidget()
    layout = QVBoxLayout(pane)
    layout.setContentsMargins(2, 8, 2, 0)
    controls = QHBoxLayout()
    window.sample_time = label('', 'muted')
    window.smart_details = button(tr('Open details', '상세 창 열기'), window.show_smart)
    window.smart_button = button('', window.read_smart, 'primary')
    controls.addWidget(window.sample_time, 1)
    controls.addWidget(window.smart_details)
    controls.addWidget(window.smart_button)
    layout.addLayout(controls)

    window.smart_empty = QWidget()
    empty = QVBoxLayout(window.smart_empty)
    empty.addStretch()
    title = label(tr('No health data yet', '아직 조회한 건강 정보가 없습니다'), 'strong')
    hint = label(tr('Reading health data may require administrator authorization.',
                    '조회할 때 관리자 인증이 필요할 수 있습니다.'), 'muted', True)
    for line in (title, hint):
        line.setAlignment(Qt.AlignmentFlag.AlignCenter)
        empty.addWidget(line)
    empty.addStretch()
    layout.addWidget(window.smart_empty, 1)
    window.smart_heading = label(tr('NVMe health', 'NVMe 건강 정보'), 'strong')
    layout.addWidget(window.smart_heading)
    window.health_table = Readings()
    layout.addWidget(window.health_table, 1)
    window.tabs.addTab(pane, 'S.M.A.R.T.')


def render(window, data, now):
    window.sample_time.setText(tr('Updated', '업데이트') + now.strftime('  %H:%M:%S')
                             if data else tr('Last read  —', '마지막 조회  —'))
    window.smart_button.setText(tr('Refresh', '새로고침') if data else tr('Read', '조회하기'))
    window.smart_empty.setVisible(not data)
    window.health_table.populate(smart_rows(data) if data else [])
    window.health_table.setVisible(bool(data))
    window.smart_heading.setVisible(bool(data))
