"""분홍봉 전용 읽기 화면. 키움·잔고·텔레그램 API를 호출하지 않는다."""
import json
import logging
import math
import re
from datetime import datetime, timezone, timedelta
from html import escape
from pathlib import Path

HERE = Path(__file__).resolve().parent
KST = timezone(timedelta(hours=9))
NAMES = {'지수상승': '지수 상승', '고점돌파': '고점 돌파', '테마': '테마 동반 상승',
         '공시없음': '공시 없음', '외인선물매도': '코스피200 선물 순매도',
         '소외테마순환': '소외 테마 순환', '시장경보': '시장 경보', '쌍끌이': '외국인·기관 동반 순매수'}
MISSED = {'공시없음': '최근 7일 공시 있음', '지수상승': '지수 상승 조건 미달',
          '고점돌파': '고점 돌파 조건 미달', '쌍끌이': '외국인·기관 동반 순매수 미충족',
          '테마': '테마 동반 상승률 2% 미만'}


def esc(v):
    return escape(str(v), quote=True)


def fmt(v, spec=',.0f', unit=''):
    return format(v, spec) + unit if type(v) in (int, float) and math.isfinite(v) else '—'


def pct(v):
    return fmt(v, '+.2f', '%')


def labels(tags):
    return ' · '.join(esc(NAMES.get(t, t)) for t in tags)


def details(row):
    lines = []
    def fact(k, v, tone=''):
        lines.append(f'<div class="pk-fact {tone}"><dt>{k}</dt><dd>{v}</dd></div>')
    for key, prefix, tone in [('plus','가점','pk-up'),('minus','감점','pk-down'),
                              ('miss','가점 없음',''),('unknown','미확인','')]:
        items = row.get(key) or []
        if items:
            suffix = (' +' if key == 'plus' else ' −') + str(len(items)) if key in ('plus','minus') else ''
            text = ' · '.join(esc(MISSED.get(t, t)) for t in items) if key == 'miss' else labels(items)
            fact(prefix+suffix, text, tone)
    if 'i_day' in row:
        fact('소속 지수', pct(row.get('i_day')))
    if 'hi250' in row:
        fact('고점 대비', f"직전 249거래일 고가 대비 {pct(row['hi250'])}")
    if 'ff_day' in row:
        ff = row['ff_day']
        direction = '순매도' if ff < 0 else '순매수' if ff > 0 else '보합'
        fact('지수 선물', f'코스피200 외국인 {direction} {abs(ff):,.0f}계약')
    if 'd_known' in row:
        note = f"최근 7일 {row['d_known']}건"
        if row.get('limit_notices'):
            note += f" · 주식선물 상승 제한폭 안내 {row['limit_notices']}건 포함"
        fact('공시',note)
    if row.get('theme'):
        fact('테마 등락', f"전체 {pct(row.get('th_all'))} · 본인 제외 {pct(row.get('th_ret'))}")
        if row.get('tag'):
            fact('테마 흐름', f"{esc(row['tag'])} · 20일 {pct(row.get('th_r20'))}")
    if row.get('amt_eok') is not None:
        fact('거래대금', fmt(row['amt_eok'], ',.0f', '억 원'))
    if 'close' in row:
        fact('종가',fmt(row['close'], ',.0f', '원'))
    if 'ret' in row:
        fact('익일 시가',f"{fmt(row.get('open'), ',.0f', '원')} · 비용 차감 {pct(row['ret'])}")
    if not lines:
        return ''
    return '<details class="pk-fold"><summary>점수와 공시 상세</summary><dl>'+''.join(lines)+'</dl></details>'


def card(row, count):
    picked = bool(row['picked'])
    score = row.get('score')
    grade = 'pk-high' if picked and score is not None and score >= 3 else 'pk-half' if picked else 'pk-out'
    code = esc(row['code'])
    title = esc(row.get('name') or code)
    if re.fullmatch('[0-9A-Z]{6}',code):
        title = f'<a href="https://m.stock.naver.com/domestic/stock/{code}/total" target="_blank" rel="noopener noreferrer">{title}</a>'
    price = fmt(row.get('price'), ',.0f', '원')
    chg = row.get('chg')
    tone = 'pk-rise' if (chg or 0)>0 else 'pk-fall' if (chg or 0)<0 else ''
    rank = fmt(row.get('th_rank'),'g','위')
    theme = ''
    if row.get('theme'):
        total = f' / {int(count)}개' if count else ''
        theme = f'<div class="pk-theme">{esc(row["theme"])}　<b>{rank}{total}</b></div>'
    if picked:
        status = '기본 비중' if grade=='pk-high' else '절반 비중'
        why = labels(row.get('plus', []))
    else:
        status = '제외'
        why = esc(row.get('reason') or '선정 기준 미충족')
    score_label = f'V5 {score}점' if score is not None else '평가 보류'
    return f"""<article class="pk-stock {grade}">
      <div class="pk-id"><span>{status}</span> {code}</div>
      <div class="pk-name"><h3>{title}</h3><b>{esc(score_label)}</b></div>
      <div class="pk-quote">{price} <b class="{tone}">{pct(chg)}</b></div>
      {theme}<p class="pk-why">{why}</p>{details(row)}
    </article>"""


def themes(day):
    top = day.get('top') or []
    if not top:
        return '<p class="pk-note">이번 조회에는 테마 순위가 없습니다.</p>'
    scale = max([abs(pct) for _,_,pct in top]+[.01])
    rows = []
    for rank, name, val in top:
        tone = 'pk-rise' if val>0 else 'pk-fall' if val<0 else ''
        rows.append(f"""<li><b>{rank:g}위</b><span>{esc(name)}
          <i class="{tone}" style="width:{abs(val)/scale*100:.1f}%"></i></span>
          <strong class="{tone}">{pct(val)}</strong></li>""")
    n = fmt(day.get('count'), 'g','개')
    return f"""<h3>테마 TOP {len(top)} <small>{n} 중 · {esc(day.get('as_of') or day['time'][:5])}</small></h3>
        <p class="pk-note">거래대금 가중 등락률 순 · 웹 테마 버블과 기준이 다릅니다.</p>
        <ol class="pk-rank">{''.join(rows)}</ol>"""


