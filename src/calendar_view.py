"""
BiniStock 📅 주요일정 & 모멘텀 레이더 전용 HTML 뷰어 (src/calendar_view.py)
- 오버나잇 리스크 가드 배너 (금요일 100% 현금 보존 / 평일 야간 지표 쇼크 방어)
- D-Day 파생 만기일 & 주요 거시 일정 카운트다운 4열 카드
- 확정된 주주환원 주식 소각 레이더 (시총 대비 소각 비중 % 정밀 산출)
- 글로벌 주요 산업 박람회 & 학회 D-Day 타임라인
- 이번 주 글로벌 경제지표 (ForexFactory + 네이버 연동)
"""
import calendar
import json
import logging
import os
import re
from datetime import date, datetime, timedelta, timezone

logger = logging.getLogger(__name__)
_KST = timezone(timedelta(hours=9))


def _nth_weekday(year: int, month: int, weekday: int, n: int) -> date:
    first = date(year, month, 1)
    offset = (weekday - first.weekday()) % 7
    return first + timedelta(days=offset) + timedelta(weeks=n - 1)


def collect_monthly_schedule_map(year: int, month: int, event_intel: dict = None) -> dict:
    """특정 연/월의 날짜(YYYY-MM-DD)별 주요 증시·거시·소각·박람회 일정 맵 반환"""
    sched = {}

    def _add(d_str: str, icon: str, label: str, full: str, kind: str):
        if not d_str or len(d_str) < 10:
            return
        if d_str[:7] != f"{year:04d}-{month:02d}":
            return
        lst = sched.setdefault(d_str, [])
        if any(it["label"] == label for it in lst):
            return
        lst.append({"icon": icon, "label": label, "full": full, "kind": kind})

    # 1) 국내/미국 파생 만기일 (수학적 자동 산출)
    kr_opt = _nth_weekday(year, month, 3, 2)
    is_quad = month in (3, 6, 9, 12)
    _add(
        kr_opt.strftime("%Y-%m-%d"),
        "🔥" if is_quad else "🇰🇷",
        "국내 네마녀" if is_quad else "국내 옵션만기",
        "국내 선물·옵션 동시만기일 (네 마녀의 날)" if is_quad else "국내 옵션만기일",
        "deriv",
    )
    us_opt = _nth_weekday(year, month, 4, 3)
    _add(
        us_opt.strftime("%Y-%m-%d"),
        "🇺🇸",
        "미국 동시만기" if is_quad else "미국 옵션만기",
        "미국 선물·옵션 동시만기일 (쿼드러플 위칭)" if is_quad else "미국 옵션만기일",
        "deriv",
    )

    # 2) 글로벌 마스터 일정 (금통위 · MSCI · 산업 박람회/학회)
    try:
        master_path = os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
            "data",
            "global_event_master.json",
        )
        if os.path.exists(master_path):
            with open(master_path, "r", encoding="utf-8") as f:
                master = json.load(f)
            for bok in master.get("bok_mpc_meetings", []):
                _add(bok.get("date", ""), "🏛️", "한은 금통위", bok.get("name", "한국은행 금통위"), "bok")
            for msci in master.get("msci_rebalancing", []):
                _add(msci.get("announcement", ""), "💰", "MSCI 발표", f"{msci.get('name', 'MSCI')} 편출입 발표", "msci")
                _add(msci.get("effective", ""), "💰", "MSCI 리밸런싱", f"{msci.get('name', 'MSCI')} 효력발생", "msci")
            for ex in master.get("global_industry_expos", []):
                if int(ex.get("month", 0) or 0) != month:
                    continue
                approx = str(ex.get("approx_days", ""))
                days_found = re.findall(r"(\d{2})-(\d{2})", approx)
                if days_found:
                    m1, d1 = int(days_found[0][0]), int(days_found[0][1])
                    short_nm = str(ex.get("name", "")).split("(")[0].strip()[:10]
                    _add(
                        f"{year:04d}-{m1:02d}-{d1:02d}",
                        "🎪",
                        short_nm or "글로벌 박람회",
                        f"{ex.get('name', '')} ({approx})",
                        "expo",
                    )
    except Exception as e:
        logger.debug(f"global_event_master 로드 실패: {e}")

    # 3) 자사주 영구소각 예정일 + 오늘 밤 고위험 경제지표
    if isinstance(event_intel, dict):
        for bc in event_intel.get("burn_catalysts", []):
            b_dt = str(bc.get("burn_date", ""))
            if re.match(r"^\d{4}-\d{2}-\d{2}$", b_dt):
                cn = str(bc.get("corp_name", ""))[:8]
                rt = float(bc.get("ratio_pct", 0.0) or 0.0)
                _add(b_dt, "🔥", f"{cn} 소각", f"{bc.get('corp_name', '')} 자사주 {rt:.2f}% 영구소각 예정", "burn")
        today_str = datetime.now(_KST).strftime("%Y-%m-%d")
        for de in (event_intel.get("overnight_risk") or {}).get("detected_events", []):
            ev_nm = str(de.get("desc", de.get("event", "")))[:12]
            if ev_nm:
                _add(today_str, "🚨", ev_nm, f"{de.get('time', '')} {de.get('country', '')} {de.get('desc', de.get('event', ''))}", "macro")

    return sched


