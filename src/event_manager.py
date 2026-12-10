"""
BiniStock 주요일정 & 이벤트 인텔리전스 엔진 (src/event_manager.py)
- 글로벌/국내 거시경제 지표 수집 (ForexFactory + 네이버 증권)
- 파생상품 만기일(옵션만기/네 마녀의 날) 수학적 D-Day 알고리즘
- 한국은행 금통위 및 MSCI 리밸런싱 연간 일정 추적
- DART 자사주 소각 공시 분석 (시총 대비 소각 비중 % 정밀 산출)
- 야간 오버나잇 악재 방패(Risk Guard) & 호재 모멘텀 창(Catalyst Booster) 양방향 판정
"""
import os
import re
import json
import html
import logging
from datetime import datetime, date, timedelta, timezone

logger = logging.getLogger(__name__)
KST = timezone(timedelta(hours=9))


def get_current_kst():
    return datetime.now(KST)


# ---------------------------------------------------------------------------
# 1. 파생상품 만기일 수학적 알고리즘
# ---------------------------------------------------------------------------
def get_nth_weekday_of_month(year: int, month: int, weekday: int, n: int) -> date:
    """특정 연/월의 n번째 특정 요일(0=월, 3=목, 4=금 등) 날짜 반환"""
    first_day = date(year, month, 1)
    day_offset = (weekday - first_day.weekday()) % 7
    first_target = first_day + timedelta(days=day_offset)
    return first_target + timedelta(weeks=n - 1)


def get_next_derivatives_expiry(ref_date: date = None) -> dict:
    """
    국내/미국 파생상품 만기일 및 D-Day 자동 산출
    - 국내 옵션만기일: 매월 2번째 목요일
    - 국내 네 마녀의 날(선물·옵션 동시만기일): 3, 6, 9, 12월 2번째 목요일
    - 미국 쿼드러플 위칭데이: 3, 6, 9, 12월 3번째 금요일
    """
    if ref_date is None:
        ref_date = get_current_kst().date()

    candidates = []
    # 향후 4개월 탐색
    cur_y = ref_date.year
    cur_m = ref_date.month

    for offset in range(0, 4):
        target_m = cur_m + offset
        target_y = cur_y
        while target_m > 12:
            target_m -= 12
            target_y += 1

        # 국내 매월 2번째 목요일 (weekday=3)
        kr_opt = get_nth_weekday_of_month(target_y, target_m, 3, 2)
        is_kr_quad = target_m in (3, 6, 9, 12)

        # 미국 매월 3번째 금요일 (weekday=4)
        us_witch = get_nth_weekday_of_month(target_y, target_m, 4, 3)
        is_us_quad = target_m in (3, 6, 9, 12)

        if kr_opt >= ref_date:
            candidates.append({
                "type": "KR_QUADRUPLE" if is_kr_quad else "KR_OPTION",
                "name": "국내 선물·옵션 동시만기일 (네 마녀의 날)" if is_kr_quad else "국내 옵션만기일",
                "date": kr_opt.strftime("%Y-%m-%d"),
                "d_day": (kr_opt - ref_date).days,
                "is_quadruple": is_kr_quad,
                "country": "한국"
            })

        if us_witch >= ref_date:
            candidates.append({
                "type": "US_QUADRUPLE" if is_us_quad else "US_OPTION",
                "name": "미국 선물·옵션 동시만기일" if is_us_quad else "미국 옵션만기일",
                "date": us_witch.strftime("%Y-%m-%d"),
                "d_day": (us_witch - ref_date).days,
                "is_quadruple": is_us_quad,
                "country": "미국"
            })

    candidates.sort(key=lambda x: (x["d_day"], 0 if x["country"] == "한국" else 1))

    # 가장 가까운 국내 만기일
    next_kr = next((c for c in candidates if c["country"] == "한국"), None)
    # 가장 가까운 동시만기일(네 마녀의 날)
    next_quad = next((c for c in candidates if c["is_quadruple"] and c["country"] == "한국"), None)

    return {
        "next_kr": next_kr,
        "next_quadruple": next_quad,
        "all_upcoming": candidates[:4]
    }


