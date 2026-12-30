"""기존 수동 백테스트에서 ASOF를 지정한 경우만 실행. 보고서별 접수일과 영업이익을 함께 저장."""
from concurrent.futures import ThreadPoolExecutor
import json
import re
import threading
import time
import requests

periods = [(2023,'11011'),(2024,'11014'),(2024,'11011')]+[
    (y,rc) for y in (2025,2026) for rc in ('11013','11012','11014')]+[(2025,'11011')]


class Limit(Exception):
    pass


def extract(rows, mapping, year, report):
    values = {}
    for fs in ('CFS','OFS'):
        for r in rows:
            code = str(r.get('stock_code','')).strip()
            if code in values or code not in mapping or r.get('corp_code') != mapping[code]:
                continue
            if str(r.get('bsns_year')) != str(year) or str(r.get('reprt_code')) != report:
                continue
            if r.get('fs_div') != fs or str(r.get('account_nm','')).strip() != '영업이익':
                continue
            text = str(r.get('thstrm_add_amount') or r.get('thstrm_amount') or '').replace(',','').strip()
            date = str(r.get('rcept_no',''))[:8]
            if not re.fullmatch('[0-9]{8}',date) or not re.fullmatch(r'[+-]?\d+(?:[.]\d+)?',text):
                continue
            values[code] = (int(float(text)),date,fs)
    return values


def query(batch, year, report, token, request=requests.get):
    response = request('https://opendart.fss.or.kr/api/fnlttMultiAcnt.json',
                       params=dict(crtfc_key=token,corp_code=','.join(batch.values()),
                                   bsns_year=year,reprt_code=report),timeout=(6,24))
    if response.status_code in (401,403,429):
        raise Limit()
    if response.status_code!=200:
        raise ValueError('OpenDART HTTP 응답 오류')
    result=response.json()
    status=result.get('status')
    if status in ('010','011','012','020','800','901'):
        raise Limit()
    if status=='013':
        return []
    if status!='000':
        raise ValueError('OpenDART 자료 오류')
    return result['list']


def collect(mapping, fetch, reports=periods):
    if len(mapping)>3000:
        raise ValueError('한 번에 최대 3천 종목')
    deadline=time.monotonic()+3150
    stop=threading.Event()
    keys=list(mapping)
    groups=[{c:mapping[c] for c in keys[i:i+75]} for i in range(0,len(keys),75)]
    tasks=[(batch,y,r) for y,r in reports for batch in groups]
    def run(task):
        batch,y,r=task
        if not stop.is_set() and time.monotonic()<deadline:
            try:
                rows=fetch(batch,y,r)
                return extract(rows,batch,y,r)
            except Limit:
                stop.set()
            except (OSError,ValueError,KeyError,TypeError,AttributeError):
                pass
        return None

    out={'_filed':{},'_failed':[]}
    with ThreadPoolExecutor(max_workers=2) as pool:
        for number, (job, result) in enumerate(zip(tasks,pool.map(run,tasks)),1):
            batch,year,report=job
            if result is None:
                out['_failed'].append([year,report,list(batch)])
            else:
                for c in batch:
                    key=f'{c}|{year}|{report}'
                    val,day,_=result.get(c,(None,None,None))
                    out[key]=val
                    if day:
                        out['_filed'][key]=day
            if number%20==0 or number==len(tasks):
                print('DART',number,len(tasks),'확인',len(out['_filed']),'누락 묶음',len(out['_failed']),flush=True)
    return out


def run_cache(codes,token):
    with open('data/dart_corp_map.json',encoding='utf8') as f:
        corp=json.load(f)
    mapping={c:corp[c] for c in codes if re.fullmatch('[0-9A-Z]{6}',c) and c in corp}
    data=collect(mapping,lambda m,y,r:query(m,y,r,token))
    with open('dart_op.json','w',encoding='utf8') as f:
        json.dump(data,f,separators=(',',':'))
    # 기존 일정과 섞이지 않도록 이 모드에서는 재무제표만 갱신한다.
    if not data['_filed']:
        raise SystemExit('OpenDART 보고서 접수일·영업이익을 확인하지 못했습니다.')
