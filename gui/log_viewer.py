"""One read-only viewer for in-memory operations and explicitly requested device logs."""
import json
from datetime import datetime
from html import escape

from PySide6.QtCore import Qt, QSignalBlocker, QSize
from PySide6.QtWidgets import (
    QCheckBox, QDialog, QHBoxLayout, QListView, QListWidget, QPlainTextEdit,
    QSplitter, QStyleFactory, QTabBar, QTabWidget, QTextEdit, QVBoxLayout, QWidget,
)

from . import theme
from .details import summary
from .widgets import button, label, set_symbol, tr


def action_title(action):
    names = {
        'list': ('Refresh devices', '장치 목록 조회'), 'smart': ('S.M.A.R.T.', 'S.M.A.R.T. 조회'),
        'status': ('Lock status', '잠금 상태 조회'), 'unlock': ('Unlock', '잠금 해제'),
        'protection': ('Protection status', '보호 상태 확인'),
        'set-password': ('Turn on protection', '보호 켜기'),
        'remove-password': ('Turn off protection', '보호 끄기'),
        'change-password': ('Change password', '비밀번호 변경'),
    }
    return tr(*names[action]) if action in names else action


def outcome(entry):
    if entry is None:
        return tr('In progress', '진행 중')
    return tr('Completed', '완료') if entry.get('complete') else tr('Incomplete', '미완료')


def local_time(entry):
    try:
        return datetime.fromisoformat(entry['started_at']).astimezone().strftime('%H:%M:%S')
    except (KeyError, ValueError, TypeError, OverflowError, OSError):
        return '?'