# ---------------------------------------------------------------------------
# 2. 글로벌 마스터 캘린더 (금통위, MSCI, 전시회) 로딩
# ---------------------------------------------------------------------------
def load_global_master_events(ref_date: date = None) -> list:
    """data/global_event_master.json에서 향후 45일 이내 예정된 핵심 이벤트 조회"""
    if ref_date is None:
        ref_date = get_current_kst().date()

    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    master_path = os.path.join(base_dir, "data", "global_event_master.json")

    if not os.path.exists(master_path):
        return []

    try:
        with open(master_path, "r", encoding="utf-8") as f:
            data = json.load(f)
    except Exception as e:
        logger.warning(f"global_event_master.json 로딩 실패: {e}")
        return []

    events = []

    # 1) 한국은행 금통위
    for m in data.get("bok_mpc_meetings", []):
        try:
            m_date = datetime.strptime(m["date"], "%Y-%m-%d").date()
            d_diff = (m_date - ref_date).days
            if 0 <= d_diff <= 45:
                events.append({
                    "category": "BOK_RATE",
                    "title": m["name"],
                    "date": m["date"],
                    "d_day": d_diff,
                    "impact": "HIGH",
                    "is_catalyst": False,
                    "is_risk": True,
                    "sectors": ["금융", "증권", "건설"]
                })
        except Exception:
            continue

    # 2) MSCI 리밸런싱
    for r in data.get("msci_rebalancing", []):
        try:
            eff_date = datetime.strptime(r["effective"], "%Y-%m-%d").date()
            d_diff = (eff_date - ref_date).days
            if 0 <= d_diff <= 45:
                events.append({
                    "category": "MSCI_REBALANCING",
                    "title": r["name"],
                    "date": r["effective"],
                    "d_day": d_diff,
                    "impact": "ULTRA_HIGH",
                    "is_catalyst": True,
                    "is_risk": False,
                    "sectors": ["대형주", "패시브수혜주"]
                })
        except Exception:
            continue

    # 3) 글로벌 박람회 / 컨퍼런스 (연중 월별 매핑)
    cur_year = ref_date.year
    for expo in data.get("global_industry_expos", []):
        approx_days = expo.get("approx_days", "")
        if "~" in approx_days:
            start_str = approx_days.split("~")[0].strip()  # 예: "01-06"
            try:
                expo_month, expo_day = map(int, start_str.split("-"))
                # 연도 결정 (현재 월 기준 지난 경우 다음 연도)
                expo_year = cur_year if expo_month >= ref_date.month else cur_year + 1
                expo_date = date(expo_year, expo_month, expo_day)
                d_diff = (expo_date - ref_date).days
                if 0 <= d_diff <= 45:
                    events.append({
                        "category": "EXPO_CONFERENCE",
                        "title": expo["name"],
                        "date": expo_date.strftime("%Y-%m-%d"),
                        "d_day": d_diff,
                        "impact": expo.get("impact", "HIGH"),
                        "is_catalyst": True,
                        "is_risk": False if expo.get("impact") != "WATCH" else True,
                        "sectors": expo.get("sectors", []),
                        "description": expo.get("description", "")
                    })
            except Exception:
                continue

    events.sort(key=lambda x: x["d_day"])
    return events


