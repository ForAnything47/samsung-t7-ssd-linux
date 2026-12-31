"""Details for an existing SMART reading, without a device query."""
from PySide6.QtWidgets import QDialog, QDialogButtonBox, QVBoxLayout

from ..formatting import smart_rows
from ..widgets import label, tr
from ..widgets.readings import Readings


class SmartDialog(QDialog):
    def __init__(self, parent, device, sample_time, health):
        super().__init__(parent)
        self.setWindowTitle('T7 · S.M.A.R.T.')
        self.setObjectName('sheet')
        self.resize(550, 640)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 18, 18, 18)
        layout.addWidget(label('S.M.A.R.T.', 'brand'))
        layout.addWidget(label(device, 'strong', True))
        layout.addWidget(label(sample_time, 'muted'))
        readings = Readings()
        readings.populate(smart_rows(health))
        layout.addWidget(readings)
        layout.addWidget(label(tr('Remaining life is estimated from reported wear and cannot predict failure.',
                                  '예상 잔여 수명은 보고된 소모율로 계산한 값이며 고장 시점을 예측할 수 없습니다.'), 'muted', True))
        close = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        close.button(QDialogButtonBox.StandardButton.Close).setText(tr('Close', '닫기'))
        close.rejected.connect(self.reject)
        layout.addWidget(close)
