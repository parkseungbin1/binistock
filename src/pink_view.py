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


def render_pink_sources(now, closing_date, hts_at, closing, condition, swing, breakout, pullback, plan=None):
    """공개 점수·기존 가점 태그와 관망 여부만 내보낸다. 날짜가 다른 명단은 섞지 않는다."""
    date, clock = now[:10], now[11:19]
    hts = str(hts_at or '')
    valid_hts = (hts[:10] == date and re.fullmatch(r'\d{4}-\d\d-\d\d[ T](?:[01]\d|2[0-3]):[0-5]\d:[0-5]\d', hts[:19])
                 and hts[11:19] <= clock)
    items = {}
    for track, rows in [('closing', closing if closing_date == date else []),
                        ('condition', condition if valid_hts else []), ('swing', swing),
                        ('breakout', breakout), ('pullback', pullback)]:
        for row in rows or []:
            if not isinstance(row, dict):
                continue
            code, score = str(row.get('code') or ''), row.get('score')
            if not re.fullmatch('[0-9A-Z]{6}', code) or type(score) not in (float, int) or not math.isfinite(score):
                continue
            entry = items.setdefault(code, {})
            entry[track] = score
            if track == 'condition':
                tags = row.get('tags') or []
                if '👑종가더블컨펌' in tags:
                    entry['confirm'] = 'closing'
                elif '🌊스윙더블컨펌' in tags:
                    entry['confirm'] = 'swing'
    for track, name in [('closing', '종가'), ('swing', '스윙')]:
        if track == 'closing' and closing_date != date:
            continue
        for row in (plan or {}).get(track + '_rows', []):
            entry = items.get(row.get('code'))
            if entry and row.get('kind') in ('blocked', 'off') and (track in entry or (track == 'closing' and 'condition' in entry)):
                entry.setdefault('watch', []).append(name + (' 관망' if row['kind'] == 'blocked' else ' 쉬는 날'))
    data = dict(date=date, time=clock, hts=hts[11:16] if valid_hts else '', items=items)
    payload = json.dumps(data, ensure_ascii=False, separators=(',', ':'), allow_nan=False).replace('<', '\\u003c')
    return f'<script type="application/json" id="pink-sources">{payload}</script>'


def bar_history(value, day, code):
    """정기 기록에 저장된 집계와 날짜·등락률만 공개한다. 잘못된 자료는 순위에서 분리한다."""
    if not isinstance(value, dict) or value.get('code') != code or value.get('asof') != day:
        return None
    state = value.get('state')
    if state in ('이력 부족', '갱신 대기') and 'through' not in value:
        return dict(asof=day, code=code, state=state)
    try:
        through = value['through']
        count, one, seen = value['count'], value['one'], value['seen']
        past = value['past']
        if (state not in ('양봉밀림패턴', '기준 미만', '이력 부족')
                or not re.fullmatch(r'[0-9]{8}', through) or through >= day.replace('-', '')
                or any(type(x) is not int for x in (count, one, seen))
                or not 0 <= one <= count <= seen <= 550 or (count >= 2) != (state == '양봉밀림패턴')
                or any(type(value[k]) is not bool for k in ('partial', 'onePartial'))
                or not isinstance(past, list) or len(past) != count):
            return None
        for t, bottom, low, high, body in past:
            if (not all(re.fullmatch(r'[0-9]{8}', s) for s in (t, bottom))
                    or not t < bottom <= through or low > -10
                    or not all(type(x) in (int, float) and math.isfinite(x) for x in (low, high, body))):
                return None
        return dict(code=code, asof=day, through=through, state=state, count=count, seen=seen, one=one,
                    partial=value['partial'], onePartial=value['onePartial'], past=past)
    except (TypeError, KeyError, ValueError, OverflowError):
        return None