# ---------------------------------------------------------------------------
# 3. DART 자사주 소각 공시 분석 (시총 대비 소각 비중 % 정밀 산출)
# ---------------------------------------------------------------------------
def extract_burn_catalysts(ref_date: date = None) -> list:
    """
    최신 공시 캐시에서 자사주 소각 결정을 분석하여 시총 대비 비중과 D-Day 산출
    """
    if ref_date is None:
        ref_date = get_current_kst().date()

    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    cache_path = os.path.join(base_dir, "data", "web_disclosure_cache.json")

    burn_catalysts = []
    if not os.path.exists(cache_path):
        return burn_catalysts

    try:
        with open(cache_path, "r", encoding="utf-8") as f:
            cache = json.load(f)
    except Exception:
        return burn_catalysts

    # buyback_cards에 저장된 소각 공시 HTML 역파싱 또는 최근 소각 공시 탐색
    for card_html in cache.get("buyback_cards", []):
        if "주식소각" not in card_html and "주식 소각" not in card_html:
            continue

        try:
            # 회사명 및 소각 비중 추출
            corp_name = ""
            if "<b>" in card_html and "</b>" in card_html:
                parts = card_html.split("<b>")
                for p in parts[1:]:
                    val = p.split("</b>")[0].strip()
                    if "<a" in val and ">" in val:
                        corp_name = val.split(">")[1].split("<")[0].strip()
                        break
                    elif val and "소각" not in val and "🔥" not in val:
                        corp_name = val
                        break

            # 시총 대비 소각 비중 % 추출
            ratio_pct = 0.0
            if "시가총액의" in card_html and "%" in card_html:
                sub = card_html.split("시가총액의")[1].split("%")[0]
                # 태그 제거
                sub = sub.replace("<b>", "").replace("</b>", "").strip()
                ratio_pct = float(sub)

            # 소각예정일 추출 (HTML 태그 혼입 방지를 위해 YYYY-MM-DD 정규식 추출)
            burn_date_str = ""
            burn_d_day = None
            if "소각예정일:" in card_html:
                d_part = card_html.split("소각예정일:")[1].split("|")[0]
                m_dt = re.search(r'(\d{4})[.\-/](\d{1,2})[.\-/](\d{1,2})', d_part)
                if m_dt:
                    burn_date_str = f"{int(m_dt.group(1)):04d}-{int(m_dt.group(2)):02d}-{int(m_dt.group(3)):02d}"
                    try:
                        b_date = datetime.strptime(burn_date_str, "%Y-%m-%d").date()
                        burn_d_day = (b_date - ref_date).days
                    except Exception:
                        pass

            corp_name = html.unescape(corp_name).strip() if corp_name else ""
            # 이미 소각일이 지난 과거 공시(burn_d_day < 0)는 D--N 오표기 및 종료 호재 가산 방지를 위해 제외
            if burn_d_day is not None and burn_d_day < 0:
                continue
            if corp_name and 0 < ratio_pct <= 50.0:  # 50% 초과는 무상감자/합병 등 이상치 배제
                # 점수 가산점 환산: 7% 이상(+10점), 5% 이상(+7점), 3% 이상(+4점)
                boost = 10 if ratio_pct >= 7.0 else (7 if ratio_pct >= 5.0 else (4 if ratio_pct >= 3.0 else 0))
                d_label = "D-Day" if burn_d_day == 0 else f"D-{burn_d_day if burn_d_day is not None else '?'}"
                burn_catalysts.append({
                    "corp_name": corp_name,
                    "ratio_pct": ratio_pct,
                    "burn_date": burn_date_str,
                    "d_day": burn_d_day,
                    "boost_score": boost,
                    "tag": f"🔥 시총 {ratio_pct:.2f}% 소각 예정 ({d_label})"
                })
        except Exception as e:
            logger.debug(f"소각 공시 카드 파싱 예외: {e}")

    # 종목명 기준 중복 제거 (최고 소각 비중 기준 단일화)
    dedup = {}
    for bc in burn_catalysts:
        cname = bc["corp_name"]
        if cname not in dedup or bc["ratio_pct"] > dedup[cname]["ratio_pct"]:
            dedup[cname] = bc

    sorted_burns = sorted(
        [b for b in dedup.values() if float(b.get("ratio_pct", 0.0) or 0.0) >= 5.0],
        key=lambda x: (x["boost_score"], x["ratio_pct"]),
        reverse=True,
    )
    return sorted_burns


