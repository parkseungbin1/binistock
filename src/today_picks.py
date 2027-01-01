"""첫 화면 '🏆 오늘의 매수 후보' 상자 (화면 전용, 매매 로직과 무관).

매매봇 dashboard_client._assemble_trading_plan 과 같은 순서로 보여 준다.
- 종가 자리 1개: 종가 카드 + 조건식 카드를 종목코드로 합치고(겹치면 👑더블컨펌, 점수는 큰 쪽)
  점수 → 수급 등급 순으로 정렬, 점수 컷·필터 관망·섹터 중복을 건너뛴 첫 종목 = 매수 예정, 다음 2개 = 대체
- 스윙 자리 2개: 웹 스윙 경합 TOP3, 점수 컷·종가 1위와 섹터 중복을 건너뛴 2개 = 매수 예정, 다음 1개 = 대체
- 쉬는 날(시장 안전·지수·야간 일정·금요일)에도 순위는 흐리게 보여 준다(투명 공개).
주의: 봇이 읽는 theme-closing/theme-condition/theme-swing·rec-card 클래스와 'AI 리스크 N점' 글자를 쓰지 않는다.
"""
import html
import re

try:
    from src.closing_filters import MIN_SCORE as _BASE_CL  # 봇 종가 컷오프 단일 기준 연동
except Exception:
    _BASE_CL = 80

_GENERIC_SECTORS = ('', '주도주', '기타', '미분류', '종가베팅', '스윙 주도주', '우량스윙주')
_SUP_PRIO = {'S+': 6, 'S': 5, 'A': 4, 'B': 3, 'N': 2, 'C': 1, 'WARN': 0, 'DANGER': -1}
_BASE_SW = 85
_MAX_ROWS = 5


def _cuts(risk):
    """봇 config.get_effective_min_scores 와 같은 4단계 (종가 컷, 스윙 컷). None = 그 트랙 쉼."""
    if risk <= 40:
        return _BASE_CL, 82
    if risk <= 60:
        return _BASE_CL, _BASE_SW
    if risk <= 70:
        return 95, None
    return None, None


def fetch_index_states():
    """코스피·코스닥 (5/20 데드크로스, 20일선 아래, 60일선 아래) — 매매봇 _is_index_below_ma(20·60) · _is_both_indices_dead_cross()와 같은 공식"""
    try:
        import re as _re
        import requests as _req
        states = {}
        for _sym in ('KOSPI', 'KOSDAQ'):
            _url = f"https://fchart.stock.naver.com/sise.nhn?symbol={_sym}&timeframe=day&count=62&requestType=0"
            _r = _req.get(_url, timeout=4, headers={'User-Agent': 'Mozilla/5.0'})
            if _r.status_code != 200:
                return None
            _closes = []
            for _row in _re.findall(r'data="([^"]+)"', _r.text):
                _parts = _row.split('|')
                if len(_parts) >= 5 and _parts[4].replace('.', '', 1).isdigit():
                    _closes.append(float(_parts[4]))
            if len(_closes) < 60:
                return None
            _ma5 = sum(_closes[-5:]) / 5.0
            _ma20 = sum(_closes[-20:]) / 20.0
            _ma60 = sum(_closes[-60:]) / 60.0
            states[_sym] = (_ma5 < _ma20, _closes[-1] < _ma20, _closes[-1] < _ma60)
        return states
    except Exception:
        return None


def index_reasons(states):
    """generate_web._fetch_index_states 결과 → (코스닥 20일선 아래 여부, 스윙 쉼 사유). 실패(None)면 (None, '')
    스윙 사유 규칙은 generate_web._build_index_badges 와 같음 (20일선 → 60일선 → 쌍데드크로스 순)."""
    if not states:
        return None, ''
    names = (('KOSPI', '코스피'), ('KOSDAQ', '코스닥'))
    below20 = [n for s_, n in names if states[s_][1]]
    below60 = [n for s_, n in names if states[s_][2]]
    if below20:
        why = f"{'·'.join(below20)} 20일선 아래"
    elif below60:
        why = f"{'·'.join(below60)} 60일선 아래"
    elif states['KOSPI'][0] and states['KOSDAQ'][0]:
        why = '양대 지수 5/20 데드크로스'
    else:
        why = ''
    return bool(states['KOSDAQ'][1]), why


def _sec(p):
    s = str(p.get('sector') or '').strip()
    return '' if s in _GENERIC_SECTORS else s