class LogViewer(QDialog):
    def __init__(self, request_day, parent=None):
        super().__init__(parent)
        self.setObjectName('sheet')
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.request_day = request_day
        self.owner = parent
        self.dark = getattr(parent, "is_dark", False)
        self.entries = []
        self.session = getattr(parent, 'session', [])
        self.current_record = None
        self.loaded = False
        self.busy = False
        self.waiting = False
        self.fetching_day = False
        self.target = parent.devices.currentText() if parent else ''
        self.simulated = getattr(getattr(parent, 'runner', None), 'simulated', False)
        self.setWindowTitle(tr('T7 · Operation logs', 'T7 · 작업 기록'))
        self.resize(760, 570)
        self.setMinimumSize(640, 400)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 16, 20, 16)
        layout.setSpacing(12)
        layout.addWidget(label(tr('Operation logs', '작업 기록'), 'brand'))
        self.sources = QTabBar()
        self.sources.setExpanding(False)
        self.sources.addTab(tr('Current session', '현재 세션'))
        self.sources.addTab(tr('Saved logs', '저장된 기록'))
        layout.addWidget(self.sources)

        self.intro = QWidget()
        gate = QVBoxLayout(self.intro)
        gate.addStretch()
        self.lock_icon = label('', 'symbol')
        self.lock_icon.setFixedSize(52, 52)
        gate.addWidget(self.lock_icon, 0, Qt.AlignmentFlag.AlignCenter)
        for text, style in ((self.target or tr('Select an SSD first.', '먼저 SSD를 선택하세요.'), 'strong'),
                            (tr('Loading saved logs may require authorization. No SSD commands are sent.',
                                '저장된 기록을 읽을 때 관리자 인증이 필요할 수 있습니다. SSD에 명령을 보내지 않습니다.'), 'muted')):
            caption = label(text, style, True)
            caption.setAlignment(Qt.AlignmentFlag.AlignCenter)
            gate.addWidget(caption)
        self.load_button = button(tr('Load saved logs', '저장된 기록 조회'), lambda: request_day(None), 'primary')
        gate.addSpacing(8)
        gate.addWidget(self.load_button, 0, Qt.AlignmentFlag.AlignCenter)
        gate.addStretch()
        layout.addWidget(self.intro, 1)
        self.body = QWidget()
        body = QVBoxLayout(self.body)
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(10)
        tools = QHBoxLayout()
        self.context = label('', 'muted', True)
        tools.addWidget(self.context, 1)
        self.follow = QCheckBox(tr('Select new operations', '새 작업 자동 선택'))
        self.follow.setChecked(True)
        tools.addWidget(self.follow)
        self.days = theme.ScenarioCombo()
        self.days.setObjectName('logDate')
        self.days.setView(QListView())
        self.popup_style = theme.ComboListStyle(QStyleFactory.create('Fusion'))
        self.days.setStyle(self.popup_style)
        self.popup_style.setParent(self.days)
        self.days.setAccessibleName(tr('Operation log date', '작업 기록 날짜'))
        self.days.setMinimumWidth(180)
        self.days.currentIndexChanged.connect(self.day_changed)
        self.refresh_button = button(tr('Refresh', '새로고침'), lambda: self.request_day(None))
        self.date_label = label(tr('Local date', '날짜'))
        for control in (self.date_label, self.days, self.refresh_button):
            tools.addWidget(control)
        body.addLayout(tools)

        splitter = QSplitter(Qt.Orientation.Horizontal)
        self.runs = QListWidget()
        self.runs.setAccessibleName(tr('Operations', '작업 목록'))
        self.runs.currentRowChanged.connect(self.show_entry)
        splitter.addWidget(self.runs)
        self.tabs = QTabWidget()
        self.human = QTextEdit()
        self.runs.setTextElideMode(Qt.TextElideMode.ElideNone)
        self.raw = QPlainTextEdit()
        for editor in (self.human, self.raw):
            editor.setReadOnly(True)
        self.tabs.addTab(self.human, tr('Summary', '요약'))
        self.tabs.addTab(self.raw, 'JSON')
        self.result = label('', 'on')
        self.tabs.setCornerWidget(self.result)
        splitter.addWidget(self.tabs)
        splitter.setSizes([220, 480])
        splitter.setChildrenCollapsible(False)
        body.addWidget(splitter, 1)
        layout.addWidget(self.body, 1)
        footer = QHBoxLayout()
        self.notice = label('', 'muted', True)
        footer.addWidget(self.notice, 1)
        self.copy = button(tr('Copy', '복사'), self.copy_text)
        self.save = button(tr('Save file', '파일 저장'), self.save_text)
        footer.addWidget(self.copy)
        footer.addWidget(self.save)
        layout.addLayout(footer)
        self.sources.currentChanged.connect(self.draw)
        self.follow.toggled.connect(self.refresh_session)
        self.archive_notice = ''
        self.warnings = ''
        self.draw()

    def apply_theme(self, dark):
        self.dark = dark
        self.setStyleSheet(theme.stylesheet(dark) + theme.dashboard_style(dark))
        self.days.setProperty('darkMode', dark)
        self.show_entry(self.runs.currentRow())
        set_symbol(self.lock_icon, 'lock', dark, size=25)
        set_symbol(self.refresh_button, 'refresh', dark, 'fg')
        for kind, control in (('copy', self.copy), ('save', self.save)):
            control.setIcon(theme.detail_icon(kind, theme.colors(dark)['fg']))

    @property
    def archived(self):
        return self.sources.currentIndex() == 1

    def set_busy(self, busy):
        self.busy = busy
        for control in (self.load_button, self.days, self.refresh_button):
            control.setEnabled(bool(self.target) and not busy)

    def loading(self):
        self.waiting = True
        self.set_busy(True)
        self.draw()

    def refresh_session(self):
        if not self.archived:
            self.draw()

    def draw(self):
        saved = self.archived
        gate = saved and not self.loaded
        self.intro.setVisible(gate)
        self.body.setVisible(not gate)
        self.follow.setVisible(not saved)
        for control in (self.date_label, self.days, self.refresh_button):
            control.setVisible(saved)
        for control in (self.copy, self.save):
            control.setVisible(not gate)
        self.set_busy(self.busy)
        self.notice.setToolTip(self.warnings if saved else '')
        if saved:
            self.context.setText(self.target)
            message = self.archive_notice
            if self.waiting:
                message = tr('Loading operation logs…', '저장된 기록을 불러오는 중…')
            elif gate and not message and self.simulated:
                message = tr('Preview uses sample logs only.', '미리보기에서는 예시 기록만 표시합니다.')
        else:
            count = len(self.session)
            self.context.setText(tr(f'Current session · {count} operations', f'앱 실행 이후　·　작업 {count}건'))
            message = tr('The last 100 operations are kept until exit.', '최근 100건을 앱 종료 전까지 표시합니다.')
        self.notice.setText(message)
        row = 0
        with QSignalBlocker(self.runs):
            self.runs.clear()
            for index, item in enumerate(self.entries if saved else self.session):
                if not saved and not self.follow.isChecked() and item is self.current_record:
                    row = index
                report = item if saved else item['report']
                stamp = local_time(item) if saved else item['time']
                self.runs.addItem(f"{action_title(item.get('action', '?'))}\n{stamp}    ·    {outcome(report)}")
                self.runs.item(index).setSizeHint(QSize(160, 66))
            self.runs.setCurrentRow(row if self.runs.count() else -1)
        if not saved and not self.session:
            self.notice.setText(tr('No operations in this session yet.', '현재 세션에 작업 기록이 없습니다.'))
        self.show_entry(self.runs.currentRow())

    def show_report(self, report):
        self.waiting = False
        self.warnings = ''
        if not report.get('complete'):
            self.fetching_day = False
            self.entries = []
            self.loaded = False
            self.archive_notice = tr('Unable to read logs. Check authorization and the log directory.',
                                     '기록을 읽을 수 없습니다. 관리자 인증과 기록 폴더를 확인하세요.')
            self.draw()
            return
        dates = report.get('dates', [])
        day = report.get('day')
        if day is None and dates and not self.fetching_day:
            self.fetching_day = True
            self.request_day(dates[0])
            return
        self.fetching_day = False
        self.loaded = True
        with QSignalBlocker(self.days):
            self.days.clear()
            self.days.addItems(dates)
            if day in dates:
                self.days.setCurrentText(day)
        self.entries = report.get('entries', [])
        count = len(self.entries)
        self.archive_notice = (tr(f'{count} saved operations', f'선택한 SSD의 저장된 기록 {count}건') if count else
                               tr('No readable logs for this device.', '이 장치에 읽을 수 있는 기록이 없습니다.'))
        if report.get('truncated'):
            self.archive_notice += tr(' · Latest 100 only', ' · 최근 100건만 표시')
        skipped = report.get('skipped_count', 0)
        if skipped:
            self.archive_notice += tr(f' · {skipped} unreadable log(s) skipped. Files preserved.',
                                      f' · 읽을 수 없는 기록 {skipped}건을 건너뛰었습니다. 파일은 보존됩니다.')
            self.warnings = '\n'.join(f"{item['file']}: {item['reason']}" for item in report.get('warnings', []))
        self.draw()

    def day_changed(self, *_):
        day = self.days.currentText()
        if day and self.archived and not self.busy:
            self.request_day(day)

    def show_entry(self, row):
        saved = self.archived or self.owner is None
        records = self.entries if saved else self.session
        valid = 0 <= row < len(records)
        self.human.clear()
        self.raw.clear()
        self.result.clear()
        self.result.setVisible(valid)
        for control in (self.copy, self.save):
            control.setEnabled(valid)
        if not valid:
            return
        item = records[row]
        action = item.get('action', '?')
        if not saved:
            self.current_record = item
        entry = item if saved else item['report']
        self.result.setText(outcome(entry))
        self.result.setObjectName('on' if entry and entry.get('complete') else 'badge' if entry is None else 'alert')
        self.result.style().polish(self.result)
        heading = action_title(action) + '    ' + (local_time(item) if saved else item['time'])
        if not saved and item['device']:
            heading += '\n' + item['device']
        if entry is None:
            self.human.setPlainText(heading + '\n\n' + tr('Waiting for a result…', '작업 결과를 기다리고 있습니다.'))
            self.raw.setPlainText(json.dumps(dict(action=action, pending=True, device=item['device']), indent=2))
            return
        self.raw.setPlainText(json.dumps(entry, indent=2, ensure_ascii=False))
        try:
            fields = summary_fields(action, entry, item.get('device') if not saved else None)
            if saved:
                fields.extend([('Log ID', entry.get('run_id', '?')),
                               (tr('Started', '시작'), entry.get('started_at', '?')),
                               (tr('Last update', '마지막 변경'), entry.get('updated_at', '?'))])
            self.human.setHtml(format_summary(action_title(action), local_time(item) if saved else item['time'],
                                              fields, self.dark))
        except (AttributeError, TypeError, ValueError, KeyError):
            self.human.setPlainText(tr('Summary unavailable. Inspect the JSON tab.',
                                       '요약을 표시할 수 없습니다. JSON 탭에서 원본을 확인하세요.'))

    def copy_text(self):
        if self.simulated:
            self.notice.setText(tr('Preview leaves the clipboard unchanged.', '미리보기에서는 클립보드를 변경하지 않습니다.'))
            return
        self.owner.copy_text(self.tabs.currentWidget().toPlainText(), self)

    def save_text(self):
        if self.simulated:
            self.notice.setText(tr('Preview does not write files.', '미리보기에서는 파일을 저장하지 않습니다.'))
            return
        self.owner.export_detail_text(self.tabs.currentWidget().toPlainText(), self)


