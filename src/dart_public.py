"""정기판에서 10분판으로 넘기는 당일 OpenDART 판정. 인증정보와 계정 금액은 담지 않는다."""
from collections import defaultdict
from datetime import datetime
import os
import re
import time
import requests

CODE = re.compile(r'[0-9A-Z]{6}')
DATE = re.compile(r'[0-9]{8}')
MAX_AGE = 6 * 3600


def _complete(rec, now, checks, token):
    """정기판이 직접 판정한 종목은 그대로 두고 새로 들어올 수 있는 후보만 묶어 읽는다."""
    mapping = rec._get_dart_corp_code_map()
    pending = [c for c in dict.fromkeys(rec._DART_UNIVERSE)
               if c not in rec._PROFIT_VERIFIED and CODE.fullmatch(c) and mapping.get(c)][:600]
    deadline = time.monotonic()+22
    for year, report in rec._dart_reports(now):
        unavailable = set()
        for i in range(0,len(pending),50):
            if time.monotonic() >= deadline:
                return
            codes = pending[i:i+50]
            try:
                resp = requests.get('https://opendart.fss.or.kr/api/fnlttMultiAcnt.json',
                    params=dict(crtfc_key=token,corp_code=','.join(mapping[c] for c in codes),
                                bsns_year=year,reprt_code=report),timeout=4)
                if resp.status_code in (401,403,429):
                    return
                if resp.status_code != 200:
                    unavailable.update(codes)
                    continue
                d = resp.json()
            except (OSError, ValueError):
                unavailable.update(codes)
                continue
            if d.get('status') in ('010','011','012','020','800','901'):
                return
            if d.get('status') == '013':
                continue
            if d.get('status') != '000':
                unavailable.update(codes)
                continue
            grouped = defaultdict(list)
            for row in d.get('list') or []:
                code = row.get('stock_code')
                if code in codes and row.get('corp_code',mapping[code]) == mapping[code]:
                    grouped[code].append(row)
            for code, rows in grouped.items():
                try:
                    amount = rec._profit_amount(rows)
                except (ValueError,OverflowError):
                    unavailable.add(code)
                    continue
                if amount is not None:
                    checks[code] = amount > 0
        pending = [c for c in pending if c not in checks and c not in unavailable]
        if not pending:
            break


def export(rec, now):
    token = os.getenv('DART_API_KEY','').strip()
    checked = {c:v for c,v in rec._PROFIT_VERIFIED.items() if CODE.fullmatch(c) and type(v) is bool}
    day = now.strftime('%Y%m%d')
    sf = rec._dash_sf
    days = sf.EARNINGS_BLOCK_DAYS
    earnings = None
    if token:
        try:
            earnings = sf.fetch_last_year_earnings(day,days)
        except Exception:
            pass
        try:
            _complete(rec,now,checked,token)
        except Exception:
            pass  # 정기판을 지연시키거나 실패 시키지 않는다. 미완료 건을 흑자로 간주하지 않는다.
    return dict(v=1,source='금융감독원 OpenDART',at=now.isoformat(timespec='seconds'),
                days=days,positive=checked,earnings=earnings)


def install(rec, data, now):
    """임시 조회 프로세스 전용. 날짜·유효시간·타입을 모두 확인한 후에만 반영."""
    try:
        at = datetime.fromisoformat(data['at']).astimezone(rec.KST)
        now = now.astimezone(rec.KST)
        day = now.strftime('%Y%m%d')
        delta = (now-at).total_seconds()
        if data['v'] != 1 or at.date() != now.date() or not 0 <= delta <= MAX_AGE:
            return False
        checks, earnings, days = data['positive'],data['earnings'],data['days']
        if days != rec._dash_sf.EARNINGS_BLOCK_DAYS:
            return False
        if not all(CODE.fullmatch(c) and type(v) is bool for c,v in checks.items()):
            return False
        if earnings is not None:
            if not all(CODE.fullmatch(c) and isinstance(seq,list) and seq and all(DATE.fullmatch(x) for x in seq)
                       for c,seq in earnings.items()):
                return False
            rec._dash_sf._earn_cache[f'{day}_{days}'] = earnings
        rec._SHARED_PROFIT.update({(day,c):v for c,v in checks.items()})
        return True
    except (KeyError, ValueError, TypeError, AttributeError, OverflowError):
        return False
