"""수동 매도 검토용 공개 정규장 종가·고가. 매수 시각에는 저장된 시세만 읽는다."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
import json
import logging
import math
import os
from pathlib import Path
import re
import tempfile
from time import monotonic

import requests

from src.config import is_krx_holiday

KST = timezone(timedelta(hours=9))
CACHE = Path(__file__).resolve().parents[1] / 'state' / 'pink_exit.json'
CODE = re.compile('[0-9A-Z]{6}')
LOG = logging.getLogger(__name__)


def _regular(stamp):
    return stamp.weekday() < 5 and not is_krx_holiday(stamp)


def _ok(pair):
    return (isinstance(pair, list) and len(pair) == 2
            and all(type(p) is int and 0 < p < 1_000_000_000 for p in pair)
            and pair[0] <= pair[1])


def daily(result, symbol, asof):
    """시간외가 섞인 일봉으로 대체하지 않는다. 종가와 고가가 함께 확인된 거래일만 사용한다."""
    meta = result['meta']
    if (meta.get('currency') != 'KRW' or meta.get('symbol') != symbol
            or meta.get('exchangeTimezoneName') != 'Asia/Seoul'):
        return {}
    latest = datetime.fromtimestamp(meta['regularMarketTime'], KST)
    q = result['indicators']['quote'][0]
    out = {}
    for ts, c, h, v in zip(result['timestamp'], q['close'], q['high'], q['volume']):
        traded = datetime.fromtimestamp(ts, KST)
        d = traded.date().isoformat()
        if (d > asof or traded.date() > latest.date() or not _regular(traded)
                or (traded.date() == latest.date() and latest.strftime('%H%M') < '1530')):
            continue
        if not all(type(n) in (int, float) and math.isfinite(n) and n > 0 for n in (c, h, v)):
            continue
        pair = [int(c), int(h)]
        if _ok(pair) and pair == [c, h]:
            out[d] = pair
    return out


def read_daily(code, asof, deadline):
    if not CODE.fullmatch(code):
        return {}
    for market in ('.KS', '.KQ'):
        left = deadline - monotonic()
        if left < .45:
            break
        symbol = code + market
        try:
            res = requests.get('https://query1.finance.yahoo.com/v8/finance/chart/' + symbol,
                               params={'range': '1mo', 'interval': '1d', 'includePrePost': 'false'},
                               headers={'User-Agent': 'Mozilla/5.0'}, timeout=min(left / 2, 2.5),
                               allow_redirects=False)
            if res.status_code == 429:
                break
            if res.status_code != 200:
                continue
            data = daily(res.json()['chart']['result'][0], symbol, asof)
            if data:
                return data
        except (requests.RequestException, KeyError, TypeError, IndexError, ValueError, OverflowError, OSError):
            continue
    return {}


def _signals(days, calendar, now):
    valid_dates = {d for d in calendar if d <= now.date().isoformat()}
    recent = set(sorted(valid_dates)[-10:])
    items = []
    for d in days:
        if not isinstance(d, dict) or d.get('preview') or d.get('date') not in recent:
            continue
        at = d.get('time', '')
        if (not re.fullmatch('15:[0-2][0-9]:[0-5][0-9]', at)
                or (d['date'] == now.date().isoformat() and at > now.strftime('%H:%M:%S'))):
            continue
        for r in d.get('rows', []):
            if not isinstance(r, dict) or not CODE.fullmatch(str(r.get('code', ''))):
                continue
            m = r.get('manual') if isinstance(r.get('manual'), dict) else {}
            gap = m.get('gap')
            if (not re.fullmatch('150[0-7]', str(m.get('at', '')))
                    or type(gap) not in (int, float) or not math.isfinite(gap)
                    or not all(type(m.get(k)) in (int, float) and math.isfinite(m[k]) and m[k] > 0
                               for k in ('price', 'avg'))):
                gap = None
            items.append(dict(date=d['date'], code=str(r['code']), name=str(r.get('name') or r['code'])[:50],
                              gap=gap, picked=r.get('picked') is True))
    count = Counter((v['date'], v['code']) for v in items)
    return [v for v in items if count[v['date'], v['code']] == 1]


def _cache_write(path, prices):
    path.parent.mkdir(exist_ok=True, parents=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, suffix='.tmp', delete=False) as f:
        tmp = Path(f.name)
    try:
        tmp.write_text(json.dumps(prices, separators=(',', ':')), encoding='utf8')
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


def snapshot(days, now, reader=None, cache=None):
    now = now.astimezone(KST)
    dates = [now.date()+timedelta(days=i) for i in range(-40, 23)]
    calendar = [d.isoformat() for d in dates if _regular(d)]
    today = now.date().isoformat()
    hm = now.strftime('%H%M')
    closed = [d for d in calendar if d < today or (d == today and hm >= '1535')]
    asof = closed[-1]
    signals = _signals(days, calendar, now)
    codes = list(dict.fromkeys(v['code'] for v in signals))
    prior = {}
    if cache:
        try:
            raw = json.loads(cache.read_text(encoding='utf8'))
            if isinstance(raw, dict):
                prior = raw
        except (OSError, ValueError):
            pass

    def clean(rows):
        if not isinstance(rows, dict):
            return {}
        return {d: rows[d] for d in closed[-16:] if _ok(rows.get(d))}

    prices = {key: clean(prior.get(key)) for key in codes}
    if reader and codes and not (_regular(now) and '1500' <= hm < '1535'):
        stale = [c for c in codes if asof not in prices[c]][:40]
        deadline = monotonic() + 9

        def update(code):
            if monotonic() < deadline:
                try:
                    return clean(reader(code, asof, deadline))
                except (OSError, ValueError, TypeError, KeyError, IndexError, requests.RequestException):
                    pass
            return {}

        if stale:
            with ThreadPoolExecutor(max_workers=4) as pool:
                for code, fresh in zip(stale, pool.map(update, stale)):
                    if fresh:
                        prices[code].update(fresh)
    prices = {c: rows for c, rows in prices.items() if rows}
    if cache and reader and prices and prices != prior:
        try:
            _cache_write(cache, prices)
        except OSError:
            LOG.warning('분홍봉 매도 참고 시세 캐시 저장 생략')
    return dict(calendar=calendar, asof=asof, signals=signals, prices=prices)