def rank_panel(days):
    """정기 신호의 공개 항목만 비교한다. 복원한 값은 같은 시각·코드·가격에만 연결한다."""
    try:
        archive = json.loads((HERE.parent / 'data' / 'pink_rank_history.json').read_text(encoding='utf-8'))
    except (OSError, ValueError):
        archive = {}
    records = []
    for day in days[:20]:
        if day.get('preview'):
            continue
        saved = archive.get(day['date'], {})
        rows = []
        for row in day['rows']:
            item = {k: row.get(k) for k in ('code', 'name', 'price', 'chg', 'score', 'picked', 'reason', 'cap',
                    'amt_eok', 'th_ret', 'flow', 'arr', 'over15', 'turn', 'r5', 'k_alert')}
            old = saved.get('rows', {}).get(row['code'])
            same = old and saved.get('time') == day['time'] and old['price'] == item['price']
            history = bar_history(row.get('pinkBarHistory', old.get('pinkBarHistory') if same else None),
                                  day['date'], row['code'])
            if history:
                item['pinkBarHistory'] = history
            if same and item['r5'] is None and old['base_close'] > 0:
                for k in ('arr', 'over15', 'turn', 'k_alert'):
                    if item[k] is None:
                        item[k] = old[k]
                item['r5'] = (item['price'] / old['base_close'] - 1) * 100
                item['restored'] = True
            rows.append(item)
        records.append(dict(date=day['date'], time=day['time'], rows=rows))
    payload = json.dumps(records, ensure_ascii=False, separators=(',', ':')).replace('<', '\\u003c')
    return f"""<div class="pr" id="pink-ranks" role="region" aria-labelledby="pr-title">
      <div class="pr-head">
        <h3 id="pr-title">분홍봉 순위 비교</h3>
        <select id="pr-date" aria-label="순위를 비교할 정기 신호 날짜와 시각" hidden></select>
      </div>
      <div class="pr-caption"><span id="pr-state" role="status">정기 조회 대기</span><strong id="pr-count"></strong></div>
      <div id="pr-grid"></div>
      <div id="pr-watch"></div>
      <dialog id="pb-inspect" aria-labelledby="pb-title"></dialog>
      <div id="pr-signals"></div>
      <button id="pr-exit" type="button" aria-controls="pink-exit" hidden>날짜별 매도표 보기 ↓</button>
      <details class="pk-fold" id="pr-why" hidden><summary id="pr-more">종목별 선정 이유</summary><div id="pr-reasons"></div></details>
      <details class="pk-fold" id="pr-guide"><summary>순위 기준과 2중·3중 컨펌 읽는 법</summary>
        <p><b>양봉밀림패턴</b>은 최근 2년간 분홍봉급 양봉 종가에서 다음 5거래일 안에 저가가 10% 이상 내려간 사례가 2회 이상일 때 표시합니다. 경고를 누르면 날짜별 저가와 고가를 볼 수 있습니다. 순위와 컨펌 수, 매매에는 영향을 주지 않습니다.</p>
        <p><b>3중 컨펌</b>은 분홍봉, 내 조건식, AI 종가처럼 세 명단에 함께 잡힌 경우입니다. 분홍봉과 내 조건식 두 곳에만 잡히면 <b>2중 컨펌</b>입니다. 같은 날의 명단을 기준으로 하며 조회 시각은 다를 수 있습니다.</p>
        <p><b>공통 선정</b>은 같은 정기 조회에서 과거 7조건과 V5 모두 2위 안에 든 종목입니다. 점수를 더하거나 매수 비중을 늘리지 않습니다.</p>
        <p>7조건과 V5가 겹쳐도 분홍봉은 한 곳으로만 셉니다. ‘점수 미보관’은 포착 기록은 있지만 해당 명단에 점수가 남지 않았다는 뜻입니다.</p>
        <p><b>과거 7조건</b>은 시총 3천억 원 이상 분홍봉에서 고릅니다. 당일 상승률 29.5% 미만, 같은 테마의 다른 종목 +2% 이상, 외국인이나 기관 순매수가 필요합니다. 정배열이 아니면서 위쪽 매물 비중이 10% 이상이면 제외합니다.</p>
        <p>거래대금이 시가총액의 40% 미만, 최근 5거래일 상승률이 50% 미만이고 7일 시장경보가 없어야 합니다. 테마 상승률이 높은 순, 같으면 거래대금이 작은 순입니다.</p>
        <p><b>V5</b>는 필수 조건 통과 후 2점 이상에서 점수와 테마 상승률 순으로 선정된 기존 알림 순위입니다. 수동 매수 검토 1위와는 기준이 다릅니다.</p>
        <p><b>동시 포착</b>은 같은 날 분홍봉과 다른 명단에 함께 오른 경우입니다. <b>더블컨펌</b>은 내 조건식과 AI 종가 또는 AI 스윙이 겹쳐 따로 표시된 경우입니다. 지난 더블컨펌 기록은 내 조건식 저장 당시 AI 종가와 겹쳤다는 뜻입니다.</p>
      </details>
    </div><script type="application/json" id="pink-rank-data">{payload}</script>"""