def _render_monthly_schedule_grid(event_intel: dict) -> str:
    """'🗓️ 일정' 탭 전용 월간 달력 그리드 (이번 달 / 다음 달 전환)"""
    now_kst = datetime.now(_KST)
    today_str = now_kst.strftime("%Y-%m-%d")
    y1, m1 = now_kst.year, now_kst.month
    y2, m2 = (y1 + 1, 1) if m1 == 12 else (y1, m1 + 1)

    kind_styles = {
        "deriv": "background:rgba(59,130,246,0.20); color:#93c5fd; border:1px solid rgba(59,130,246,0.40);",
        "bok": "background:rgba(16,185,129,0.20); color:#6ee7b7; border:1px solid rgba(16,185,129,0.40);",
        "msci": "background:rgba(245,158,11,0.22); color:#fde68a; border:1px solid rgba(245,158,11,0.45);",
        "expo": "background:rgba(20,184,166,0.20); color:#5eead4; border:1px solid rgba(20,184,166,0.40);",
        "burn": "background:rgba(249,115,22,0.22); color:#fdba74; border:1px solid rgba(249,115,22,0.45);",
        "macro": "background:rgba(239,68,68,0.24); color:#fca5a5; border:1px solid rgba(239,68,68,0.50);",
    }

    panels = []
    btns = []
    for idx, (yr, mo) in enumerate([(y1, m1), (y2, m2)]):
        ym = f"{yr:04d}-{mo:02d}"
        s_map = collect_monthly_schedule_map(yr, mo, event_intel)
        act_bg = "rgba(20,184,166,0.30)" if idx == 0 else "rgba(148,163,184,0.12)"
        act_bd = "rgba(45,212,191,0.65)" if idx == 0 else "rgba(148,163,184,0.25)"
        btns.append(
            f'<button type="button" class="evcal-mbtn" data-ym="{ym}" onclick="switchEvCalMonth(\'{ym}\', this)" '
            f'style="cursor:pointer; background:{act_bg}; color:#f8fafc; border:1px solid {act_bd}; '
            f'border-radius:8px; padding:4px 12px; font-size:0.78rem; font-weight:800;">{yr}년 {mo}월</button>'
        )

        weeks = calendar.Calendar(firstweekday=0).monthdayscalendar(yr, mo)
        cells = []
        for wk in weeks:
            for wd_i, d_num in enumerate(wk):
                if d_num == 0:
                    cells.append('<div style="min-height:74px; background:rgba(15,23,42,0.25); border-radius:8px;"></div>')
                    continue
                d_str = f"{yr:04d}-{mo:02d}-{d_num:02d}"
                evs = s_map.get(d_str, [])
                is_today = (d_str == today_str)
                is_wknd = wd_i >= 5
                day_col = "#fbbf24" if is_today else ("#f87171" if wd_i == 6 else ("#60a5fa" if wd_i == 5 else "#e2e8f0"))
                cell_bd = "1.5px solid #fbbf24" if is_today else ("1px solid rgba(45,212,191,0.35)" if evs else "1px solid rgba(148,163,184,0.14)")
                cell_bg = "rgba(251,191,36,0.08)" if is_today else ("rgba(15,23,42,0.55)" if not is_wknd else "rgba(15,23,42,0.32)")
                today_tag = '<span style="font-size:0.65rem; background:#fbbf24; color:#0f172a; padding:0 4px; border-radius:4px; font-weight:800;">오늘</span>' if is_today else ''
                chips = []
                for ev in evs[:3]:
                    st = kind_styles.get(ev["kind"], kind_styles["deriv"])
                    chips.append(
                        f'<div title="{ev["full"]}" style="{st} font-size:0.68rem; font-weight:700; padding:2px 5px; '
                        f'border-radius:5px; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; line-height:1.25;">'
                        f'{ev["icon"]} {ev["label"]}</div>'
                    )
                if len(evs) > 3:
                    chips.append(f'<div style="font-size:0.66rem; color:#94a3b8; text-align:right;">+{len(evs)-3}건</div>')
                cells.append(
                    f'<div style="min-height:74px; background:{cell_bg}; border:{cell_bd}; border-radius:8px; padding:6px; display:flex; flex-direction:column; gap:3px; min-width:0;">'
                    f'<div style="display:flex; justify-content:space-between; align-items:center;"><span style="font-size:0.78rem; font-weight:800; color:{day_col};">{d_num}</span>{today_tag}</div>'
                    f'{"".join(chips)}'
                    f'</div>'
                )
        disp = "block" if idx == 0 else "none"
        panels.append(
            f'<div class="evcal-panel" data-ym="{ym}" style="display:{disp}; overflow-x:auto; -webkit-overflow-scrolling:touch;">'
            f'<div style="min-width:560px;">'
            f'<div style="display:grid; grid-template-columns:repeat(7, minmax(0, 1fr)); gap:6px; margin-bottom:6px; text-align:center; font-size:0.74rem; font-weight:800; color:#94a3b8;">'
            f'<div>월</div><div>화</div><div>수</div><div>목</div><div>금</div><div style="color:#60a5fa;">토</div><div style="color:#f87171;">일</div>'
            f'</div>'
            f'<div style="display:grid; grid-template-columns:repeat(7, minmax(0, 1fr)); gap:6px;">{"".join(cells)}</div>'
            f'</div>'
            f'</div>'
        )

    return f"""
    <div style="background:var(--surface); border:1px solid rgba(45,212,191,0.35); border-radius:14px; padding:18px 20px; margin-bottom:24px;">
        <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:10px; margin-bottom:12px;">
            <div>
                <span style="font-size:1.05rem; font-weight:800; color:#2dd4bf;">🗓️ 월간 주요 증시 일정 캘린더</span>
                <div style="font-size:0.76rem; color:#94a3b8; margin-top:2px;">
                    🔥 파생만기 · 🏛️ 금통위 · 💰 MSCI · 🎪 박람회/학회 · 🔥 자사주소각 · 🚨 야간지표 (일정에 마우스를 올리면 상세 내용 표시)
                </div>
            </div>
            <div style="display:flex; gap:6px;">{''.join(btns)}</div>
        </div>
        {''.join(panels)}
    </div>
    <script>
    function switchEvCalMonth(ym, btn) {{
        document.querySelectorAll('.evcal-panel').forEach(function(p) {{
            p.style.display = (p.getAttribute('data-ym') === ym) ? 'block' : 'none';
        }});
        document.querySelectorAll('.evcal-mbtn').forEach(function(b) {{
            var on = (b.getAttribute('data-ym') === ym);
            b.style.background = on ? 'rgba(20,184,166,0.30)' : 'rgba(148,163,184,0.12)';
            b.style.borderColor = on ? 'rgba(45,212,191,0.65)' : 'rgba(148,163,184,0.25)';
        }});
    }}
    </script>
    """