def history(days):
    records = []
    for d in days:
        if d.get('preview'):
            continue
        picks = [x for x in d['rows'] if x.get('picked')]
        items = ''.join(f'<div><span>{esc(x["name"])} · {fmt(x.get("score"),"g","점")}</span>'
                        f'<b>{pct(x["ret"]) if "ret" in x else "결과 미집계"}</b></div>' for x in picks)
        records.append(f'<li><time>{esc(d["date"])}</time>{items or "통과 종목 없음"}</li>')
    if not records:
        return ''
    return f"""<details class="pk-fold pk-history"><summary>정기 신호 기록 · {len(records)}일</summary>
        <p class="pk-note">신호 기준 다음 거래일 시가 수익률 · 비용 0.37%p 차감 · 실제 체결과 다를 수 있습니다.</p>
        <ul>{''.join(records)}</ul></details>"""


def render(data):
    days = data.get('days') or []
    if not days:
        return '<section class="pk"><h2>분홍봉 찾기</h2><p>아직 표시할 정기 조회 기록이 없습니다.</p></section>'
    d = days[0]
    date = datetime.strptime(d['date'],'%Y-%m-%d').date()
    today = datetime.now(KST).date()
    preview = d.get('preview')
    status = '마감 후 미리보기' if preview else '정기 신호' if date==today else '이전 거래일 기록'
    picked = [v for v in d['rows'] if v['picked']]
    out = [v for v in d['rows'] if not v['picked']]
    show = lambda group: ''.join(card(c,d.get('count')) for c in group)
    empty = '<p class="pk-note">통과 종목 없음</p>'
    stamps = f'{date:%Y.%m.%d} · {esc(d["time"][:5])} KST'
    notice = '정기 알림이 아닌 마감 후 조회입니다. 매수 시점이 지났습니다.' if preview else '마지막 정기 조회 기록입니다. 날짜와 시각을 확인하세요.'
    health = f'조회 시 시장 안전 {100-d["risk"]:g}점' if d.get('risk') is not None else '시장 점수 미확인'
    return f"""<section class="pk" aria-label="분홍봉 찾기">
    <div class="pk-head"><div><time>{stamps}</time><h2>분홍봉 찾기</h2></div>
      <div class="pk-stage"><strong>{status}</strong><small>{health}</small></div></div>
    <p class="pk-note">{notice} 자동 주문 없음.</p>
    <div class="pk-stats"><span>검색 <b>{len(d['rows'])}</b></span><span>통과 <b>{len(picked)}</b></span><span>제외 <b>{len(out)}</b></span></div>
    <div class="pk-grid"><div class="pk-main">
      <h3>통과 종목 <small>3점 이상 45% · 2점 22.5%</small></h3>{show(picked) or empty}
      <h3>제외 사유 <small>{len(out)}종목</small></h3>{show(out) or '<p class="pk-note">제외 종목 없음</p>'}
      <details class="pk-fold"><summary>V5 점수와 테마 순위 읽는 법</summary>
      <p>지수 상승, 직전 249거래일 고가보다 5% 이상 상승, 외국인·기관 동반 순매수, 같은 테마의 다른 종목 +2% 이상, 최근 7일 공시 없음에 각 1점을 줍니다.</p>
      <p>외국인 코스피200 선물 3,000계약 이상 순매도, 소외 테마 순환, 시장경보는 각 1점 감점합니다. 시장경보 등 필수 제외 조건이 우선입니다.</p>
      <p>점수와 테마 동반 상승률 순으로 최대 2종목입니다. 테마 순위에는 후보를 포함하고 가점은 후보를 뺀 등락률로 계산합니다. 주식선물 가격제한폭 안내도 현행 공시 수에 포함됩니다.</p></details>
      {history(days)}</div>
    <aside class="pk-side">{themes(d)}</aside></div></section>"""


def build_pink_tab(with_badge=False):
    path = HERE.parent / 'data' / 'pink_signals.json'
    badge = '기록 없음'
    try:
        data = json.loads(path.read_text(encoding='utf-8'))
        html = render(data)
        if data.get('days'):
            day = data['days'][0]
            count = sum(1 for row in day['rows'] if row.get('picked'))
            badge = '미리보기' if day.get('preview') else f'통과 {count}개'
    except (OSError, KeyError, ValueError, TypeError, AttributeError, IndexError) as exc:
        logging.warning('분홍봉 표시 자료 확인 불가 (%s)', type(exc).__name__)
        html = render({})
    return (html, badge) if with_badge else html


def build_top_theme(data=None):
    if data is None:
        try:
            data = json.loads((HERE.parent/'signals'/'pink_top10.json').read_text(encoding='utf-8'))
        except (OSError, ValueError):
            data = {}
    seed = json.dumps(data,ensure_ascii=False,separators=(',',':')).replace('<','\\u003c')
    script = (HERE/'pink_top10.js').read_text(encoding='utf-8')
    return f"""<details class="pk pk-watch" id="pink-top-panel">
      <summary><span>🌸 상위 테마 분홍봉 · 5분봉</span><small id="pink-top-info">조회 기록 확인 중</small></summary>
      <div id="pink-top-content"></div>
      <p class="pk-note" id="pink-top-note" role="status"></p>
    </details>
    <script type="application/json" id="pink-top-data">{seed}</script>
    <script>{script}</script>"""