def summary_fields(action, report, device):
    """Use localized rows for routine results. Keep the full diagnostic for errors."""
    fields = []
    identity = report.get('identity_after') or report.get('identity')
    if identity:
        device = ' · '.join(filter(None, (identity.get('model', '').removeprefix('PSSD '),
                                          identity.get('device'), ', '.join(identity.get('serials', [])))))
    if device:
        fields.append((tr('Device', '장치'), device))
    if not report.get('complete') or report.get('result_save_error') or action == 'probe':
        fields.append(('', summary(action, report)))
        return fields
    if action == 'list':
        for d in report.get('candidates', []):
            fields.append((d.get('model', '?'), d.get('device', '?') + ' · ' + ', '.join(d.get('serials', []))))
        fields.append((tr('SSD commands', '장치 명령'), tr('None sent', '전송 안 함')))
    if action == 'smart' and report.get('health'):
        from .dashboard import smart_rows
        fields.extend((k, v) for k, v in smart_rows(report['health']) if v != '—')
    state = report.get('after') or report.get('discovery') or report.get('before')
    if state:
        locked = state.get('locked')
        fields.append((tr('Last observed lock state', '마지막 잠금 상태'),
                       tr('Locked', '잠김') if locked is True else tr('Unlocked', '잠금 해제됨')
                       if locked is False else tr('Unknown', '미확인')))
    mode = report.get('password_security')
    if mode in ('enabled', 'disabled'):
        fields.append((tr('Password protection', '비밀번호 보호'),
                       tr('On', '켜짐') if mode == 'enabled' else tr('Off', '꺼짐')))
    if report.get('outcome'):
        fields.append((tr('Outcome', '결과'), report['outcome']))
    if report.get('reenumeration_verified') is True:
        fields.append((tr('Reconnection', '재연결'), tr('Verified', '확인됨')))
    for part in report.get('partitions', []):
        fields.append((part.get('device', '?'), str(part.get('size_bytes', '?')) + ' B'))
    return fields


def format_summary(title, stamp, fields, dark):
    palette = theme.colors(dark)
    muted, border = palette['muted'], palette['border']
    html = [f'<h3>{escape(title)}</h3><p style="color:{muted}">{escape(stamp)}</p>',
            '<table cellspacing="0" cellpadding="9" width="100%">']
    style = f'border-bottom:1px solid {border}'
    for key, value in fields:
        text = escape(str(value)).replace('\n', '<br>')
        if key:
            html.append(f'<tr><td style="{style};color:{muted}">{escape(key)}</td>'
                        f'<td align="right" style="{style}">{text}</td></tr>')
        else:
            html.append(f'<tr><td colspan="2">{text}</td></tr>')
    return ''.join(html) + '</table>'