def manual_panel(day):
    """공개 신호 중 매수 전 검토에 필요한 값만 기존 V5 목록과 분리한다."""
    seed = {}
    if day:
        rows = []
        for row in day['rows']:
            item = {k: row.get(k) for k in ('name', 'code', 'picked', 'score', 'price', 'chg')}
            source = row.get('manual')
            if isinstance(source, dict):
                item['manual'] = {k: source.get(k) for k in
                                  ('price', 'at', 'chg', 'turnover', 'high', 'over15', 'avg', 'gap', 'nxt', 'alert')}
            rows.append(item)
        seed = dict(date=day['date'], time=day['time'], preview=bool(day.get('preview')), rows=rows)
    payload = json.dumps(seed, ensure_ascii=False, separators=(',', ':')).replace('<','\\u003c')
    script = (HERE / 'pink_manual.js').read_text(encoding='utf-8')
    return f"""<div class="pm" id="pink-manual" role="region" aria-labelledby="pm-title">
      <div class="pm-heading"><h3 id="pm-title">수동 매수 검토</h3><strong id="pm-state" role="status">조회 대기</strong>
        <button type="button" id="pm-refresh" aria-label="수동 매수 검토 자료 다시 확인">새로고침</button>
      </div>
      <div class="pm-caption"><span id="pm-time"></span><span id="pm-feedback" role="status"></span></div>
      <div id="pm-feature"></div>
      <div id="pm-prior"></div>
      <details class="pk-fold" id="pm-all" hidden><summary id="pm-count">검색 종목 지표</summary><div id="pm-rows"></div></details>
      <details class="pk-fold" id="pm-guide"><summary>더블컨펌 · 매수 기준과 +4% 매도가 계산</summary>
        <p>내 조건식과 AI 종가 또는 스윙이 겹치면 조건식 계산에 4점이 한 번 반영됩니다. 점수 상한과 관망 기준은 그대로 적용됩니다. 돌파·눌림은 동시 포착으로 표시합니다.</p>
        <p>분홍봉과 다른 명단에 함께 뜨면 동시 포착입니다. 지난 더블컨펌 기록은 내 조건식과 AI 종가가 조건식 저장 당시 겹쳤다는 뜻입니다. 분홍봉 순위와 점수는 바뀌지 않습니다.</p>
        <ol>
          <li>분홍봉 찾기 전체에서 당일 NXT 장전 거래가 확인된 종목을 봅니다. 직전 7일 경보와 +29.5% 이상 급등은 제외합니다. V5 통과 여부와 별개입니다.</li>
          <li>직전 최대 249거래일 고가보다 5% 이상 낮은 후보 중 상승률 1위를 고릅니다. 같으면 거래대금이 큰 순, 종목코드 오름차순입니다.</li>
          <li>위쪽 매물 비중이 10% 이상이면 그날은 보류합니다. 차순위로 바꾸지 않습니다. 평균가 이격 +3% 이상은 주의 표시입니다.</li>
        </ol>
        <p>위쪽 매물 비중은 직전 최대 250거래일 중 대표가가 신호가보다 높고 +15% 이내인 날의 거래량 비율입니다. 대표가는 고가·저가·종가의 평균이며, 실제 매도 대기 수량과 다릅니다.</p>
        <p>신호가는 15시 08분 전에 끝난 마지막 정규장 1분봉 종가입니다. 평균가 이격은 당일 해당 시점까지 1분봉 종가를 거래량으로 가중한 평균 대비 등락률입니다. V5 조회 시세와 다를 수 있습니다.</p>
        <div class="pm-calc"><label for="pm-buy">실제 매수 단가(원)<input id="pm-buy" inputmode="decimal" autocomplete="off" placeholder="예) 14,090"></label>
          <div><span>+4% 지정가</span><output for="pm-buy" id="pm-goal" aria-live="polite">—</output></div></div>
        <p>종가 매수 다음 날부터 최대 5거래일 동안 NXT 장전(08:00~08:50)과 정규장에서 확인합니다. 세금·수수료 전 일반 주식 호가로 올립니다. 가격이 닿아도 체결이 보장되지는 않습니다.</p>
      </details>
    </div>
    <script type="application/json" id="pink-manual-data">{payload}</script>
    <script>{script}</script>"""