def enrich_burn_catalysts_with_ai_and_track(burn_catalysts: list, ref_date: date = None) -> tuple:
    """
    자사주 소각 레이더 상위 6종목에 대해 시세·거래대금·정배열·이격도 기반 AI 일정매매 점수(0~100)를 산출하고
    data/event_track_record.json에 포착일 대비 수익률/MFE를 누적 기록해 일정매매 유효성을 검증합니다.
    """
    if ref_date is None:
        ref_date = get_current_kst().date()
    ref_str = ref_date.strftime("%Y-%m-%d")

    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    rec_path = os.path.join(base_dir, "data", "event_track_record.json")
    rec_db = {}
    if os.path.exists(rec_path):
        try:
            with open(rec_path, "r", encoding="utf-8") as f:
                rec_db = json.load(f) or {}
        except Exception:
            rec_db = {}

    try:
        import requests
    except Exception:
        requests = None

    headers = {"User-Agent": "Mozilla/5.0"}

    def _resolve_code(cname: str) -> str:
        if not requests or not cname:
            return ""
        try:
            r = requests.get(
                "https://ac.stock.naver.com/ac",
                params={"q": cname, "target": "stock"},
                headers=headers,
                timeout=3,
            )
            if r.status_code == 200:
                items = (r.json() or {}).get("items") or []
                for it in items:
                    if str(it.get("nationCode", "")).upper() == "KOR" and str(it.get("name", "")).strip() == cname:
                        return str(it.get("code", "")).strip()
                for it in items:
                    if str(it.get("nationCode", "")).upper() == "KOR" and len(str(it.get("code", ""))) == 6:
                        return str(it.get("code", "")).strip()
        except Exception:
            pass
        return ""

    def _fetch_daily_ohlcv(code: str) -> list:
        if not requests or not code:
            return []
        try:
            r = requests.get(
                f"https://fchart.stock.naver.com/sise.nhn?symbol={code}&timeframe=day&count=25&requestType=0",
                headers=headers,
                timeout=3,
            )
            if r.status_code != 200:
                return []
            rows = []
            for m in re.finditer(r'data="(\d{8})\|(\d+)\|(\d+)\|(\d+)\|(\d+)\|(\d+)"', r.text):
                rows.append({
                    "date": m.group(1),
                    "open": int(m.group(2)),
                    "high": int(m.group(3)),
                    "low": int(m.group(4)),
                    "close": int(m.group(5)),
                    "vol": int(m.group(6)),
                })
            return rows
        except Exception:
            return []

    # 기존 트랙레코드에서도 시총 5% 미만 노이즈 항목 정리
    old_cnt = len(rec_db)
    rec_db = {k: v for k, v in rec_db.items() if float((v or {}).get("ratio_pct", 0.0) or 0.0) >= 5.0}
    changed = (len(rec_db) != old_cnt)
    for bc in burn_catalysts[:6]:
        cname = bc.get("corp_name", "")
        b_date = bc.get("burn_date", "") or "TBD"
        rec_key = f"{cname}_{b_date}"
        code = bc.get("code") or (rec_db.get(rec_key) or {}).get("code") or _resolve_code(cname)
        if not code:
            continue
        bc["code"] = code
        rows = _fetch_daily_ohlcv(code)
        if not rows:
            continue

        closes = [x["close"] for x in rows if x["close"] > 0]
        if not closes:
            continue
        cur_p = closes[-1]
        prev_p = closes[-2] if len(closes) >= 2 else cur_p
        day_chg = round((cur_p / prev_p - 1.0) * 100.0, 2) if prev_p > 0 else 0.0
        val_eok = round(cur_p * rows[-1]["vol"] / 1e8, 1)
        ma5 = sum(closes[-5:]) / min(len(closes), 5)
        ma20 = sum(closes[-20:]) / min(len(closes), 20)
        disp20 = round((cur_p / ma20 - 1.0) * 100.0, 1) if ma20 > 0 else 0.0
        is_aligned = (cur_p >= ma5 >= ma20)

        # AI 일정매매 적합도 점수 산출 (0~100)
        ratio = float(bc.get("ratio_pct", 0.0) or 0.0)
        d_day = bc.get("d_day")
        sc = 50
        sc += 20 if ratio >= 7.0 else (14 if ratio >= 5.0 else (8 if ratio >= 3.0 else 3))
        sc += 12 if val_eok >= 500 else (8 if val_eok >= 100 else (4 if val_eok >= 30 else (-12 if val_eok < 15 else 0)))
        sc += 10 if is_aligned else (-8 if cur_p < ma20 else 0)
        if 0.0 <= disp20 <= 10.0:
            sc += 8
        elif disp20 > 18.0:
            sc -= 12
        elif disp20 < -8.0:
            sc -= 6
        if d_day is not None:
            if 3 <= d_day <= 20:
                sc += 5
            elif d_day <= 1:
                sc -= 5
        ai_sc = max(0, min(100, int(round(sc))))

        if ai_sc >= 80:
            verdict = "🟢 진입유효"
        elif ai_sc >= 65:
            verdict = "🟡 관망"
        else:
            verdict = "🔴 선반영·유동성주의"

        # 모의 트랙레코드 누적 기록
        entry = rec_db.get(rec_key)
        if not entry:
            entry = {
                "corp_name": cname,
                "code": code,
                "burn_date": b_date,
                "ratio_pct": ratio,
                "first_seen_date": ref_str,
                "first_seen_price": cur_p,
                "initial_ai_score": ai_sc,
                "latest_date": ref_str,
                "latest_price": cur_p,
                "latest_ai_score": ai_sc,
                "cum_ret_pct": 0.0,
                "max_ret_pct": 0.0,
                "status": "TRACKING",
            }
            rec_db[rec_key] = entry
            changed = True
        else:
            base_p = int(entry.get("first_seen_price") or cur_p)
            cum_ret = round((cur_p / base_p - 1.0) * 100.0, 2) if base_p > 0 else 0.0
            max_ret = max(float(entry.get("max_ret_pct", 0.0) or 0.0), cum_ret)
            entry["latest_date"] = ref_str
            entry["latest_price"] = cur_p
            entry["latest_ai_score"] = ai_sc
            entry["cum_ret_pct"] = cum_ret
            entry["max_ret_pct"] = max_ret
            if b_date != "TBD" and ref_str >= b_date:
                entry["status"] = "COMPLETED"
            changed = True

        bc["ai_score"] = ai_sc
        bc["ai_verdict"] = verdict
        bc["price"] = cur_p
        bc["day_chg_pct"] = day_chg
        bc["val_eok"] = val_eok
        bc["disp20_pct"] = disp20
        bc["first_seen_date"] = entry["first_seen_date"]
        bc["cum_ret_pct"] = entry["cum_ret_pct"]
        bc["max_ret_pct"] = entry["max_ret_pct"]

        # 실시간 타점 판별 (1년 백테스트 검증 타점: 박스권 돌파 / 눌림목 5일선 양봉반등 / 과열 / 대기)
        recent_rows = rows[-15:] if len(rows) >= 5 else rows
        cur_open = recent_rows[-1].get("open", cur_p)
        prev_highs = [rw.get("high", rw["close"]) for rw in recent_rows[:-1]]
        prev_peak = max(prev_highs) if prev_highs else cur_p
        min_recent_low = min(rw.get("low", rw["close"]) for rw in recent_rows[-5:])
        is_bull_candle = (cur_p > cur_open)
        if disp20 > 18.0:
            sig_tag, sig_prio = "⚠️ 과열 주의", 0
        elif is_bull_candle and cur_p > prev_peak and prev_peak > 0:
            sig_tag, sig_prio = "🚀 박스권 돌파", 3
        elif is_bull_candle and cur_p >= ma5 and prev_peak > 0 and min_recent_low <= prev_peak * 0.97:
            sig_tag, sig_prio = "🟢 눌림목 반등", 2
        else:
            sig_tag, sig_prio = "⏳ 눌림 대기", 1
        bc["entry_signal"] = sig_tag
        bc["signal_prio"] = sig_prio
        bc["is_golden_burn"] = bool(ratio >= 5.0 and -5.0 <= disp20 <= 10.0 and val_eok >= 30.0 and sig_prio == 2)

    if changed:
        try:
            os.makedirs(os.path.dirname(rec_path), exist_ok=True)
            tmp_rec = f"{rec_path}.tmp"
            with open(tmp_rec, "w", encoding="utf-8") as f:
                json.dump(rec_db, f, ensure_ascii=False, indent=2)
            os.replace(tmp_rec, rec_path)
        except Exception as e:
            logger.debug(f"자사주 소각 트랙레코드 저장 실패: {e}")

    # 누적 검증 요약 통계 산출
    vals = list(rec_db.values())
    tot = len(vals)
    rets = [float(v.get("cum_ret_pct", 0.0) or 0.0) for v in vals]
    mfes = [float(v.get("max_ret_pct", 0.0) or 0.0) for v in vals]
    wins = sum(1 for r in rets if r > 0)
    summary = {
        "total": tot,
        "wins": wins,
        "win_rate": round(wins / tot * 100.0, 1) if tot > 0 else 0.0,
        "avg_ret": round(sum(rets) / tot, 2) if tot > 0 else 0.0,
        "avg_mfe": round(sum(mfes) / tot, 2) if tot > 0 else 0.0,
    }
    burn_catalysts.sort(
        key=lambda x: (1 if x.get("is_golden_burn") else 0, x.get("signal_prio", 0), x.get("ai_score", 0), x.get("boost_score", 0), x.get("ratio_pct", 0.0)),
        reverse=True,
    )
    return burn_catalysts, summary


