"""오늘의 테마 버블 탭 (화면 전용, 매매 로직과 무관). 네이버 증권 테마 등락률을 원 크기·색으로 표시."""
import html
import json
import logging
import math
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

logger = logging.getLogger(__name__)
KST = timezone(timedelta(hours=9))
_API = 'https://m.stock.naver.com/api/stocks/theme'
_UP_COUNT, _DOWN_COUNT = 18, 7
_MIN_STOCKS = 5  # 종목이 너무 적은 테마는 한 종목에 휘둘려 제외


def _fetch_json(url):
    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
    with urllib.request.urlopen(req, timeout=5) as resp:
        return json.loads(resp.read().decode('utf-8'))


def _num(v):
    try:
        return float(str(v).replace(',', ''))
    except ValueError:
        return 0.0


def _load_themes(fetch):
    groups = []
    for page in (1, 2, 3):
        got = fetch(f'{_API}?page={page}&pageSize=100').get('groups') or []
        groups += got
        if len(got) < 100:
            break
    themes = [
        {'no': g['no'], 'name': str(g['name']), 'rate': _num(g.get('changeRate')),
         'rise': int(g.get('riseCount') or 0), 'total': int(g.get('totalCount') or 0)}
        for g in groups if int(g.get('totalCount') or 0) >= _MIN_STOCKS
    ]
    themes.sort(key=lambda t: t['rate'], reverse=True)
    if len(themes) <= _UP_COUNT + _DOWN_COUNT:
        return themes
    return themes[:_UP_COUNT] + themes[-_DOWN_COUNT:]


def _load_stocks(theme, fetch):
    try:
        stocks = fetch(f"{_API}/{theme['no']}?page=1&pageSize=60").get('stocks') or []
        rows = [(str(s.get('stockName', '')), _num(s.get('fluctuationsRatio'))) for s in stocks]
        rows.sort(key=lambda r: r[1], reverse=theme['rate'] >= 0)
        return rows[:5]
    except Exception as e:
        logger.warning(f"테마 종목 조회 실패 ({theme['name']}): {e}")
        return []


def _layout(themes):
    """큰 원부터 나선을 따라가며 겹치지 않는 첫 자리에 배치."""
    for t in themes:
        t['r'] = 30 + 62 * (min(abs(t['rate']), 5) / 5) ** 1.2
    placed = []
    for t in sorted(themes, key=lambda t: -t['r']):
        a = 0.0
        while True:
            x, y = 2.2 * a * math.cos(a), 2.2 * a * math.sin(a)
            if all(math.hypot(x - p['x'], y - p['y']) >= t['r'] + p['r'] + 4 for p in placed):
                break
            a += 0.05
        t['x'], t['y'] = x, y
        placed.append(t)
    return placed


def _colors(rate):
    if rate >= 3:
        return '#f9525f', '#fff'
    if rate >= 2:
        return '#f98e9b', '#fff'
    if rate > 0.2:
        return '#ffd0d0', '#a3174a'
    if rate < -0.2:
        return '#c3d4f7', '#2f4a8f'
    return '#e4e4e4', '#555'


def _bubble_svg(i, t):
    fill, fg = _colors(t['rate'])
    name = t['name'].split('(')[0].strip() or t['name']
    if len(name) <= 6:
        lines = [name]
    elif ' ' in name:
        lines = name.split(' ', 1)
    else:
        lines = [name[:len(name) // 2], name[len(name) // 2:]]
    size = max(9, min(t['r'] * 0.36, t['r'] * 1.75 / max(len(s) for s in lines)))
    top = t['y'] - len(lines) * size * 0.55
    text = ''.join(
        f'<text x="{t["x"]:.0f}" y="{top + (k + 0.5) * size * 1.1:.0f}" font-size="{size:.0f}">{html.escape(s)}</text>'
        for k, s in enumerate(lines)
    )
    text += (f'<text x="{t["x"]:.0f}" y="{top + (len(lines) + 0.5) * size * 1.1:.0f}" '
             f'font-size="{max(9, size * 0.68):.0f}">{t["rate"]:+.1f}%</text>')
    return (f'<g class="tb-b" fill="{fg}" onclick="tbShow({i})">'
            f'<circle cx="{t["x"]:.0f}" cy="{t["y"]:.0f}" r="{t["r"]:.0f}" fill="{fill}"/>{text}</g>')


def build_theme_bubble_tab_html(fetch=_fetch_json):
    try:
        themes = _load_themes(fetch)
        if not themes:
            raise ValueError('테마 목록이 비어 있음')
        with ThreadPoolExecutor(max_workers=6) as pool:
            for t, rows in zip(themes, pool.map(lambda t: _load_stocks(t, fetch), themes)):
                t['stocks'] = rows
        placed = _layout(themes)
    except Exception as e:
        logger.warning(f"테마 버블 생성 실패: {e}")
        return "<div class='empty-card'>테마 데이터를 불러오지 못했습니다. 다음 갱신 때 다시 시도합니다.</div>"

    left = min(p['x'] - p['r'] for p in placed) - 4
    top = min(p['y'] - p['r'] for p in placed) - 4
    width = max(p['x'] + p['r'] for p in placed) + 4 - left
    height = max(p['y'] + p['r'] for p in placed) + 4 - top
    bubbles = ''.join(_bubble_svg(i, p) for i, p in enumerate(placed))
    data = json.dumps(
        [{'n': p['name'], 'r': p['rate'], 'u': p['rise'], 't': p['total'], 's': p['stocks']} for p in placed],
        ensure_ascii=False,
    ).replace('<', '\\u003c')
    now = datetime.now(KST).strftime('%m.%d %H:%M')

    return f"""
<style>
.tb-wrap {{ max-width: 760px; margin: 0 auto; }}
.tb-wrap svg {{ width: 100%; height: auto; }}
.tb-wrap text {{ text-anchor: middle; dominant-baseline: middle; pointer-events: none; font-weight: 700; }}
.tb-b {{ cursor: pointer; }}
.tb-b:hover circle {{ stroke: #888; stroke-width: 3; }}
.tb-note {{ font-size: 0.8rem; opacity: 0.7; margin-bottom: 8px; }}
.tb-detail {{ border: 1px solid rgba(148,163,184,0.35); border-radius: 10px; padding: 12px; margin-top: 10px; }}
.tb-detail li {{ margin: 4px 0; }}
</style>
<div class="tb-wrap">
    <div class="tb-note">🫧 <b>오늘의 테마</b> · {now} 기준 (네이버 증권) · 원이 클수록 많이 움직인 테마 · 원을 누르면 종목이 보여요</div>
    <svg viewBox="{left:.0f} {top:.0f} {width:.0f} {height:.0f}">{bubbles}</svg>
    <div class="tb-detail" id="tb-detail"></div>
</div>
<script>
(function() {{
    const D = {data};
    const sign = v => (v > 0 ? '+' : '') + v.toFixed(2) + '%';
    window.tbShow = function(i) {{
        const a = D[i], box = document.getElementById('tb-detail');
        box.textContent = '';
        const head = document.createElement('b');
        head.textContent = a.n + '  ' + sign(a.r) + '  (오른 종목 ' + a.u + '/' + a.t + ')';
        box.appendChild(head);
        const list = document.createElement('ul');
        a.s.forEach(s => {{
            const li = document.createElement('li');
            li.textContent = s[0] + '  ' + sign(s[1]);
            list.appendChild(li);
        }});
        box.appendChild(list);
    }};
    window.tbShow(0);
}})();
</script>
"""