def manual_metrics(row):
    m = row.get('manual')
    if not isinstance(m, dict):
        m = {}
    over = m.get('over15') if m else row.get('over15')
    gap = m.get('gap')
    over_text = fmt(over, '.2f', '%')
    gap_text = pct(gap)
    if over_text == '10.00%' and over < 10:
        over_text = '10% 미만'
    if gap_text == '+3.00%' and gap < 3-1e-8:
        gap_text = '+3% 미만'
    at = str(m.get('at') or '')
    clock = '15:' + at[2:] + ' 봉' if re.fullmatch('150[0-7]', at) else '조회 시점'
    return f"""<div class="pm-pair" aria-label="수동 검토 지표">
      <span>위쪽 매물 <b>{over_text}</b></span>
      <span>평균가 이격 <b>{gap_text}</b></span>
      <small>{clock}</small></div>"""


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
    return f"""<article class="pk-stock {grade}" data-pink-code="{code}">
      <div class="pk-id"><span>{status}</span> {code}</div>
      <div class="pk-name"><h3>{title}</h3><b>{esc(score_label)}</b></div>
      <div class="pk-quote">{price} <b class="{tone}">{pct(chg)}</b></div>
      {manual_metrics(row)}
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


def exit_panel(data):
    payload = json.dumps(data or {}, ensure_ascii=False, separators=(',', ':')).replace('<', '\\u003c')
    script = (HERE / 'pink_exit.js').read_text(encoding='utf-8')
    return f"""<div id="pink-exit" class="px" role="region" aria-labelledby="px-title">
      <div class="px-head">
        <div><h3 id="px-title">매도 확인</h3><span id="px-stamp"></span></div>
        <button type="button" id="px-help" aria-controls="px-guide" aria-expanded="false">매도 기준</button>
      </div>
      <div id="px-guide" hidden>
        <p>매수 다음 거래일부터 5거래일을 셉니다. 첫 기준은 신호일 정규장 종가입니다. 실제 매수가를 저장하면 모든 날짜의 목표가를 다시 계산합니다.</p>
        <ol>
          <li><b>기본</b>은 장전과 정규장 모두 첫날 +4%입니다. 2~5일째는 전일 종가가 매수가보다 낮을 때에만 공통·7조건 단독은 +2%, V5 단독은 +3%입니다. 매수가 이상으로 회복하면 +4%로 돌아갑니다. 두 순위 밖은 +4% 비교용입니다.</li>
          <li><b>장전 +10% · 09:30 판단</b>은 매일 장전 +10%, 정규장 +4%입니다. 09:30 직전 가격이 매수가 미만일 때만 09:30부터 마감까지 +3%로 바꾸는 기준입니다. 이 가격은 직접 확인하세요.</li>
          <li><b>장전 +10% · 오전만</b>은 매일 장전 +10%, 정규장은 09:30 전까지 +4%입니다. 전날 종가가 매수가 미만이면 다음 날 정규장만 +3%입니다. 미체결 주문을 걷고 다음 거래일에 다시 확인합니다.</li>
          <li><b>기존 기준</b>은 신호 평균가 이격 +3% 이상, 첫날 정규장 +4% 미도달과 종가 하락, 장전 미도달 확인 후 둘째 날부터 +3%입니다. 1~4일째 종가가 5일선을 이탈하면 다음 장전 후 정규장 시가에 남은 수량을 확인합니다.</li>
        </ol>
        <p>장전은 NXT 거래 가능일의 08:00~08:50만 해당합니다. 그 외에는 정규장만 보세요. 오전 주문과 09:30 판단은 지연 개장일에 적용하지 않습니다. 마지막 날 남은 수량은 종가 정리 가정입니다.</p>
        <p>비용을 빼기 전 호가로 올림합니다. 고가 도달로 체결을 확정하지 않습니다. 기록은 정기 배포 때 갱신되며 매수가와 완료 표시는 이 기기에만 저장됩니다.</p>
      </div>
      <div class="px-choices">
        <label>신호일<select id="px-date" aria-label="매도표에서 볼 신호일"><option value="">모든 신호일</option></select></label>
        <label>매도 방식<select id="px-mode" aria-label="매도 목표 계산 방식">
          <option value="base">기본 · 전일 종가 기준</option>
          <option value="nx">장전 +10% · 09:30 판단</option>
          <option value="am">장전 +10% · 오전만</option>
          <option value="legacy">기존 기준 · 이격과 5일선</option>
        </select></label>
      </div>
      <p class="px-rule" id="px-rule"></p>
      <div id="px-tabs" role="group" aria-label="확인할 매도 조건"></div>
      <p class="px-caption" id="px-info"></p>
      <div id="px-list"></div>
      <button type="button" id="px-more" hidden>더 보기</button>
      <p class="px-foot" id="px-feedback" role="status"></p>
    </div>
    <script type="application/json" id="pink-exit-data">{payload}</script>
    <script>{script}</script>"""


def render(data, exit_data=None):
    days = data.get('days') or []
    if not days:
        return f'<section class="pk"><h2>분홍봉 찾기</h2><p>아직 표시할 정기 조회 기록이 없습니다.</p>{rank_panel([])}{manual_panel(None)}{exit_panel(exit_data)}</section>'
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
    <p class="pk-note">{notice} 자동 주문 없음.
      <button id="px-jump" type="button" aria-controls="pink-exit">매도 확인 ↓</button></p>
    <div class="pk-stats"><span>검색 <b>{len(d['rows'])}</b></span><span>V5 통과 <b>{len(picked)}</b></span><span>V5 제외 <b>{len(out)}</b></span></div>
    {rank_panel(days)}
    {manual_panel(d)}
    {exit_panel(exit_data)}
    <div class="pk-grid"><div class="pk-main">
      <h3>V5 통과 종목 <small>3점 이상 45% · 2점 22.5%</small></h3>{show(picked) or empty}
      <h3>V5 제외 사유 <small>{len(out)}종목</small></h3>{show(out) or '<p class="pk-note">제외 종목 없음</p>'}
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
        try:
            from src import pink_exit
            prices = pink_exit.snapshot(data.get('days') or [], datetime.now(KST),
                                        reader=pink_exit.read_daily, cache=pink_exit.CACHE)
        except Exception as exc:
            logging.warning('분홍봉 매도 시세 표시 보류 (%s)', type(exc).__name__)
            prices = None
        html = render(data, exit_data=prices)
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