# ---------------------------------------------------------------------------
# 4. 야간 거시경제 일정 수집 및 오버나잇 리스크 지수 산출 (Risk Guard — 슬림 정밀판)
# ---------------------------------------------------------------------------
# - RED (80점, 매수 전면 차단 · 월 2~3일): 미국 4대 폭탄(FOMC, CPI, Core PCE, 비농업고용 NFP)
# - YELLOW (50점, 비중 50% 축소): 연준 의장 연설·증언, 한국은행 금통위, 미국 GDP, 네 마녀의 날(D-0)
# - GREEN (<50점, 정상 매매 · 정보 참고용): 일반 PMI/ISM, 실업률, GTC 등
HIGH_IMPACT_MACRO_KEYWORDS = [
    # [RED 80점: 미국 4대 거시 폭탄]
    (("fomc", "연준 금리", "연방공개시장위원회", "fed interest rate"), 80, "미국 연준 FOMC 기준금리 결정 / 기자회견", True),
    (("cpi", "소비자물가지수", "소비자물가"), 80, "미국 소비자물가지수(CPI) 발표", True),
    (("pce", "소비지출물가지수", "개인소비지출"), 80, "미국 개인소비지출(PCE) 물가지수 발표", True),
    (("non-farm", "nonfarm", "비농업고용", "비농업 부문"), 80, "미국 비농업고용지수(NFP) 발표", True),
    # [YELLOW 50점: 비중 50% 축소 주의 지표]
    (("한국 금리 결정", "기준금리", "금통위"), 50, "한국은행 금통위 기준금리 결정", False),
    (("gdp", "국내총생산"), 50, "미국 GDP(국내총생산) 발표", True),
    # [GREEN 참고용: 정상 매매 유지 (50점 미만)]
    (("unemployment rate", "실업률"), 20, "실업률 발표", True),
    (("ism", "구매관리자지수", "pmi"), 15, "구매관리자지수(PMI/ISM) 발표", True),
    (("gtc",), 10, "엔비디아 GTC (변동성 참고)", False),
]


