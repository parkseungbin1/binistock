"""종가베팅 필터: 상승끼 제외 + 5일선 이격 (2026-12-11, 매매봇 src/closing_filters.py 와 같은 계산)

- 상승끼 부족: 과거 224거래일 동안 +5% 이상 오른 날의 다음 날 시가 갭 평균이 마이너스 (그런 날 2번 이상)
- 5일선 이격: 현재가 / (직전 4거래일 종가 + 현재가)/5 - 1 > 12% (하락장도 12%, 2026-12-13 6/4→8/6, 12-16 하락장 6→8, 12-17 8→10, 12-18 10→12)
- 20일선 이격 (2026-12-18 추가): 현재가 / 20일선 - 1 > 20% 이면 제외 (CLOSING_D20_MAX_PCT, 0이면 끔)
- 추세 (2026-12-11 추가): 현재가가 5일선 아래이거나 120일선 아래면 제외 (85점 1건 +0.52% → +0.70%, 4개 연도 모두 개선)

일봉은 야후 정규장을 먼저 쓰고, 막히면 네이버 일봉으로 대신 계산. 둘 다 실패하면 status='error'(표시 없이 통과, 최종 판단은 매매봇 15:20 관문).
끄기: 환경변수 CLOSING_FILTER_GAP_D5=false
"""
import json
import os
import re
import threading
import urllib.request
from datetime import datetime, timedelta, timezone

KST = timezone(timedelta(hours=9))
UA = {'User-Agent': 'Mozilla/5.0'}
ENABLED = os.getenv('CLOSING_FILTER_GAP_D5', 'true').lower() == 'true'
MIN_SCORE = int(os.getenv('CLOSING_MIN_SCORE', '80'))   # 종가 카드 기준 점수 (2026-12-14 85→80, 봇 MIN_CLOSING_AI_SCORE와 같음)
D5_MAX_PCT = float(os.getenv('CLOSING_D5_MAX_PCT', '12.0'))
D5_MAX_PCT_BEAR = float(os.getenv('CLOSING_D5_MAX_PCT_BEAR', '12.0'))  # 2026-12-18 10→12 (안 A: 5일≤12% + 20일≤20%)
D20_MAX_PCT = float(os.getenv('CLOSING_D20_MAX_PCT', '20.0') or 0)     # 2026-12-18 종가 20일선 이격 상한(0이면 끔)
BEAR_R60_PCT = float(os.getenv('CLOSING_BEAR_R60_PCT', '-5.0'))
GAP_LOOKBACK_DAYS = int(os.getenv('CLOSING_GAP_LOOKBACK_DAYS', '224'))
REQUIRE_MA5 = os.getenv('CLOSING_REQUIRE_MA5', 'true').lower() == 'true'
REQUIRE_MA120 = os.getenv('CLOSING_REQUIRE_MA120', 'true').lower() == 'true'
_lock = threading.Lock()
_daily_cache: dict = {}
_r60_cache: dict = {}


def _get(url: str, timeout: float = 6.0) -> bytes:
    return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout).read()


def yahoo_daily(code: str) -> list:
    for sfx in ('.KS', '.KQ'):
        try:
            j = json.loads(_get(f'https://query1.finance.yahoo.com/v8/finance/chart/{code}{sfx}?range=2y&interval=1d'))['chart']['result'][0]
            q = j['indicators']['quote'][0]
            rows = [
                ((datetime.utcfromtimestamp(t) + timedelta(hours=9)).strftime('%Y%m%d'), q['open'][i], q['high'][i], q['low'][i], q['close'][i])
                for i, t in enumerate(j.get('timestamp') or [])
                if q['close'][i] is not None and q['open'][i] is not None
            ]
            if len(rows) >= 30:
                return rows
        except Exception:
            continue
    return []


def naver_daily(code: str) -> list:
    """대체용 네이버 일봉 (2025-03 이후 종가는 시간외 포함 가격일 수 있음)."""
    try:
        t = _get(f'https://fchart.stock.naver.com/sise.nhn?symbol={code}&timeframe=day&count=300&requestType=0').decode('euc-kr', 'ignore')
        rows = []
        for r in re.findall(r'data="([^"]+)"', t):
            p = r.split('|')
            if len(p) >= 5 and float(p[1]) > 0 and float(p[4]) > 0:
                rows.append((p[0], float(p[1]), float(p[2]), float(p[3]), float(p[4])))
        return rows
    except Exception:
        return []


