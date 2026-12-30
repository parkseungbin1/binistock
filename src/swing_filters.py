"""스윙 필터: 상승끼 제외(120일) + 1년 고점 -20% 이내 + 실적 발표 5거래일 전 신규 매수 금지 (2026-12-11, 매매봇 src/swing_filters.py 와 같은 계산)

일봉은 closing_filters 캐시(야후 → 네이버 대체). 실적은 DART 잠정실적 공시(작년 이맘때)로 추정.
조회 실패는 status='error'(표시 없이 통과, 최종 판단은 매매봇 15:20 관문). 끄기: 환경변수 SWING_FILTER_ENABLED=false
"""
import json
import os
import threading
import urllib.parse
from datetime import datetime, timedelta

try:
    from src import dart_store
except ImportError:  # 매매봇이 이 파일만 경로로 직접 가져오는 경우
    dart_store = None

def _load_dashboard_closing_filters():
    """같은 폴더의 대시보드 closing_filters. 매매봇 폴더에서 불릴 때 이름이 같은 봇 src/closing_filters 를 잡지 않게 확인."""
    try:
        from src import closing_filters as m
        if hasattr(m, 'MIN_SCORE'):
            return m
    except ImportError:
        pass
    import importlib.util
    import sys
    if 'dashboard_closing_filters' in sys.modules:
        return sys.modules['dashboard_closing_filters']
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'closing_filters.py')
    spec = importlib.util.spec_from_file_location('dashboard_closing_filters', path)
    m = importlib.util.module_from_spec(spec)
    sys.modules['dashboard_closing_filters'] = m
    spec.loader.exec_module(m)
    return m


closing_filters = _load_dashboard_closing_filters()

ENABLED = os.getenv('SWING_FILTER_ENABLED', 'true').lower() == 'true'
GAP_LOOKBACK_DAYS = int(os.getenv('SWING_GAP_LOOKBACK_DAYS', '120'))
NEAR_HIGH_PCT = float(os.getenv('SWING_NEAR_HIGH_PCT', '15.0'))  # 2026-12-17 20→15(NXT 실전판 황금밸런스)
EARNINGS_BLOCK_DAYS = int(os.getenv('SWING_EARNINGS_BLOCK_DAYS', '5'))
_lock = threading.Lock()
_earn_cache: dict = {}


def _biz_days_after(d, n):
    k = 0
    while k < n:
        d += timedelta(days=1)
        if d.weekday() < 5:
            k += 1
    return d


def earn_window(today: str, days: int = 5):
    d0 = datetime.strptime(today, '%Y%m%d')
    return d0 - timedelta(days=364), _biz_days_after(d0, days) - timedelta(days=364)


def fetch_last_year_earnings(today: str, days: int = 5) -> dict:
    key = f'{today}_{days}'
    with _lock:
        if key in _earn_cache:
            return _earn_cache[key]
    api_key = os.getenv('DART_API_KEY', '').strip()
    if not api_key:
        raise ValueError('DART_API_KEY 없음')
    store_key = 'I002:' + key
    if dart_store:
        hit, saved = dart_store.lookup(store_key)
        if hit and isinstance(saved, dict):
            with _lock:
                _earn_cache[key] = saved
            return saved
    s, e = earn_window(today, days)
    out, page = {}, 1
    while True:
        q = urllib.parse.urlencode(dict(crtfc_key=api_key, bgn_de=(s + timedelta(days=1)).strftime('%Y%m%d'), end_de=e.strftime('%Y%m%d'),
                                        pblntf_detail_ty='I002', page_no=page, page_count=100))
        if dart_store:
            dart_store.reserve()
        try:
            d = json.loads(closing_filters._get(f'https://opendart.fss.or.kr/api/list.json?{q}', timeout=10))
        except Exception as exc:
            if dart_store:
                dart_store.check_limit(getattr(exc,'code',None))
            raise ValueError('OpenDART 실적 일정 응답 오류') from None
        if dart_store:
            dart_store.check_limit(d.get('status'))
        if d.get('status') == '013':
            break
        if d.get('status') != '000':
            raise ValueError(f"DART {d.get('status')}")
        for x in d.get('list') or []:
            nm = x.get('report_nm', '')
            if '잠정' in nm and '실적' in nm and x.get('stock_code'):
                out.setdefault(x['stock_code'], []).append(x['rcept_dt'])
        if page >= int(d.get('total_page', 1) or 1):
            break
        if page >= 30:
            if dart_store and dart_store.enabled():
                raise ValueError('OpenDART 실적 일정 일부 누락')
            break
        page += 1
    if dart_store:
        dart_store.save(store_key, out, 86400)
    with _lock:
        _earn_cache[key] = out
    return out


def high_pos(rows: list, now_price: float) -> float:
    hi = max([r[2] for r in rows[-250:]] + [now_price])
    return round((now_price / hi - 1) * 100, 2)


def evaluate(code: str, now_price: float, today: str = None) -> dict:
    """status: 'pass' | 'block' | 'error' | 'off'."""
    if not ENABLED:
        return dict(status='off', reason='필터 꺼짐')
    today = today or datetime.now(closing_filters.KST).strftime('%Y%m%d')
    try:
        rows, src = closing_filters._rows(str(code), today)
        if len(rows) < 30 or not now_price or now_price <= 0:
            return dict(status='error', reason=f'일봉 부족({len(rows)}개) 또는 현재가 없음')
    except Exception as e:
        return dict(status='error', reason=f'조회 실패: {e}')
    gapbad, gap_avg, n_gaps = closing_filters.gap_stats(rows, GAP_LOOKBACK_DAYS)
    hp = high_pos(rows, float(now_price))
    reasons, earn_error = [], ''
    if gapbad:
        reasons.append(f'상승끼 부족(+5% 다음 날 갭 평균 {gap_avg:+.2f}%, {n_gaps}회)')
    if hp < -NEAR_HIGH_PCT:
        reasons.append(f'1년 고점 대비 {hp:.1f}% (-{NEAR_HIGH_PCT:g}% 밖)')
    if EARNINGS_BLOCK_DAYS > 0:
        try:
            ev = fetch_last_year_earnings(today, EARNINGS_BLOCK_DAYS).get(str(code), [])
            if ev:
                guess = (datetime.strptime(ev[0], '%Y%m%d') + timedelta(days=364)).strftime('%m/%d')
                reasons.append(f'실적 발표 임박(작년 {ev[0][4:6]}/{ev[0][6:]} 발표 → 올해 {guess} 전후 예상)')
        except Exception as e:
            earn_error = f'실적 일정 확인 실패: {e}'
    return dict(status='block' if reasons else 'pass', reason=' · '.join(reasons) or f'통과 (1년 고점 대비 {hp:.1f}%)',
                gapbad=gapbad, gap_avg=gap_avg, n_gaps=n_gaps, high_pos=hp, earn_error=earn_error, src=src)
