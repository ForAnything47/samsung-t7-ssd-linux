"""Display units and SMART labels shared by the tabs and operation log."""
from .widgets import tr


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