def kospi_r60() -> float:
    t = _get('https://fchart.stock.naver.com/sise.nhn?symbol=KOSPI&timeframe=day&count=70&requestType=0').decode('euc-kr', 'ignore')
    closes = [float(r.split('|')[4]) for r in re.findall(r'data="([^"]+)"', t)]
    if len(closes) < 61:
        raise ValueError(f'코스피 일봉 부족 {len(closes)}개')
    return (closes[-1] / closes[-61] - 1) * 100


def _rows(code: str, today: str) -> tuple:
    key = (code, today)
    with _lock:
        if key in _daily_cache:
            return _daily_cache[key]
    src = 'yahoo'
    rows = [r for r in yahoo_daily(code) if r[0] < today]
    if len(rows) < 30:
        src = 'naver'
        rows = [r for r in naver_daily(code) if r[0] < today]
    out = (rows, src)
    if len(rows) >= 30:
        with _lock:
            _daily_cache[key] = out
    return out


def _r60(today: str) -> float:
    with _lock:
        if today in _r60_cache:
            return _r60_cache[today]
    v = kospi_r60()
    with _lock:
        _r60_cache[today] = v
    return v


def gap_stats(rows: list, lookback: int = 224) -> tuple:
    win = rows[-(lookback + 1):]
    gaps = []
    for k in range(1, len(win) - 1):
        if win[k - 1][4] and win[k][4] / win[k - 1][4] - 1 >= 0.05:
            gaps.append(win[k + 1][1] / win[k][4] - 1)
    avg = sum(gaps) / len(gaps) if gaps else 0.0
    return (len(gaps) >= 2 and avg < 0), round(avg * 100, 2), len(gaps)


def ma_now(rows: list, now_price: float, n: int):
    """현재가를 오늘 종가 자리에 넣은 n일 이동평균. 자료가 모자라면 None."""
    if len(rows) < n - 1:
        return None
    return (sum(r[4] for r in rows[-(n - 1):]) + now_price) / n


def d5_pct(rows: list, now_price: float) -> float:
    prev4 = [r[4] for r in rows[-4:]]
    return round((now_price / ((sum(prev4) + now_price) / 5) - 1) * 100, 2)


def evaluate(code: str, now_price: float, today: str = None) -> dict:
    """status: 'pass' | 'block' | 'error' | 'off'."""
    if not ENABLED:
        return dict(status='off', reason='필터 꺼짐')
    today = today or datetime.now(KST).strftime('%Y%m%d')
    try:
        rows, src = _rows(str(code), today)
        if len(rows) < 30 or not now_price or now_price <= 0:
            return dict(status='error', reason=f'일봉 부족({len(rows)}개) 또는 현재가 없음')
        r60 = _r60(today)
    except Exception as e:
        return dict(status='error', reason=f'조회 실패: {e}')
    bear = r60 < BEAR_R60_PCT
    lim = D5_MAX_PCT_BEAR if bear else D5_MAX_PCT
    lookback, need_ma5, need_ma120 = GAP_LOOKBACK_DAYS, REQUIRE_MA5, REQUIRE_MA120
    gapbad, gap_avg, n_gaps = gap_stats(rows, lookback)
    d5 = d5_pct(rows, float(now_price))
    ma20 = ma_now(rows, float(now_price), 20)
    d20 = round((float(now_price) / ma20 - 1) * 100, 2) if ma20 else None
    ma120 = ma_now(rows, float(now_price), 120)
    below120 = need_ma120 and (ma120 is None or float(now_price) < ma120)
    below5 = need_ma5 and d5 < 0
    reasons = []
    if gapbad:
        reasons.append(f'상승끼 부족(+5% 다음 날 갭 평균 {gap_avg:+.2f}%, {n_gaps}회)')
    if d5 > lim:
        reasons.append(f"5일선 이격 {d5:.1f}% > {lim:g}%{'(하락장)' if bear else ''}")
    if D20_MAX_PCT > 0 and d20 is not None and d20 > D20_MAX_PCT:
        reasons.append(f"20일선 이격 {d20:.1f}% > {D20_MAX_PCT:g}%")
    if below5:
        reasons.append(f'5일선 아래({d5:+.1f}%)')
    if below120:
        reasons.append('120일선 아래' if ma120 is not None else '120일선 계산 자료 부족(신규 상장 등)')
    return dict(status='block' if reasons else 'pass', reason=' · '.join(reasons) or f'통과 (이격 {d5:.1f}% ≤ {lim:g}%)',
                d5=d5, limit=lim, d20=d20, d20_limit=D20_MAX_PCT, bear=bear, kospi_r60=round(r60, 2), gapbad=gapbad, gap_avg=gap_avg, n_gaps=n_gaps, src=src,
                ma120=round(ma120, 2) if ma120 else None, below5=below5, below120=below120)
