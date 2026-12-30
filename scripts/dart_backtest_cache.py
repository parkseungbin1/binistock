# -*- coding: utf-8 -*-
"""백테스트용 DART 캐시 (수동 실행 워크플로 전용, 조회만). 키는 GitHub Secrets 의 DART_API_KEY, 출력에 키를 쓰지 않음.
① 영업이익: 종목 × (연도, 보고서) — recommender._fetch_dart_operating_profit 과 같은 조회·같은 판정(CFS 먼저, 누적값 우선)
   → dart_op.json {"code|yr|rc": 영업이익 또는 null}
② 잠정실적 공시(I002, 제목에 '잠정'·'실적') 접수일 → dart_earn_all.json {종목코드: [접수일, ...]}
실행: python scripts/dart_backtest_cache.py <종목코드 쉼표목록> <잠정실적 시작 YYYYMMDD> <끝 YYYYMMDD>"""
import json, os, sys, time
from datetime import datetime, timedelta
import requests
KEY = os.environ['DART_API_KEY'].strip()
codes = [c.strip() for c in sys.argv[1].split(',') if c.strip()]
if codes[:1] == ['ASOF']:
    from dart_history import run_cache
    run_cache(codes[1:],KEY)
    raise SystemExit(0)
e_start, e_end = sys.argv[2], sys.argv[3]
REPORTS = [(2024, '11011'), (2025, '11011'), (2025, '11012'), (2025, '11013'), (2025, '11014'), (2026, '11012'), (2026, '11013'), (2026, '11014')]


def get(url, params):
    for k in range(4):
        try:
            r = requests.get(url, params=dict(params, crtfc_key=KEY), timeout=10)
            d = r.json()
            if d.get('status') == '020':
                time.sleep(10); continue
            return d
        except Exception:
            time.sleep(2)
    return {}


cmap = json.load(open('data/dart_corp_map.json', encoding='utf-8'))
op = {}
for i, code in enumerate(codes):
    cc = cmap.get(code.zfill(6))
    if not cc:
        continue
    for yr, rc in REPORTS:
        d = get('https://opendart.fss.or.kr/api/fnlttSinglAcnt.json', dict(corp_code=cc, bsns_year=yr, reprt_code=rc))
        v = None
        if d.get('status') == '000':
            for fs in ('CFS', 'OFS'):
                for row in d.get('list') or []:
                    if v is None and row.get('fs_div') == fs and str(row.get('account_nm', '')).strip() == '영업이익':
                        txt = str(row.get('thstrm_add_amount') or row.get('thstrm_amount') or '').replace(',', '').strip()
                        if txt and txt != '-':
                            v = int(float(txt))
                if v is not None:
                    break
        elif d.get('status') not in ('013',):
            print('status', d.get('status'), code, yr, rc, flush=True)
        op[f'{code}|{yr}|{rc}'] = v
    if i % 50 == 0:
        print('op', i, len(codes), flush=True)
json.dump(op, open('dart_op.json', 'w'), ensure_ascii=False)

earn = {}
s = datetime.strptime(e_start, '%Y%m%d'); E = datetime.strptime(e_end, '%Y%m%d')
while s <= E:
    e = min(s + timedelta(days=80), E)
    page = 1
    while True:
        d = get('https://opendart.fss.or.kr/api/list.json', dict(bgn_de=s.strftime('%Y%m%d'), end_de=e.strftime('%Y%m%d'),
                                                                  pblntf_detail_ty='I002', page_no=page, page_count=100))
        if d.get('status') != '000':
            break
        for x in d.get('list') or []:
            nm = x.get('report_nm', '')
            if '잠정' in nm and '실적' in nm and x.get('stock_code'):
                earn.setdefault(x['stock_code'], []).append(x['rcept_dt'])
        if page >= int(d.get('total_page', 1) or 1):
            break
        page += 1
    print('earn', s.strftime('%Y%m%d'), e.strftime('%Y%m%d'), sum(len(v) for v in earn.values()), flush=True)
    s = e + timedelta(days=1)
json.dump({k: sorted(set(v)) for k, v in earn.items()}, open('dart_earn_all.json', 'w'), ensure_ascii=False)
print('DONE op', len(op), 'earn stocks', len(earn), flush=True)