# 이름에 위 키워드가 있어도 시장 영향이 작아 위험 판단에서 빼는 일정 (위원 연설 · 보조 지표)
MINOR_EVENT_KEYWORDS = ("speaks", "speech", "member", "연설", "발언", "adp", "productivity", "노동생산성", "cleveland", "클리블랜드", "gdpnow")


def is_chair_speech(name: str) -> bool:
    """연준 의장(부의장 제외)의 연설·발언·의회 증언"""
    low = str(name).lower()
    if "vice chair" in low or "부의장" in low:
        return False
    is_chair = "fed chair" in low or re.search(r"(연준|연방준비제도|fomc)[^,]{0,10}의장", low) is not None
    return is_chair and any(kw in low for kw in ("speaks", "speech", "testif", "연설", "발언", "증언"))


def is_minor_event(ev: dict) -> bool:
    """별 3개(High) 미만이거나 연설·보조 지표면 True. impact가 없는 출처(Investing 별3개 필터 등)는 이름으로만 판단"""
    if ev.get("impact") not in (None, "", "High"):
        return True
    name = str(ev.get("event", "")).lower()
    if is_chair_speech(name):
        return False
    return any(kw in name for kw in MINOR_EVENT_KEYWORDS)


def evaluate_overnight_event_risk(ref_datetime: datetime = None) -> dict:
    """
    오늘 밤(당일 15:30 ~ 익일 10:30 KST) 또는 주말(금~월)에 터질 거시경제 폭탄 일정 평가
    - Returns:
      - score: 0~100 (높을수록 초고위험)
      - level: GREEN (<50), YELLOW (50~79), RED (>=80)
      - recommendation: 'NORMAL_BETTING', 'HALF_BETTING', 'BLOCK_BETTING'
      - detected_events: 감지된 지표 목록
    """
    if ref_datetime is None:
        ref_datetime = get_current_kst()

    cur_date = ref_datetime.date()
    cur_weekday = ref_datetime.weekday()  # 0=월 ... 4=금, 5=토, 6=일
    is_friday = (cur_weekday == 4)

    # ForexFactory 및 네이버 경제지표 크롤러 호출
    macro_events = []
    try:
        try:
            from src.crawler import EconomicCalendarCrawler
        except ImportError:
            from crawler import EconomicCalendarCrawler
        crawler = EconomicCalendarCrawler()
        raw_events = crawler.get_economic_calendar_data()
        macro_events = raw_events or []
    except Exception as e:
        logger.warning(f"경제지표 수집 실패 (로컬 대체 모드): {e}")

    # 정밀 오버나잇 시간 윈도우 결정 (KST 기준)
    window_start = datetime(cur_date.year, cur_date.month, cur_date.day, 15, 30, tzinfo=KST)
    if is_friday:
        # 금요일 15:30 ~ 월요일 10:30 (주말 65시간 + 월요일 오전)
        end_d = cur_date + timedelta(days=3)
    else:
        # 평일(월~목): 오늘 15:30 ~ 익일 10:30 (미국 야간 지표 + 익일 오전 10:00 금통위 포함)
        end_d = cur_date + timedelta(days=1)
    window_end = datetime(end_d.year, end_d.month, end_d.day, 10, 30, tzinfo=KST)

    detected_shocks = []
    seen_desc_keys = set()
    total_risk_score = 0

    for ev in macro_events:
        try:
            ev_date = ev.get("parsed_date")
            if not ev_date and ev.get("date"):
                ev_date = datetime.strptime(str(ev["date"]), "%Y-%m-%d").date()
            if not ev_date:
                continue

            # 발표 완료된 것은 리스크에서 제외
            if ev.get("is_release"):
                continue
            if is_minor_event(ev):
                continue

            # 발표 시각(parsed_time)이 있으면 정밀 시간 윈도우(15:30 ~ 익일 10:30) 비교
            ev_time = ev.get("parsed_time")
            if ev_time is not None:
                ev_dt = datetime(ev_date.year, ev_date.month, ev_date.day, ev_time.hour, ev_time.minute, tzinfo=KST)
                if not (window_start <= ev_dt <= window_end):
                    continue
            else:
                if not (cur_date <= ev_date <= end_d):
                    continue

            ev_name = str(ev.get("event", ""))
            ev_name_low = ev_name.lower()
            country = str(ev.get("country", ""))
            is_us = any(c in country.lower() for c in ("미국", "us", "usd", "usa"))

            keyword_table = HIGH_IMPACT_MACRO_KEYWORDS
            if is_chair_speech(ev_name):  # 의장 연설은 '주의'(비중 50%)
                keyword_table = [((ev_name_low,), 50, "미국 연준 의장 연설·의회 증언", True)]
            for kw_tuple, weight, desc, us_only in keyword_table:
                if us_only and country and not is_us:
                    continue
                if any(kw in ev_name_low for kw in kw_tuple):
                    # 동일 유형 지표(예: Core PCE MoM + YoY 동시 발표) 중복 가산 및 중복 pill 노출 방지
                    dedup_key = f"{ev_date}:{desc}"
                    if dedup_key not in seen_desc_keys:
                        seen_desc_keys.add(dedup_key)
                        time_str = ev.get("time", "")
                        detected_shocks.append({
                            "event": ev_name,
                            "desc": desc,
                            "date": ev_date.strftime("%Y-%m-%d"),
                            "time": time_str,
                            "country": country,
                            "weight": weight
                        })
                        total_risk_score += weight
                    break
        except Exception:
            continue

    # 마스터 캘린더(한국은행 금통위 오버나잇 윈도우) 및 국내 네 마녀의 날(D-0/D-1) 연동
    try:
        next_day = cur_date + timedelta(days=1)
        window_end_date = window_end.date()
        for me in load_global_master_events(cur_date):
            if me.get("category") == "BOK_RATE":
                me_date_str = me.get("date", "")
                try:
                    me_dt = datetime.strptime(f"{me_date_str} 10:00", "%Y-%m-%d %H:%M").replace(tzinfo=KST)
                except Exception:
                    continue
                if window_start <= me_dt <= window_end:
                    dedup_key = f"{me_date_str}:한국은행 금통위 기준금리 결정"
                    if dedup_key not in seen_desc_keys:
                        seen_desc_keys.add(dedup_key)
                        detected_shocks.append({
                            "event": me.get("title", "한국은행 금통위"),
                            "desc": "한국은행 금통위 기준금리 결정",
                            "date": me_date_str,
                            "time": "10:00",
                            "country": "한국",
                            "weight": 50
                        })
                        total_risk_score += 50
        deriv = get_next_derivatives_expiry(cur_date)
        next_quad = deriv.get("next_quadruple") if isinstance(deriv, dict) else None
        if next_quad:
            q_dday = next_quad.get("d_day")
            q_date = next_quad.get("date", "")
            # D-1(익일 또는 금→월 만기) 또는 D-0(당일 장중 15:30 이전)일 때 경계
            hm_ref = ref_datetime.hour * 100 + ref_datetime.minute
            is_quad_target = (
                (q_date == next_day.strftime("%Y-%m-%d"))
                or (is_friday and q_date == window_end_date.strftime("%Y-%m-%d"))
                or (q_dday == 0 and q_date == cur_date.strftime("%Y-%m-%d") and hm_ref < 1530)
            )
            if is_quad_target:
                dedup_key = f"{q_date}:네마녀의날"
                if dedup_key not in seen_desc_keys:
                    seen_desc_keys.add(dedup_key)
                    detected_shocks.append({
                        "event": next_quad.get("name", "국내 선물·옵션 동시만기일"),
                        "desc": "국내 네 마녀의 날 (선물·옵션 동시만기)",
                        "date": q_date,
                        "time": "09:00",
                        "country": "한국",
                        "weight": 50
                    })
                    total_risk_score += 50
    except Exception as _me:
        logger.debug(f"마스터/파생 일정 연동 예외: {_me}")

    # 금요일 주말 페널티: 주말 65시간 미대응 리스크 가산점 (+20)
    if is_friday:
        total_risk_score += 20

    # 스코어 클램프
    total_risk_score = min(100, max(0, total_risk_score))

    # 등급 산출
    if is_friday:
        # 금요일은 원칙적으로 매수 차단 유지
        level = "RED" if total_risk_score >= 50 else "YELLOW"
        recommendation = "BLOCK_BETTING"
        status_msg = "주말 65시간 미대응 리스크 방어 (100% 현금 보존 권장)"
    else:
        if total_risk_score >= 80:
            level = "RED"
            recommendation = "BLOCK_BETTING"
            status_msg = f"오늘 밤 초고위험 경제지표 발표 ({len(detected_shocks)}건 감지) ➔ 매수 전면 차단 권장"
        elif total_risk_score >= 50:
            level = "YELLOW"
            recommendation = "HALF_BETTING"
            status_msg = f"오늘 밤 주요 지표 발표 예정 ➔ 투자금 50% 축소(하프 켈리) 권장"
        else:
            level = "GREEN"
            recommendation = "NORMAL_BETTING"
            status_msg = "오늘 밤 위험 경제지표 없음 ➔ 정상 오버나잇 베팅 허용"

    return {
        "score": total_risk_score,
        "level": level,
        "recommendation": recommendation,
        "status_message": status_msg,
        "is_friday": is_friday,
        "detected_events": detected_shocks
    }