def _score(p):
    try:
        return int(round(float(p.get('score', 0) or 0)))
    except (TypeError, ValueError):
        return 0


def _pick_rows(items, need):
    """매수·대체(need개)는 반드시 넣고, 그 위 순위의 막힌 종목은 남는 칸(최대 5줄)만큼."""
    elig = [r for r in items if r['kind'] in ('buy', 'alt', 'off')][:need]
    if not elig:
        return items[:3]
    last = elig[-1]['rank']
    above = [r for r in items if r['kind'] == 'blocked' and r['rank'] < last]
    keep = {id(r) for r in elig} | {id(r) for r in above[:max(0, _MAX_ROWS - len(elig))]}
    for r in items:  # 1·2·3위는 항상 보이게 3줄까지 채움
        if len(keep) >= 3:
            break
        keep.add(id(r))
    return [r for r in items if id(r) in keep]


def build_today_plan(closing, condition, swing, risk, kosdaq_below20=None, swing_index_why='',
                     event=None, weekday=0, closing_ready=True):
    try:
        r = int(round(float(risk)))
    except (TypeError, ValueError):
        r = 50
    safety = 100 - r
    cut_cl, cut_sw = _cuts(r)
    rank_cut_cl = cut_cl if cut_cl is not None else _BASE_CL
    rank_cut_sw = cut_sw if cut_sw is not None else _BASE_SW
    countertrend = 60 < r <= 70
    ev = event or {}
    detected = ev.get('detected_events') or []

    closing_off, swing_off, notes = [], [], []
    if cut_cl is None:
        closing_off.append(f'시장 안전 {safety}점 (30점 미만은 전면 쉼)')
        swing_off.append(f'시장 안전 {safety}점 (30점 미만은 전면 쉼)')
    elif countertrend:
        notes.append(f'시장 안전 {safety}점: 종가는 95점↑ 1종목만 소액(30%)')
        swing_off.append(f'시장 안전 {safety}점 (40점 미만은 스윙 쉼)')
    if kosdaq_below20:
        closing_off.append('코스닥 20일선 아래')
    if swing_index_why:
        swing_off.append(swing_index_why)
    if weekday in (5, 6):
        closing_off.append('주말 휴장')
        swing_off.append('주말 휴장')
    elif weekday == 4:
        if detected or ev.get('level') == 'RED':
            why = f"금요일 · 주요 일정({ev.get('status_message') or '일정 위험'})"
            closing_off.append(why)
            swing_off.append(why)
        elif r > 40:
            why = f'금요일 · 시장 안전 {safety}점 < 60점'
            for lst in (closing_off, swing_off):
                if not any(x.startswith('시장 안전') for x in lst):  # 같은 이유 중복 표시 방지
                    lst.append(why)
    elif ev.get('level') == 'RED':
        why = f"오늘 밤 큰 경제지표 ({ev.get('status_message') or 'CPI·FOMC 등'})"
        closing_off.append(why)
        swing_off.append(why)
    elif ev.get('level') == 'YELLOW':
        notes.append('오늘 밤 주요 지표 → 투자금 절반')

    # ── 종가 자리: 종가 + 조건식 합침 (봇과 같은 순서: 종가 먼저, 조건식 뒤 → 안정 정렬)
    merged, order = {}, []
    for p in (closing or []) if closing_ready else []:
        c = str(p.get('code', '')).strip()
        if not c or c in merged:
            continue
        d = dict(p)
        d['_src'] = '🎯AI종가'
        merged[c] = d
        order.append(c)
    for p in (condition or []) if closing_ready else []:
        c = str(p.get('code', '')).strip()
        if not c:
            continue
        if c in merged:
            e = merged[c]
            e['score'] = max(_score(e), _score(p))
            e['_src'] = '👑더블컨펌'
            if p.get('gap_d5_block') and not e.get('gap_d5_block'):
                e['gap_d5_block'] = p['gap_d5_block']
            if not e.get('supply_grade') and p.get('supply_grade'):
                e['supply_grade'] = p['supply_grade']
            # 더블컨펌 병합 시 조건식 측 태그(⚠️고점수급주의 등) 누락 방지 (2026-12-18)
            if p.get('tags'):
                e['tags'] = list(dict.fromkeys(list(e.get('tags') or []) + list(p.get('tags') or [])))
        else:
            d = dict(p)
            d['_src'] = '🎯조건식'
            merged[c] = d
            order.append(c)
    _is_ov = lambda x: any('고점수급주의' in str(t) for t in (x.get('tags') or []))
    cands = sorted(
        (merged[c] for c in order),
        key=lambda x: (
            1 if _score(x) >= rank_cut_cl else 0,
            _SUP_PRIO.get(str(x.get('supply_grade') or 'N'), 2) if _score(x) >= rank_cut_cl else 0,
            (0 if _is_ov(x) else 1) if _score(x) >= rank_cut_cl else 0,
            _score(x),
        ),
        reverse=True,
    )

    cl_items, used_sec, n_ok, first_sec = [], set(), 0, ''
    alt_need = 0 if countertrend else 2
    for i, p in enumerate(cands, 1):
        sc, sec = _score(p), _sec(p)
        row = dict(rank=i, code=p.get('code'), name=p.get('name', ''), score=sc, src=p['_src'], sector=p.get('sector', ''),
                   change_pct=p.get('change_pct'), kind='blocked', status='')
        if p.get('gap_d5_block'):
            row['status'] = '⏸️ 필터 관망'
            row['detail'] = re.sub(r'\s*\([^)]*\)', '', str(p['gap_d5_block'])).strip()
        elif sc < rank_cut_cl:
            row['status'] = f'⏸️ {rank_cut_cl}점 미달'
        elif p.get('is_sub_threshold'):
            row['status'] = '⏸️ 관망 (조건 미달)'
        elif sec and sec in used_sec:
            row['status'] = f'🛡️ 섹터 중복 ({sec})'
        elif n_ok > alt_need:
            row['status'] = '대기'
        else:
            if closing_off:
                row['kind'], row['status'] = 'off', ('💤 쉬는 날 (원래 1위)' if n_ok == 0 else f'💤 쉬는 날 (대체 {n_ok})')
            elif n_ok == 0:
                row['kind'], row['status'] = 'buy', '✅ 매수 예정' + (' (소액)' if countertrend else '')
            else:
                row['kind'], row['status'] = 'alt', f'대체 {n_ok}순위'
            if n_ok == 0:
                first_sec = sec
            n_ok += 1
            if sec:
                used_sec.add(sec)
        cl_items.append(row)
    cl_rows = _pick_rows([x for x in cl_items if x['status'] != '대기'], 1 + alt_need)

    # ── 스윙 자리 2개 (웹 경합 TOP3), 종가 1위 섹터와 중복 금지
    sw_items, n_sw = [], 0
    sw_sec = {first_sec} - {''}
    for i, p in enumerate((swing or [])[:3], 1):
        sc, sec = _score(p), _sec(p)
        row = dict(rank=i, code=p.get('code'), name=p.get('name', ''), score=sc,
                   src='📉눌림' if p.get('from_pullback') else '🌊스윙',
                   sector=p.get('sector', ''), change_pct=p.get('change_pct'), kind='blocked', status='')
        if sc < rank_cut_sw or p.get('is_sub_threshold'):
            row['status'] = f'⏸️ {rank_cut_sw}점 미달' if sc < rank_cut_sw else '⏸️ 관망 (조건 미달)'
        elif sec and sec in sw_sec:
            row['status'] = f'🛡️ 섹터 중복 ({sec})'
        else:
            if swing_off:
                row['kind'], row['status'] = 'off', '💤 쉬는 날'
            elif n_sw < 2:
                row['kind'], row['status'] = 'buy', '✅ 매수 예정'
            else:
                row['kind'], row['status'] = 'alt', '대체 1순위'
            n_sw += 1
            if sec:
                sw_sec.add(sec)
        sw_items.append(row)

    return dict(closing_rows=cl_rows, swing_rows=_pick_rows(sw_items, 3), closing_off=closing_off, swing_off=swing_off,
                notes=notes, closing_wait=not closing_ready, safety=safety, cut_cl=cut_cl, cut_sw=cut_sw)


