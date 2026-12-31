"""Device identity, storage and firmware fields."""
from ..formatting import amount
from ..widgets import tr
from ..widgets.readings import Readings


def build(window):
    window.info_table = Readings()
    window.tabs.addTab(window.info_table, tr('Device info', '장치 정보'))


def render(window, data):
    info = window.selected or {}
    storage = info.get('storage', {})
    rows = [(tr('Model', '모델'), info.get('model', '—')),
            (tr('Serial', '시리얼 번호'), ', '.join(info.get('serials', [])) or '—'),
            (tr('Path', '장치 경로'), info.get('device', '—')),
            (tr('Capacity', '용량'), amount(storage.get('size'))),
            ('USB', f"{storage['usb_mbps'] / 1000:g} Gbps" if storage.get('usb_mbps') else '—'),
            (tr('Firmware', '펌웨어'), data.get('firmware', '—')),
            ('NVMe', data.get('nvme', '—'))]
    rows.extend((v['device'], v['fs']) for v in storage.get('volumes', []))
    window.info_table.populate(rows)