# ---------------------------------------------------------------------------
# 5. 통합 인텔리전스 빌더 및 캐시 저장
# ---------------------------------------------------------------------------
def build_and_save_event_intelligence(ref_datetime: datetime = None) -> dict:
    """
    모든 이벤트 인텔리전스를 통합하여 data/event_risk_cache.json에 저장하고 딕셔너리 반환
    """
    if ref_datetime is None:
        ref_datetime = get_current_kst()

    ref_date = ref_datetime.date()

    # 1) 파생 만기일
    derivatives = get_next_derivatives_expiry(ref_date)

    # 2) 글로벌 마스터 이벤트 (금통위, MSCI, 전시회)
    master_events = load_global_master_events(ref_date)

    # 3) 자사주 소각 호재 + AI 일정매매 점수 및 모의 성과 추적
    burn_catalysts = extract_burn_catalysts(ref_date)
    burn_catalysts, burn_track_summary = enrich_burn_catalysts_with_ai_and_track(burn_catalysts, ref_date)

    # 4) 야간 거시 리스크
    overnight_risk = evaluate_overnight_event_risk(ref_datetime)

    # 5) 종목별 가산점 매핑 테이블 생성 (stock_boost_map)
    stock_boost_map = {}
    for bc in burn_catalysts:
        stock_boost_map[bc["corp_name"]] = {
            "boost_score": bc["boost_score"],
            "tag": bc["tag"],
            "reason": f"자사주 시총 {bc['ratio_pct']:.2f}% 영구소각 호재"
        }

    intelligence = {
        "updated_at": ref_datetime.strftime("%Y-%m-%d %H:%M:%S"),
        "overnight_risk": overnight_risk,
        "derivatives": derivatives,
        "upcoming_catalysts": master_events[:6],
        "burn_catalysts": burn_catalysts,
        "burn_track_summary": burn_track_summary,
        "stock_boost_map": stock_boost_map
    }

    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    data_dir = os.path.join(base_dir, "data")
    cache_path = os.path.join(data_dir, "event_risk_cache.json")
    tmp_path = f"{cache_path}.tmp"
    try:
        os.makedirs(data_dir, exist_ok=True)
        with open(tmp_path, "w", encoding="utf-8") as f:
            json.dump(intelligence, f, ensure_ascii=False, indent=2)
        os.replace(tmp_path, cache_path)
        logger.info(f"이벤트 인텔리전스 캐시 저장 완료: {cache_path}")
    except Exception as e:
        logger.error(f"이벤트 캐시 저장 실패: {e}")

    return intelligence


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    intel = build_and_save_event_intelligence()
    print("=== OVERNIGHT RISK ===")
    print(json.dumps(intel["overnight_risk"], ensure_ascii=False, indent=2))
    print("\n=== DERIVATIVES EXPIRY ===")
    print(json.dumps(intel["derivatives"], ensure_ascii=False, indent=2))
    print("\n=== UPCOMING CATALYSTS ===")
    for c in intel["upcoming_catalysts"]:
        print(f"[{c['category']}] D-{c['d_day']} | {c['date']} : {c['title']}")
    print("\n=== BURN CATALYSTS ===")
    for b in intel["burn_catalysts"]:
        print(f"{b['corp_name']}: {b['tag']} (Boost: +{b['boost_score']})")