_KIND_STYLE = {'buy': '#34d399', 'alt': '#93c5fd', 'off': '#94a3b8', 'blocked': '#fbbf24'}


def _row_html(r, track):
    chg = r.get('change_pct')
    try:
        chg_s = f" · {float(chg):+.1f}%" if chg not in (None, '') else ''
    except (TypeError, ValueError):
        chg_s = ''
    dim = '' if r['kind'] in ('buy', 'alt') else ' tp-dim'
    detail = f'<span class="tp-sub tp-why">{html.escape(r["detail"])}</span>' if r.get('detail') else ''
    sec = html.escape(str(r.get('sector') or ''))
    sources = {'🎯조건식':'condition', '🎯AI종가':'closing', '👑더블컨펌':'closing condition',
               '🌊스윙':'swing', '📉눌림':'pullback'}.get(r['src'], '')
    return (
        f'<div class="tp-row{dim}" data-tpcode="{html.escape(str(r.get("code") or ""))}" '
        f'data-tpkind="{r["kind"]}" data-tpsrc="{sources}" onclick="tpGo(\'{track}\')">'
        f'<span class="tp-rank">{r["rank"]}</span>'
        f'<span class="tp-main"><b>{html.escape(str(r["name"]))}</b> <span class="tp-src">{r["src"]}</span>'
        f'<span class="tp-sub">{r["score"]}점{chg_s}{" · " + sec if sec else ""}</span>'
        f'{detail}</span>'
        f'<span class="tp-st" style="color:{_KIND_STYLE[r["kind"]]};">{html.escape(r["status"])}</span>'
        '</div>'
    )


