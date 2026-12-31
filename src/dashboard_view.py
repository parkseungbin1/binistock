"""기존 HTML과 봇이 읽는 속성을 보존하는 PC·모바일 표시 계층."""
import json
import logging
import math
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent


def _by_code(rows):
    result = {}
    for item in rows:
        code = str(item.get('code', '')).strip().upper()
        if re.fullmatch(r'[0-9A-Z]{6}', code):
            result[code] = item
    return result


def _score(item):
    value = item.get('score')
    return value if type(value) in (int, float) and math.isfinite(value) else None


def build_comparisons(data_dir):
    """세 공개 명단을 날짜와 종목코드로 대조한다. 이력의 더블컨펌 표시는 재계산하지 않는다."""
    def read(name):
        path = Path(data_dir) / (name + '.json')
        return json.loads(path.read_text(encoding='utf-8-sig'))

    def history(name):
        return {row['date']: _by_code(row['picks']) for row in read(name)['history']}

    try:
        closing = history('betting_track_record')
        condition = history('condition_track_record')
        days = {}
        for day in read('pink_signals')['days']:
            date = day['date']
            if day.get('preview') or date not in closing or date not in condition:
                continue
            if not re.fullmatch(r'\d{4}-\d\d-\d\d', date):
                continue
            pink = _by_code(day['rows'])
            rows = []
            for code in dict.fromkeys([*pink, *closing[date], *condition[date]]):
                p = pink.get(code, {})
                ai = closing[date].get(code, {})
                hts = condition[date].get(code, {})
                flag = hts.get('is_double_confirmed')
                rows.append({
                    'code': code, 'name': str((p or ai or hts).get('name') or code),
                    'pink': _score(p), 'pass': p.get('picked') if code in pink else None,
                    'why': str(p.get('reason') or ''), 'ai': _score(ai), 'cond': _score(hts),
                    'double': flag if type(flag) is bool else None,
                })
            if rows and pink:
                days[date] = {'date': date, 'time': str(day.get('time') or '')[:5], 'rows': rows}
        return [days[d] for d in sorted(days, reverse=True)]
    except (OSError, KeyError, TypeError, AttributeError, ValueError) as exc:
        logging.warning('동시 포착 과거 비교 생략 (%s)', type(exc).__name__)
        return []


def attach_dashboard(html, data_dir):
    """정기판 파일에 화면만 추가한다. 통신·잠금·PWA는 기존 구현을 유지한다."""
    head, last, tail = html.rpartition('</body>')
    if not last:
        raise ValueError('대시보드 본문을 찾지 못했습니다.')
    records = json.dumps(build_comparisons(data_dir), ensure_ascii=False,
                         separators=(',', ':'), allow_nan=False).replace('<', '\\u003c')
    css = (HERE / 'dashboard_view.css').read_text(encoding='utf-8')
    js = (HERE / 'dashboard_view.js').read_text(encoding='utf-8')
    return (head + f'<style id="dashboard-design" media="not all">{css}</style>\n'
            f'<script id="dashboard-comparisons" type="application/json">{records}</script>\n'
            f'<script id="dashboard-view">{js}</script>\n' + last + tail)