def render_calendar_dashboard_html(event_intel: dict) -> str:
    if not event_intel:
        return '<div class="empty-card">주요일정 및 모멘텀 데이터를 불러오는 중입니다...</div>'

    overnight_risk = event_intel.get("overnight_risk", {})
    derivatives = event_intel.get("derivatives", {})
    upcoming_catalysts = event_intel.get("upcoming_catalysts", [])
    burn_catalysts = event_intel.get("burn_catalysts", [])
    updated_at = event_intel.get("updated_at", "")

    # ---------------------------------------------------------
    # 1. 오버나잇 리스크 가드 배너
    # ---------------------------------------------------------
    is_friday = overnight_risk.get("is_friday", False)
    risk_score = overnight_risk.get("score", 0)
    risk_level = overnight_risk.get("level", "GREEN")
    status_msg = overnight_risk.get("status_message", "")

    if is_friday:
        banner_bg = "linear-gradient(135deg, rgba(239, 68, 68, 0.18) 0%, rgba(139, 92, 246, 0.18) 100%)"
        banner_border = "#f59e0b"
        banner_badge_bg = "rgba(245, 158, 11, 0.25)"
        banner_badge_color = "#fbbf24"
        banner_icon = "🛡️"
        banner_title = "금요일 주말 리스크 방어 모드 가동 중 (100% 현금 보존 권장)"
        banner_desc = (
            "평일 오버나잇(17.5시간)과 달리 <b>주말은 65.5시간 동안 거래소가 완전히 닫혀 손절(-2%) 대응이 불가능</b>합니다.<br>"
            "토·일요일 돌발 전쟁/지정학 악재나 나스닥 급락으로 인한 월요일 시초가 갭하락(-5~-10%)을 방어하기 위해 <b>신규 매수를 중단하고 전량 현금 보유</b>를 권장합니다."
        )
    elif risk_level == "RED":
        banner_bg = "linear-gradient(135deg, rgba(239, 68, 68, 0.25) 0%, rgba(185, 28, 28, 0.25) 100%)"
        banner_border = "#ef4444"
        banner_badge_bg = "rgba(239, 68, 68, 0.3)"
        banner_badge_color = "#fca5a5"
        banner_icon = "🚨"
        banner_title = f"오늘 밤 초고위험 경제지표 감지 (Risk Score: {risk_score}점 / 🔴 RED)"
        banner_desc = (
            f"오늘 밤 <b>미국 CPI, FOMC, 또는 고용지표 등 시장 충격도가 매우 높은 거시 이벤트</b>가 예정되어 있습니다.<br>"
            "익일 갭하락 리스크를 피하기 위해 오늘 15:10 종가베팅은 <b>전면 매수 차단(100% 현금 오버나잇)</b>을 강력 권장합니다."
        )
    elif risk_level == "YELLOW":
        banner_bg = "linear-gradient(135deg, rgba(245, 158, 11, 0.2) 0%, rgba(217, 119, 6, 0.15) 100%)"
        banner_border = "#f59e0b"
        banner_badge_bg = "rgba(245, 158, 11, 0.25)"
        banner_badge_color = "#fbbf24"
        banner_icon = "⚠️"
        banner_title = f"오늘 밤 주요 지표 발표 예정 (Risk Score: {risk_score}점 / 🟡 YELLOW)"
        banner_desc = (
            f"오늘 밤 중간 영향도의 경제지표가 예정되어 있습니다.<br>"
            "손익비를 방어하기 위해 오늘 15:10 종가베팅은 <b>투자금을 50%로 축소(하프 켈리 적용)</b>하거나 1종목으로 압축 대응을 권장합니다."
        )
    else:
        banner_bg = "linear-gradient(135deg, rgba(16, 185, 129, 0.18) 0%, rgba(5, 150, 105, 0.15) 100%)"
        banner_border = "#10b981"
        banner_badge_bg = "rgba(16, 185, 129, 0.25)"
        banner_badge_color = "#34d399"
        banner_icon = "🟢"
        banner_title = f"오늘 밤 야간 리스크 안전 구간 (Risk Score: {risk_score}점 / 🟢 GREEN)"
        banner_desc = (
            "오늘 밤 시장을 뒤흔들 고위험 경제지표가 없습니다.<br>"
            "AI 점수 90점 이상의 주도주 종목에 대해 <b>정상 100% 종가베팅 오버나잇 진입이 허용</b>됩니다."
        )

    # 감지된 야간 이벤트 리스트
    detected_html = ""
    det_events = overnight_risk.get("detected_events", [])
    if det_events:
        chips = []
        for de in det_events:
            chips.append(f"<span style='background:rgba(255,255,255,0.08); padding:3px 8px; border-radius:6px; font-size:0.75rem; color:#f3f4f6;'>⏰ {de.get('time', '')} {de.get('country', '')} {de.get('desc', de.get('event', ''))}</span>")
        detected_html = f"<div style='margin-top:10px; display:flex; flex-wrap:wrap; gap:6px;'>{''.join(chips)}</div>"

    banner_html = f"""
    <div style="background:{banner_bg}; border:1.5px solid {banner_border}; border-radius:14px; padding:18px 22px; margin-bottom:24px; box-shadow:0 6px 20px rgba(0,0,0,0.25);">
        <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:10px; margin-bottom:8px;">
            <div style="display:flex; align-items:center; gap:8px;">
                <span style="font-size:1.4rem;">{banner_icon}</span>
                <span style="font-size:1.05rem; font-weight:800; color:#ffffff;">{banner_title}</span>
            </div>
            <span style="background:{banner_badge_bg}; color:{banner_badge_color}; border:1px solid {banner_border}; padding:3px 12px; border-radius:999px; font-size:0.8rem; font-weight:800;">
                {status_msg}
            </span>
        </div>
        <div style="font-size:0.85rem; line-height:1.55; color:#e5e7eb;">
            {banner_desc}
        </div>
        {detected_html}
    </div>
    """

    # ---------------------------------------------------------
    # 2. D-Day 파생상품 & 주요 일정 카드 4종
    # ---------------------------------------------------------
    next_kr = derivatives.get("next_kr") or {}
    next_quad = derivatives.get("next_quadruple") or {}
    all_derivs = derivatives.get("all_upcoming") or []
    next_us = next((c for c in all_derivs if c.get("country") == "미국"), {})
    msci = next((c for c in upcoming_catalysts if "MSCI" in c.get("category", "")), {})
    bok = next((c for c in upcoming_catalysts if "BOK" in c.get("category", "")), {})

    def _d_badge(d):
        if d is None:
            return "D-?"
        if d == 0:
            return "🔥 D-Day"
        return f"D-{d}"

    kr_quad_badge = "🔥 네 마녀의 날" if next_kr.get("is_quadruple") else "옵션만기"

    cards_html = f"""
    <div style="display:grid; grid-template-columns:repeat(auto-fit, minmax(240px, 1fr)); gap:14px; margin-bottom:28px;">
        <!-- 카드 1: 국내 파생만기일 -->
        <div style="background:var(--surface); border:1px solid rgba(59, 130, 246, 0.4); border-top:3px solid #3b82f6; border-radius:12px; padding:16px; display:flex; flex-direction:column; gap:6px;">
            <div style="display:flex; justify-content:space-between; align-items:center;">
                <span style="font-size:0.8rem; color:#93c5fd; font-weight:700;">🇰🇷 국내 파생 만기일</span>
                <span style="background:rgba(59, 130, 246, 0.2); color:#60a5fa; border:1px solid rgba(59, 130, 246, 0.4); font-size:0.75rem; font-weight:800; padding:2px 8px; border-radius:6px;">{_d_badge(next_kr.get('d_day'))}</span>
            </div>
            <div style="font-size:1.05rem; font-weight:800; color:#ffffff;">{next_kr.get('date', '-')}</div>
            <div style="font-size:0.78rem; color:#9ca3af;">
                🏷️ {next_kr.get('name', '국내 옵션만기일')}<br>
                💡 <span style="color:#60a5fa; font-weight:700;">{kr_quad_badge}</span> · 장마감 동시호가 변동성 주의
            </div>
        </div>

        <!-- 카드 2: 미국 옵션만기일 -->
        <div style="background:var(--surface); border:1px solid rgba(139, 92, 246, 0.4); border-top:3px solid #8b5cf6; border-radius:12px; padding:16px; display:flex; flex-direction:column; gap:6px;">
            <div style="display:flex; justify-content:space-between; align-items:center;">
                <span style="font-size:0.8rem; color:#c4b5fd; font-weight:700;">🇺🇸 미국 옵션 만기일</span>
                <span style="background:rgba(139, 92, 246, 0.2); color:#a78bfa; border:1px solid rgba(139, 92, 246, 0.4); font-size:0.75rem; font-weight:800; padding:2px 8px; border-radius:6px;">{_d_badge(next_us.get('d_day'))}</span>
            </div>
            <div style="font-size:1.05rem; font-weight:800; color:#ffffff;">{next_us.get('date', '-')}</div>
            <div style="font-size:0.78rem; color:#9ca3af;">
                🏷️ {next_us.get('name', '미국 옵션만기일')}<br>
                💡 뉴욕 증시 매월 셋째 주 금요일 파생 청산
            </div>
        </div>

        <!-- 카드 3: MSCI 정기변경 -->
        <div style="background:var(--surface); border:1px solid rgba(245, 158, 11, 0.4); border-top:3px solid #f59e0b; border-radius:12px; padding:16px; display:flex; flex-direction:column; gap:6px;">
            <div style="display:flex; justify-content:space-between; align-items:center;">
                <span style="font-size:0.8rem; color:#fde68a; font-weight:700;">💰 MSCI 리밸런싱</span>
                <span style="background:rgba(245, 158, 11, 0.2); color:#fbbf24; border:1px solid rgba(245, 158, 11, 0.4); font-size:0.75rem; font-weight:800; padding:2px 8px; border-radius:6px;">{_d_badge(msci.get('d_day'))}</span>
            </div>
            <div style="font-size:1.05rem; font-weight:800; color:#ffffff;">{msci.get('date', '-')}</div>
            <div style="font-size:0.78rem; color:#9ca3af;">
                🏷️ {msci.get('title', 'MSCI 반기 리뷰')}<br>
                💡 <span style="color:#fbbf24; font-weight:700;">패시브 수천억 유입</span> · 편입 유력주 종가베팅 타겟
            </div>
        </div>

        <!-- 카드 4: 한국은행 금통위 -->
        <div style="background:var(--surface); border:1px solid rgba(16, 185, 129, 0.4); border-top:3px solid #10b981; border-radius:12px; padding:16px; display:flex; flex-direction:column; gap:6px;">
            <div style="display:flex; justify-content:space-between; align-items:center;">
                <span style="font-size:0.8rem; color:#a7f3d0; font-weight:700;">🏛️ 한국은행 금통위</span>
                <span style="background:rgba(16, 185, 129, 0.2); color:#34d399; border:1px solid rgba(16, 185, 129, 0.4); font-size:0.75rem; font-weight:800; padding:2px 8px; border-radius:6px;">{_d_badge(bok.get('d_day'))}</span>
            </div>
            <div style="font-size:1.05rem; font-weight:800; color:#ffffff;">{bok.get('date', '-')}</div>
            <div style="font-size:0.78rem; color:#9ca3af;">
                🏷️ 한국은행 기준금리 결정 회의<br>
                💡 금융/건설/환율 섹터 변동성 분기점
            </div>
        </div>
    </div>
    """

    # ---------------------------------------------------------
    # 3. 확정된 주주환원 자사주 소각 레이더 (시총 대비 비중 % 정밀 산출)
    # ---------------------------------------------------------
    burn_rows_html = []
    for b in burn_catalysts[:6]:
        ratio = b.get("ratio_pct", 0.0)
        boost = b.get("boost_score", 0)
        b_d = b.get("d_day")
        d_str = f"D-{b_d}" if b_d is not None and b_d >= 0 else "예정"

        if boost >= 10:
            badge_html = '<span style="background:rgba(239,68,68,0.22); color:#f87171; border:1px solid rgba(239,68,68,0.4); padding:2px 8px; border-radius:6px; font-weight:800; font-size:0.75rem;">🔥 초특급 (+10점)</span>'
        elif boost >= 7:
            badge_html = '<span style="background:rgba(245,158,11,0.22); color:#fbbf24; border:1px solid rgba(245,158,11,0.4); padding:2px 8px; border-radius:6px; font-weight:800; font-size:0.75rem;">🚀 대형호재 (+7점)</span>'
        elif boost >= 4:
            badge_html = '<span style="background:rgba(59,130,246,0.22); color:#60a5fa; border:1px solid rgba(59,130,246,0.4); padding:2px 8px; border-radius:6px; font-weight:800; font-size:0.75rem;">✨ 일반호재 (+4점)</span>'
        else:
            badge_html = '<span style="background:rgba(156,163,175,0.15); color:#9ca3af; padding:2px 8px; border-radius:6px; font-size:0.75rem;">⚪ 단순소각</span>'

        ai_sc = b.get("ai_score")
        ai_badge_html = ""
        if ai_sc is not None:
            if ai_sc >= 80:
                ai_sty = "background:rgba(16,185,129,0.22); color:#34d399; border:1px solid rgba(16,185,129,0.45);"
            elif ai_sc >= 65:
                ai_sty = "background:rgba(245,158,11,0.22); color:#fbbf24; border:1px solid rgba(245,158,11,0.45);"
            else:
                ai_sty = "background:rgba(239,68,68,0.18); color:#f87171; border:1px solid rgba(239,68,68,0.4);"
            ai_badge_html = f'<span style="{ai_sty} padding:2px 8px; border-radius:6px; font-weight:800; font-size:0.75rem;">AI {ai_sc}점 · {b.get("ai_verdict", "")}</span>'

        meta_str = ""
        if b.get("val_eok") is not None:
            cum_r = float(b.get("cum_ret_pct", 0.0) or 0.0)
            mfe_r = float(b.get("max_ret_pct", 0.0) or 0.0)
            r_col = "#4ade80" if cum_r >= 0 else "#f87171"
            meta_str = (
                f'<span style="font-size:0.74rem; color:#94a3b8;">'
                f'거래 {b.get("val_eok", 0):.0f}억 · 이격 {b.get("disp20_pct", 0):+.1f}% · '
                f'포착후 <b style="color:{r_col};">{cum_r:+.2f}%</b> (최고 {mfe_r:+.2f}%)'
                f'</span>'
            )

        sig_tag = b.get("entry_signal", "")
        sig_badge_html = ""
        if sig_tag:
            if "박스권" in sig_tag:
                s_sty = "background:rgba(16,185,129,0.28); color:#6ee7b7; border:1px solid rgba(16,185,129,0.55);"
            elif "눌림목" in sig_tag:
                s_sty = "background:rgba(59,130,246,0.24); color:#93c5fd; border:1px solid rgba(59,130,246,0.5);"
            elif "과열" in sig_tag:
                s_sty = "background:rgba(239,68,68,0.2); color:#fca5a5; border:1px solid rgba(239,68,68,0.45);"
            else:
                s_sty = "background:rgba(148,163,184,0.16); color:#cbd5e1; border:1px solid rgba(148,163,184,0.35);"
            sig_badge_html = f'<span style="{s_sty} padding:2px 8px; border-radius:6px; font-weight:800; font-size:0.75rem;">{sig_tag}</span>'

        is_golden = bool(b.get("is_golden_burn", False))
        golden_badge_html = (
            '<span style="background:linear-gradient(135deg, rgba(251,191,36,0.28), rgba(16,185,129,0.28)); color:#fde68a; border:1px solid rgba(251,191,36,0.65); padding:2px 8px; border-radius:6px; font-weight:800; font-size:0.75rem;">💎 황금타점 (3대조건)</span>'
            if is_golden else ""
        )
        row_style = (
            "background:rgba(251,191,36,0.07); border:1px solid rgba(251,191,36,0.55);"
            if is_golden else
            "background:rgba(255,255,255,0.02); border:1px solid var(--border);"
        )

        burn_rows_html.append(f"""
        <div class="burn-radar-row" data-golden="{'1' if is_golden else '0'}" style="{row_style} border-radius:10px; padding:12px 16px; display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px;">
            <div style="display:flex; flex-direction:column; gap:4px;">
                <div style="display:flex; align-items:center; gap:8px; flex-wrap:wrap;">
                    <span style="font-weight:800; font-size:0.95rem; color:#ffffff;">{b.get('corp_name')}</span>
                    <span style="font-size:0.78rem; background:rgba(239,68,68,0.15); color:#fca5a5; padding:2px 8px; border-radius:6px; font-weight:700;">시총 대비 {ratio:.2f}% 소각</span>
                    <span style="font-size:0.75rem; color:#9ca3af;">예정일: {b.get('burn_date', '-')} ({d_str})</span>
                </div>
                {meta_str}
            </div>
            <div style="display:flex; align-items:center; gap:6px; flex-wrap:wrap;">
                {golden_badge_html}
                {sig_badge_html}
                {ai_badge_html}
                {badge_html}
            </div>
        </div>
        """)

    bt_sum = event_intel.get("burn_track_summary") or {}
    bt_bar_html = ""
    if bt_sum.get("total", 0) > 0:
        avg_r = float(bt_sum.get("avg_ret", 0.0) or 0.0)
        avg_m = float(bt_sum.get("avg_mfe", 0.0) or 0.0)
        wr = float(bt_sum.get("win_rate", 0.0) or 0.0)
        r_col = "#4ade80" if avg_r >= 0 else "#f87171"
        bt_bar_html = f"""
        <div style="margin-top:10px; padding:10px 14px; border-radius:10px; background:rgba(15,23,42,0.55); border:1px solid rgba(255,255,255,0.08); display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px; font-size:0.78rem; color:#cbd5e1;">
            <span>📊 <b>일정매매 모의 검증 (Paper Track)</b> · 추적 <b>{bt_sum['total']}건</b></span>
            <span>평균 누적 <b style="color:{r_col};">{avg_r:+.2f}%</b> · 평균 최고수익 <b style="color:#60a5fa;">{avg_m:+.2f}%</b> · 승률 <b>{wr:.1f}%</b></span>
        </div>
        """

    golden_cnt = sum(1 for b in burn_catalysts[:6] if b.get("is_golden_burn"))
    shown_cnt = len(burn_rows_html)
    burn_section_html = f"""
    <div style="background:var(--surface); border:1px solid var(--border); border-radius:14px; padding:20px; margin-bottom:28px;">
        <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:10px; margin-bottom:14px;">
            <div>
                <span style="font-size:1.05rem; font-weight:800; color:#fbbf24;">🔥 확정된 주주환원: 자사주 영구 소각 레이더 (시총 5%+ 선별)</span>
                <div style="font-size:0.78rem; color:#9ca3af; margin-top:3px;">
                    💡 <b>💎 진(眞) 황금타점 4대조건</b>: ① 시총 5%↑ · ② 20일 이격 -5~+10%(지지) · ③ 거래대금 30억↑ · ④ <b>🟢 눌림반등 전용</b> (권장 전략B: 손절 -5% · +5% 40% 익절 · 잔량 -2.5% 트레일링 · 최대 15일)
                </div>
            </div>
            <div style="display:flex; align-items:center; gap:6px; flex-wrap:wrap;">
                <button type="button" id="btn-burn-golden" onclick="filterBurnRadar('golden')" style="cursor:pointer; background:rgba(251,191,36,0.14); color:#fde68a; border:1px solid rgba(251,191,36,0.45); border-radius:8px; padding:4px 10px; font-size:0.76rem; font-weight:800;">💎 황금타점만 보기 ({golden_cnt})</button>
                <button type="button" id="btn-burn-all" onclick="filterBurnRadar('all')" style="cursor:pointer; background:rgba(59,130,246,0.28); color:#ffffff; border:1px solid rgba(59,130,246,0.6); border-radius:8px; padding:4px 10px; font-size:0.76rem; font-weight:800;">전체 5%+ 보기 ({shown_cnt})</button>
            </div>
        </div>
        <div id="burn-radar-list" style="display:flex; flex-direction:column; gap:8px;">
            {''.join(burn_rows_html) if burn_rows_html else '<div class="empty-card">최근 30일 이내 공시된 시총 5% 이상 자사주 소각 건이 없습니다.</div>'}
        </div>
        <div id="burn-golden-empty" class="empty-card" style="display:none; margin-top:8px;">⏳ 현재 3대 황금타점(비과열 · 시총 5%+ · 눌림반등/박스돌파)을 모두 충족한 종목이 없습니다. 눌림 조정 후 반등 시 자동 포착됩니다.</div>
        {bt_bar_html}
    </div>
    <script>
    function filterBurnRadar(mode) {{
        var rows = document.querySelectorAll('#burn-radar-list .burn-radar-row');
        var shown = 0;
        rows.forEach(function(el) {{
            var ok = (mode === 'all') || (el.getAttribute('data-golden') === '1');
            el.style.display = ok ? 'flex' : 'none';
            if (ok) shown++;
        }});
        var emptyEl = document.getElementById('burn-golden-empty');
        if (emptyEl) emptyEl.style.display = (mode === 'golden' && shown === 0) ? 'block' : 'none';
        var bG = document.getElementById('btn-burn-golden');
        var bA = document.getElementById('btn-burn-all');
        if (bG && bA) {{
            bG.style.background = (mode === 'golden') ? 'rgba(251,191,36,0.34)' : 'rgba(251,191,36,0.14)';
            bA.style.background = (mode === 'all') ? 'rgba(59,130,246,0.28)' : 'rgba(148,163,184,0.12)';
        }}
    }}
    </script>
    """

    # ---------------------------------------------------------
    # 4. 글로벌 산업 박람회 & 학회 (호재 D-Day)
    # ---------------------------------------------------------
    expo_items = [c for c in upcoming_catalysts if c.get("category") == "EXPO_CONFERENCE"]
    expo_cards_html = []
    for ex in expo_items:
        sec_tags = "".join([f"<span style='background:rgba(20,184,166,0.15); color:#2dd4bf; border:1px solid rgba(20,184,166,0.3); font-size:0.72rem; padding:2px 6px; border-radius:4px;'>#{s}</span>" for s in ex.get("sectors", [])])
        impact_badge = "🔥 최상급 모멘텀" if ex.get("impact") == "HIGH" else ("⚠️ 경영진 변동성 주의" if ex.get("impact") == "WATCH" else "✨ 주요 모멘텀")
        expo_cards_html.append(f"""
        <div style="background:rgba(255,255,255,0.02); border:1px solid rgba(20, 184, 166, 0.35); border-radius:10px; padding:14px 16px; display:flex; flex-direction:column; gap:6px;">
            <div style="display:flex; justify-content:space-between; align-items:center;">
                <span style="font-size:0.95rem; font-weight:800; color:#2dd4bf;">{ex.get('title')}</span>
                <span style="background:rgba(20, 184, 166, 0.2); color:#5eead4; font-size:0.75rem; font-weight:800; padding:2px 8px; border-radius:6px;">{_d_badge(ex.get('d_day'))} ({ex.get('date')})</span>
            </div>
            <div style="font-size:0.78rem; color:#d1d5db; line-height:1.45;">
                {ex.get('description', '')}
            </div>
            <div style="display:flex; justify-content:space-between; align-items:center; margin-top:4px; flex-wrap:wrap; gap:6px;">
                <div style="display:flex; gap:4px; flex-wrap:wrap;">{sec_tags}</div>
                <span style="font-size:0.72rem; color:#fde68a; font-weight:700;">{impact_badge}</span>
            </div>
        </div>
        """)

    expo_section_html = f"""
    <div style="background:var(--surface); border:1px solid var(--border); border-radius:14px; padding:20px; margin-bottom:28px;">
        <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:10px; margin-bottom:14px;">
            <div>
                <span style="font-size:1.05rem; font-weight:800; color:#2dd4bf;">🎪 글로벌 주요 산업 박람회 & 학회 (D-Day 모멘텀)</span>
                <div style="font-size:0.78rem; color:#9ca3af; margin-top:3px;">
                    💡 글로벌 전시회/학회는 <b>개최 3~7일 전 선취매 랠리</b>가 발생하며, 행사 당일에는 재료소멸 차익실현으로 대응합니다. (오너리스크 발생 시 맹목적 매수 금지)
                </div>
            </div>
            <span style="font-size:0.75rem; color:#9ca3af;">연간 공식 마스터 캘린더</span>
        </div>
        <div style="display:grid; grid-template-columns:repeat(auto-fit, minmax(min(100%, 300px), 1fr)); gap:12px;">
            {''.join(expo_cards_html) if expo_cards_html else '<div class="empty-card">향후 45일 이내 예정된 대형 글로벌 전시회/학회가 없습니다.</div>'}
        </div>
    </div>
    """

    monthly_grid_html = _render_monthly_schedule_grid(event_intel)

    return f"""
    <div style="display:flex; flex-direction:column; gap:6px;">
        <!-- 상단 헤더 안내문 -->
        <div style="font-size:0.8rem; color:#9ca3af; margin-bottom:12px; display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:6px;">
            <span>💡 <b>BiniStock 인텔리전스</b>: 야간 경제지표 폭탄을 피하는 <b>방패(Risk Guard)</b>와 확정된 호재 일정을 선취매하는 <b>창(Catalyst Booster)</b>을 실시간 가동합니다.</span>
            <span style="font-size:0.75rem; color:#38bdf8;">동기화: {updated_at}</span>
        </div>

        {banner_html}
        {monthly_grid_html}
        {cards_html}
        {burn_section_html}
        {expo_section_html}
    </div>
    """