def render_today_box_html(plan, ref_label, closing_track='closing', today=''):
    p = plan
    cl_off, sw_off = p['closing_off'], p['swing_off']
    if cl_off and sw_off:
        reasons = list(dict.fromkeys(cl_off + sw_off))
        title = '주말 휴장' if '주말 휴장' in reasons else '종가·스윙 쉬는 날'
        rules = ''.join(f'<li>{html.escape(msg)}</li>' for msg in reasons + p['notes'] if msg != title)
        more = f'<details><summary>판정 근거</summary><ul>{rules}</ul></details>' if rules else ''
        head = f'<div class="tp-off tp-paused"><b>{title}</b><span>자동 매수 없음</span>{more}</div>'
    else:
        head = ''
        if cl_off:
            head += f'<div class="tp-off">🚫 종가 쉼 · {html.escape(" · ".join(cl_off))}</div>'
        if sw_off:
            head += f'<div class="tp-off">🚫 스윙 쉼 · {html.escape(" · ".join(sw_off))}</div>'
    if p['notes'] and not (cl_off and sw_off):
        head += f'<div class="tp-note-line">⚠️ {html.escape(" · ".join(p["notes"]))}</div>'

    if p['closing_wait'] and cl_off:
        cl_body = '<div class="tp-empty">종가 매수 쉬는 날</div>'
    elif p['closing_wait']:
        cl_body = '<div class="tp-empty">⏳ 오늘 종가 후보는 <b>15:10</b>에 확정됩니다</div>'
    elif p['closing_rows']:
        cl_body = ''.join(_row_html(r, 'condition' if r['src'] == '🎯조건식' else closing_track) for r in p['closing_rows'])
    else:
        cl_body = '<div class="tp-empty">오늘 종가 후보 없음</div>'
    sw_body = ''.join(_row_html(r, 'swing') for r in p['swing_rows']) if p['swing_rows'] else '<div class="tp-empty">오늘 스윙 후보 없음</div>'
    any_buy = any(r['kind'] == 'buy' for r in p['closing_rows'] + p['swing_rows'])
    buys = [r['name'] for r in p['closing_rows'] + p['swing_rows'] if r['kind'] == 'buy']
    if buys:
        mini = '· 매수 예정 ' + ', '.join(str(b) for b in buys)
    elif cl_off and sw_off:
        mini = '· 오늘은 쉬는 날'
    else:
        mini = '· 매수 예정 종목 없음'
    border = '#34d399' if any_buy else '#fbbf24'

    return f"""
<style>
.today-box {{ margin: 10px 0 14px; border: 1px solid {border}; border-radius: 14px; padding: 12px 14px 8px; background: rgba(15,23,42,0.85); }}
.today-box .tp-title {{ font-weight: 800; font-size: 1.2rem; }}
.today-box .tp-when {{ font-size: 0.84rem; color: #94a3b8; font-weight: 400; margin-left: 6px; }}
.today-box .tp-note {{ font-size: 0.84rem; color: #94a3b8; margin: 2px 0 8px; }}
.today-box .tp-off {{ background: rgba(127,29,29,0.35); border: 1px solid rgba(248,113,113,0.45); color: #fecaca; border-radius: 8px; padding: 6px 9px; font-size: 0.9rem; margin: 4px 0; }}
.today-box .tp-note-line {{ color: #fde68a; font-size: 0.88rem; margin: 4px 0; }}
.today-box .tp-paused {{ display:flex;align-items:center;gap:5px 12px;flex-wrap:wrap }}
.today-box .tp-paused details {{ margin-left:auto }}
.today-box .tp-paused details[open] {{ flex-basis:100% }}
.today-box .tp-paused summary {{ cursor:pointer }}
.today-box .tp-paused ul {{ margin:4px 0 1px;padding-left:18px }}
.today-box .tp-cols {{ display: grid; grid-template-columns: 1fr 1fr; gap: 12px; }}
.today-box .tp-sec {{ font-size: 0.92rem; color: #94a3b8; font-weight: 700; margin: 8px 0 4px; }}
.today-box .tp-row {{ display: flex; align-items: center; gap: 8px; background: rgba(2,6,23,0.55); border: 1px solid rgba(148,163,184,0.25); border-radius: 10px; padding: 9px 12px; margin: 6px 0; cursor: pointer; }}
.today-box .tp-row:hover {{ border-color: #60a5fa; }}
.today-box .tp-dim {{ opacity: 0.55; }}
.today-box .tp-rank {{ font-weight: 800; color: #fbbf24; font-size: 1.05rem; width: 22px; text-align: center; }}
.today-box .tp-main {{ flex: 1; min-width: 0; font-size: 1.0rem; }}
.today-box .tp-src {{ font-size: 0.82rem; color: #cbd5e1; white-space: nowrap; }}
.today-box .tp-why {{ color: #fbbf24; }}
.today-box .tp-mini {{ display: none; font-size: 0.9rem; color: #cbd5e1; font-weight: 600; margin-left: 6px; }}
.today-box .tp-tog {{ float: right; font-size: 0.84rem; color: #60a5fa; cursor: pointer; font-weight: 600; }}
.today-box.tp-collapsed .tp-cols, .today-box.tp-collapsed .tp-note, .today-box.tp-collapsed .tp-off, .today-box.tp-collapsed .tp-note-line {{ display: none; }}
.today-box.tp-collapsed .tp-mini {{ display: inline; }}
.today-box.tp-collapsed {{ padding-bottom: 10px; }}
.today-box .tp-sub {{ display: block; font-size: 0.84rem; color: #94a3b8; }}
.today-box .tp-st {{ font-size: 0.86rem; font-weight: 700; text-align: right; white-space: nowrap; }}
.today-box .tp-empty {{ font-size: 0.9rem; color: #94a3b8; padding: 6px 2px; }}
.today-box .tp-realbar {{ font-size: 0.84rem; color: #94a3b8; margin: 6px 0 2px; }}
.today-box .tp-realbtn {{ color: #60a5fa; cursor: pointer; font-weight: 700; margin-right: 8px; }}
.today-box .tp-realform {{ display: none; margin-top: 4px; }}
.today-box .tp-realform input[type=password] {{ padding: 4px 8px; border-radius: 6px; border: 1px solid #334155; background: #0f172a; color: #f8fafc; font-size: 0.8rem; width: 150px; }}
.today-box .tp-real {{ display: inline-block; margin-left: 6px; font-size: 0.78rem; font-weight: 800; color: #052e16; background: #34d399; border-radius: 6px; padding: 1px 6px; }}
.today-box.tp-collapsed .tp-realbar {{ display: none; }}
@media (max-width: 760px) {{ .today-box .tp-cols {{ grid-template-columns: 1fr; gap: 0; }}
  .today-box .tp-title {{ font-size: 1.05rem; }} .today-box .tp-main {{ font-size: 0.9rem; }} .today-box .tp-rank {{ font-size: 0.95rem; }}
  .today-box .tp-sec {{ font-size: 0.82rem; }} .today-box .tp-when, .today-box .tp-note, .today-box .tp-sub, .today-box .tp-st, .today-box .tp-tog, .today-box .tp-realbar {{ font-size: 0.76rem; }}
  .today-box .tp-src {{ font-size: 0.74rem; }} .today-box .tp-mini, .today-box .tp-empty, .today-box .tp-off {{ font-size: 0.82rem; }} .today-box .tp-note-line {{ font-size: 0.8rem; }}
  .today-box .tp-row {{ padding: 7px 10px; margin: 5px 0; }} }}
body.light-mode .today-box {{ background: #fff; }}
body.light-mode .today-box .tp-row {{ background: #f8fafc; }}
</style>
<section class="today-box" id="today-box" data-today="{html.escape(today)}" aria-label="오늘의 매수 후보">
  <div class="tp-title">🏆 오늘의 매수 후보<span class="tp-when">{html.escape(ref_label)}</span><span class="tp-mini">{html.escape(mini)}</span><span class="tp-tog" onclick="tpToggle()">접기/펼치기</span></div>
  <div class="tp-note">분홍봉은 수동 검토용입니다. 과거 7조건과 V5에 함께 들면 공통으로 표시하고, 컨펌 수는 분홍봉을 한 곳으로 셉니다. 종가와 스윙은 봇 순서대로 표시하며 거래일 15:20에 가격과 필터를 다시 확인합니다.</div>
  {head}
  <div id="tp-pink" role="group" aria-label="분홍봉 우선 검토">
    <div class="tpf-head"><strong>분홍봉</strong><span id="tpf-mode">수동 검토</span>
      <button type="button" aria-label="분홍봉 상세 보기" onclick="switchRecTrack('pink', null, true)">상세 보기 ›</button>
    </div>
    <div id="tpf-stamp" role="status">정기 조회 대기</div>
    <div id="tpf-rows"></div>
  </div>
  <div class="tp-cols">
    <div><div class="tp-sec">🎯 종가 자리 1개 (종가 + 조건식 경합)</div>{cl_body}</div>
    <div><div class="tp-sec">🌊 스윙 자리 2개</div>{sw_body}</div>
  </div>
  <div class="tp-realbar"><span class="tp-realbtn" onclick="tpRealAsk()">🔒 실제 체결 보기</span><span id="tp-real-msg"></span>
    <div class="tp-realform" id="tp-real-form"><input id="tp-real-pw" type="password" autocapitalize="off" autocorrect="off" autocomplete="current-password" spellcheck="false" placeholder="손익 캘린더 비밀번호" onkeydown="if(event.key==='Enter') tpRealLoad();" />
      <label style="margin-left:6px;"><input id="tp-real-rem" type="checkbox" checked /> 이 기기에서 기억</label>
      <span class="tp-realbtn" style="margin-left:6px;" onclick="tpRealLoad()">확인</span></div></div>
</section>
<script>
var TP_MAIN = ['closing', 'swing', 'condition'];
function tpToggle() {{ var b = document.getElementById('today-box'); if (b) b.classList.toggle('tp-collapsed'); }}
document.addEventListener('click', function(e) {{
  var t = e.target.closest ? e.target.closest('[data-track]') : null;
  var b = document.getElementById('today-box');
  if (!t || !b || t.closest('#today-box')) return;
  if (TP_MAIN.indexOf(t.getAttribute('data-track')) >= 0) b.classList.remove('tp-collapsed'); else b.classList.add('tp-collapsed');
}});
var TP_RAW = 'https://raw.githubusercontent.com/parkseungbin1/binistock/main/data/live_buys.json';
async function tpDecrypt(b64, pw) {{
  if (!window.crypto || !window.crypto.subtle) throw new Error('HTTPS 환경에서만 볼 수 있습니다.');
  var bin = atob(b64), raw = new Uint8Array(bin.length);
  for (var i = 0; i < bin.length; i++) raw[i] = bin.charCodeAt(i);
  var salt = raw.slice(0, 16), nonce = raw.slice(16, 32), tag = raw.slice(32, 64), ct = raw.slice(64);
  var km = await crypto.subtle.importKey('raw', new TextEncoder().encode(pw), 'PBKDF2', false, ['deriveBits']);
  var dk = new Uint8Array(await crypto.subtle.deriveBits({{name: 'PBKDF2', salt: salt, iterations: 100000, hash: 'SHA-256'}}, km, 512));
  var mk = await crypto.subtle.importKey('raw', dk.slice(32, 64), {{name: 'HMAC', hash: 'SHA-256'}}, false, ['verify']);
  var mi = new Uint8Array(32 + ct.length); mi.set(salt, 0); mi.set(nonce, 16); mi.set(ct, 32);
  if (!(await crypto.subtle.verify('HMAC', mk, tag, mi))) throw new Error('비밀번호가 일치하지 않습니다.');
  var pt = new Uint8Array(ct.length), bi = new Uint8Array(52); bi.set(dk.slice(0, 32), 0); bi.set(nonce, 32);
  var dv = new DataView(bi.buffer);
  for (var off = 0, c = 0; off < ct.length; off += 32, c++) {{
    dv.setUint32(48, c, false);
    var blk = new Uint8Array(await crypto.subtle.digest('SHA-256', bi));
    for (var j = 0; j < 32 && off + j < ct.length; j++) pt[off + j] = ct[off + j] ^ blk[j];
  }}
  return new TextDecoder('utf-8').decode(pt);
}}
function tpRealMsg(t) {{ var m = document.getElementById('tp-real-msg'); if (m) m.textContent = t; }}
function tpApplyReal(o) {{
  var b = document.getElementById('today-box'); if (!b) return;
  b.querySelectorAll('.tp-real').forEach(function(e) {{ e.remove(); }});
  var today = b.getAttribute('data-today') || '';
  var when = (o.updated_at || '').slice(11, 16);
  var f0 = document.getElementById('tp-real-form'); if (f0) f0.style.display = 'none';
  if (!o.date || (today && o.date !== today)) {{ tpRealMsg('✅ 비밀번호 확인됨 · 오늘 봇 매수 기록은 아직 없음 (봇은 15:20~15:25에 사고 기록을 올립니다. 마지막 기록 ' + String(o.date || '-').slice(5) + ' ' + (o.buys || []).length + '종목)'); return; }}
  var buys = o.buys || [], extra = [];
  buys.forEach(function(x) {{
    var rows = b.querySelectorAll('.tp-row[data-tpcode="' + x.code + '"]');
    if (!rows.length) {{ extra.push(x.name + (x.track === 'SWING_TREND' ? '(스윙)' : '(종가)')); return; }}
    rows.forEach(function(r) {{ var s = document.createElement('span'); s.className = 'tp-real'; s.textContent = '🤖 실제 체결'; var m = r.querySelector('.tp-main b'); (m || r).after(s); }});
  }});
  if (!buys.length) tpRealMsg('🤖 오늘 봇 체결 없음 (' + when + ' 기준)');
  else tpRealMsg('🤖 오늘 봇 체결 ' + buys.length + '종목 (' + when + ' 기준)' + (extra.length ? ' · 후보 밖: ' + extra.join(', ') : ''));
  var f = document.getElementById('tp-real-form'); if (f) f.style.display = 'none';
}}
function tpRealAsk() {{ var f = document.getElementById('tp-real-form'); if (f) {{ f.style.display = 'block'; var i = document.getElementById('tp-real-pw'); if (i) i.focus(); }} }}
async function tpRealLoad(saved) {{
  var auto = typeof saved === 'string';
  var inp = document.getElementById('tp-real-pw');
  var pw = auto ? saved : (inp ? inp.value.trim() : '');
  if (!pw) {{ tpRealMsg('비밀번호를 입력해 주세요.'); return; }}
  tpRealMsg('확인 중...');
  try {{
    var r = await fetch(TP_RAW + '?t=' + Date.now(), {{cache: 'no-store'}});
    if (!r.ok) {{ tpRealMsg('🤖 봇 체결 기록 파일이 아직 없습니다.'); return; }}
    var j = JSON.parse(await r.text());
    var o = JSON.parse(await tpDecrypt(j.payload, pw));
    if (!auto) {{ var rem = document.getElementById('tp-real-rem'); if (rem && rem.checked) {{ try {{ localStorage.setItem('binistock_pnl_pw', pw); }} catch (e) {{}} }} }}
    tpApplyReal(o);
  }} catch (e) {{
    if (auto) {{ try {{ localStorage.removeItem('binistock_pnl_pw'); }} catch (_) {{}} tpRealMsg(''); }}
    else tpRealMsg('❌ ' + (e.message || '확인 실패'));
  }}
}}
document.addEventListener('DOMContentLoaded', function() {{
  try {{ var sp = localStorage.getItem('binistock_pnl_pw'); if (sp) tpRealLoad(sp); }} catch (e) {{}}
}});
function tpGo(track) {{
  var btn = document.querySelector('.nav-big-btn[data-track="' + track + '"]') || document.querySelector('[data-track="' + track + '"]');
  if (btn && typeof switchRecTrack === 'function') {{ switchRecTrack(track, btn, true); }}
}}
</script>
"""
