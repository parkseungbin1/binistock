"""
비니stock 웹 대시보드 (index.html) 정적 생성 스크립트
실시간 시황 데이터, E-mini 나스닥 선물, 외인/기관 수급, 최근 핵심 공시를 수집하여
초프리미엄 반응형 다크모드 대시보드(HTML/CSS)를 생성합니다.
"""
import json
import os
import sys
from datetime import datetime, timezone, timedelta
from pathlib import Path

# Windows 콘솔 출력 인코딩 안전화
if hasattr(sys.stdout, 'reconfigure'):
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass

sys.path.insert(0, str(Path(__file__).parent))

from src.market_score import (
    fetch_nasdaq_futures,
    fetch_naver_index,
    fetch_usdkrw,
    fetch_cnn_fear_greed,
    fetch_kr_market,
    fetch_vix,
    fetch_us10y,
    get_market_score_message,
)
from src import recommender
from src.closing_filters import MIN_SCORE as CLOSING_MIN_SCORE  # 종가 카드 기준 점수 (2026-12-11 90→85)

KST = timezone(timedelta(hours=9))


def _bot_gate_badge(score, card_theme: str, risk, filter_block: str = '') -> str:
    """종가/조건식/스윙 카드에 매매봇 4단계 컷오프(config.get_effective_min_scores 미러) 기준 매수 대상 여부 배지 표시 (화면 전용)"""
    try:
        is_swing = (card_theme == 'theme-swing')
        if card_theme not in ('theme-closing', 'theme-condition', 'theme-swing'):
            return ''
        r = int(round(float(risk)))
        if r <= 40:
            cut = 82 if is_swing else CLOSING_MIN_SCORE
        elif r <= 60:
            cut = 85 if is_swing else CLOSING_MIN_SCORE  # 봇 표준장 종가 컷 85 (2026-12-11)
        elif r <= 70:
            cut = None if is_swing else 95
        else:
            cut = None
        if cut is None:
            txt, col = f'🚫 시장 안전 {100 - r}점 봇 매수 차단', '#f87171'
        elif filter_block:  # 종가 필터에 걸린 카드는 점수와 무관하게 탈락 사유를 우선 표시 (2026-12-17 옵션 B)
            _why = str(filter_block).replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;').replace('"', '&quot;')
            txt, col = f'⏸️ 필터 관망 · 봇 자동매수 제외 ({_why})', '#fbbf24'
        elif float(score) < cut:
            txt, col = f'⏸️ 관망 (봇 컷 {cut}점 미달)', '#fbbf24'
        else:
            txt, col = f'✅ 봇 매수 기준 충족 ({cut}점↑)', '#34d399'
        return f'<div class="rec-gate-badge" style="margin:4px 0 2px 0;font-size:0.76rem;font-weight:700;color:{col};">{txt}</div>'
    except Exception:
        return ''


def generate_html():
    now_kst = datetime.now(KST)
    now_str = now_kst.strftime("%Y-%m-%d %H:%M:%S KST")
    ko_weekdays = ['월', '화', '수', '목', '금', '토', '일']
    guide_date_badge = f"{now_kst.strftime('%Y-%m-%d')} ({ko_weekdays[now_kst.weekday()]}) 최신"
    guide_date_label = f"{now_kst.strftime('%Y년 %m월 %d일')} ({ko_weekdays[now_kst.weekday()]})"

    # 1. 시황 지표 수집
    fut_price, fut_ratio = fetch_nasdaq_futures()
    nas_close, nas_ratio = fetch_naver_index('.IXIC')
    sox_close, sox_ratio = fetch_naver_index('.SOX')
    dax_close, dax_ratio = fetch_naver_index('.GDAXI')
    fx_close, fx_ratio, fx_diff = fetch_usdkrw()
    cnn_score, cnn_rating = fetch_cnn_fear_greed()
    vix_close, vix_ratio = fetch_vix()
    us10y_price, us10y_diff = fetch_us10y()

    kp_close, kp_ratio, kp_for, kp_inst, kp_for_num, kp_inst_num = fetch_kr_market('KOSPI')
    kd_close, kd_ratio, kd_for, kd_inst, kd_for_num, kd_inst_num = fetch_kr_market('KOSDAQ')

    # 2-0. 실시간 복합 AI 리스크 사전 계산 & AI 실전 추천 종목 1회 선행 스캔 (가이드 메시지 이중 스캔 방지)
    try:
        from src.risk_score import compute_risk_score
        vix_val_init = float(str(vix_close).replace(',', '')) if vix_close else 20.0
        pre_risk_ctx = {
            'fut_ratio': fut_ratio if fut_ratio is not None else 0.0,
            'sox_ratio': sox_ratio if sox_ratio is not None else 0.0,
            'kp_ratio': kp_ratio if kp_ratio is not None else 0.0,
            'kd_ratio': kd_ratio if kd_ratio is not None else 0.0,
            'kp_for_num': kp_for_num if kp_for_num is not None else 0,
            'kp_inst_num': kp_inst_num if kp_inst_num is not None else 0,
            'kd_for_num': kd_for_num if kd_for_num is not None else 0,
            'kd_inst_num': kd_inst_num if kd_inst_num is not None else 0,
            'fx_ratio': fx_ratio if fx_ratio is not None else 0.0,
            'fx_close': fx_close if fx_close else 1350.0,
            'cnn_score': cnn_score if cnn_score is not None else 50.0,
            'vix': vix_val_init,
            'us10y': us10y_diff if us10y_diff is not None else 0.0,
        }
        pre_ai_risk = compute_risk_score(pre_risk_ctx)
    except Exception:
        pre_ai_risk = 50

    market_ctx = {
        'fut_ratio': fut_ratio,
        'kp_for_num': kp_for_num,
        'kd_for_num': kd_for_num,
        'cnn_score': cnn_score,
        'vix_close': vix_close,
        'ai_risk_score': pre_ai_risk,
    }
    try:
        rec_data = recommender.get_recommendations(market_context=market_ctx)
        rec_regime = rec_data.get('regime', {})
        closing_picks = rec_data.get('closing', [])
        swing_picks = rec_data.get('swing', [])
        breakout_picks = rec_data.get('breakout', [])
        pullback_picks = rec_data.get('pullback', [])
        condition_picks = rec_data.get('condition', [])
        condition_meta = rec_data.get('condition_meta', {})
        hot_sectors = rec_data.get('hot_sectors', [])
    except Exception as e:
        print(f"추천 종목 수집 실패: {e}")
        fallback = recommender.get_fallback_recommendations()
        rec_data = fallback
        rec_regime = fallback.get('regime', {})
        closing_picks = fallback['closing']
        swing_picks = fallback['swing']
        breakout_picks = fallback.get('breakout', [])
        pullback_picks = fallback.get('pullback', [])
        condition_picks = fallback.get('condition', [])
        condition_meta = fallback.get('condition_meta', {})
        hot_sectors = fallback.get('hot_sectors', [])

    # 2. 4대 가이드 메시지 수집 (선행 캐싱된 추천 데이터 즉시 재사용)
    guide_0740 = get_market_score_message('morning_740')
    guide_0840 = get_market_score_message('morning_840')
    guide_1510 = get_market_score_message('closing')
    guide_1940 = get_market_score_message('night')

    # Python 3.12 미만 호환 + JS 템플릿 리터럴 안전 이스케이프 (\, `, ${, </script>)
    def _esc_js_tpl(txt: str) -> str:
        return (
            str(txt)
            .replace('\\', '\\\\')
            .replace('`', '\\`')
            .replace('${', '\\${')
            .replace('</script>', '<\\/script>')
        )

    g0740_js = _esc_js_tpl(guide_0740)
    g0840_js = _esc_js_tpl(guide_0840)
    g1510_js = _esc_js_tpl(guide_1510)
    g1940_js = _esc_js_tpl(guide_1940)

    hm_kst = now_kst.hour * 100 + now_kst.minute
    is_closing_window = (now_kst.weekday() < 5) and (1500 <= hm_kst <= 2359)

        # 2-X. 오늘의 시장 흐름 (머니플로우) 데이터 로드 & HTML 렌더링
    try:
        from src.market_flow import get_market_flow_data, render_market_flow_html
        flow_data = get_market_flow_data()
        market_flow_html = render_market_flow_html(flow_data)
    except Exception as e:
        print(f"시장 흐름 데이터 로드 실패: {e}")
        market_flow_html = '<div class="empty-card">시장 흐름 데이터를 불러오지 못했습니다.</div>'

    # 2-Y. BiniStock 주요일정 & 모멘텀 레이더 데이터 로드 & HTML 렌더링
    event_intel = {}
    calendar_dashboard_html = ""
    cal_tab_pill = "D-Day 일정 레이더"
    try:
        from src.calendar_view import render_calendar_dashboard_html
        from src.event_manager import build_and_save_event_intelligence
        event_intel = rec_data.get('event_intelligence') or build_and_save_event_intelligence()
        calendar_dashboard_html = render_calendar_dashboard_html(event_intel)
        if event_intel.get("overnight_risk", {}).get("is_friday"):
            cal_tab_pill = "🛡️ 주말 리스크 방어"
        elif event_intel.get("overnight_risk", {}).get("level") == "RED":
            cal_tab_pill = "🚨 야간 폭탄 경보"
        elif event_intel.get("overnight_risk", {}).get("level") == "YELLOW":
            cal_tab_pill = "⚠️ 지표 주의 구간"
        else:
            cal_tab_pill = "🟢 안전 구간"
    except Exception as e:
        print(f"주요일정 대시보드 렌더링 실패: {e}")
        calendar_dashboard_html = '<div class="empty-card">주요일정 데이터를 불러오지 못했습니다.</div>'

    # 2-2. AI 실시간 복합 리스크 스코어 계산 (0~100)
    breadth_val = rec_data.get('breadth_pct', 50.0) if isinstance(rec_data, dict) else 50.0
    kp_pb = 0.0
    kd_pb = 0.0
    try:
        from src.risk_score import compute_risk_score, get_risk_assessment, fetch_index_intraday_pullback
        vix_val = float(str(vix_close).replace(',', '')) if vix_close else 20.0
        kp_pb = fetch_index_intraday_pullback("KOSPI")
        kd_pb = fetch_index_intraday_pullback("KOSDAQ")
        risk_ctx = {
            'fut_ratio': fut_ratio if fut_ratio is not None else 0.0,
            'sox_ratio': sox_ratio if sox_ratio is not None else 0.0,
            'kp_ratio': kp_ratio if kp_ratio is not None else 0.0,
            'kd_ratio': kd_ratio if kd_ratio is not None else 0.0,
            'kp_for_num': kp_for_num if kp_for_num is not None else 0,
            'kp_inst_num': kp_inst_num if kp_inst_num is not None else 0,
            'kd_for_num': kd_for_num if kd_for_num is not None else 0,
            'kd_inst_num': kd_inst_num if kd_inst_num is not None else 0,
            'kp_pullback_pctp': kp_pb,
            'kd_pullback_pctp': kd_pb,
            'breadth_pct': breadth_val,
            'fx_ratio': fx_ratio if fx_ratio is not None else 0.0,
            'fx_close': fx_close if fx_close else 1350.0,
            'cnn_score': cnn_score if cnn_score is not None else 50.0,
            'vix': vix_val,
            'us10y': us10y_diff if us10y_diff is not None else 0.0,
        }
        ai_risk_score = compute_risk_score(risk_ctx)
        assessment = get_risk_assessment(ai_risk_score)
        risk_grade = assessment['grade']
        risk_color = assessment['color']
        risk_badge_class = assessment['badge_class']
        if ai_risk_score <= 40:
            regime_cutoff_badge = f"🟢 강세·안정장 자동 완화 (종가 {CLOSING_MIN_SCORE}점↑ · 스윙 82점↑)"
        elif ai_risk_score <= 60:
            regime_cutoff_badge = f"🟡 표준 기준 (종가 {CLOSING_MIN_SCORE}점↑ · 스윙 85점↑)"
        elif ai_risk_score <= 70:
            regime_cutoff_badge = "🟠 약세 역추세 예외 (종가 95점↑ 소액30% · 스윙 차단)"
        else:
            regime_cutoff_badge = "🔴 패닉장 전면 차단 (신규 매수 0%)"
        risk_desc = f"{assessment['desc']} <span style='color:#93c5fd; font-weight:600;'>[v2.0 황금비율: 국내체력 53% : 글로벌 47% | 상승종목 {breadth_val:.1f}% · 지수윗꼬리 {kp_pb:.2f}%p]</span> <span style='color:#fde68a; font-weight:700;'>| {regime_cutoff_badge}</span>"
    except Exception as e:
        print(f"리스크 스코어 계산 실패: {e}")
        ai_risk_score = 50
        risk_grade = "주의 (중위험)"
        risk_color = "#f59e0b"
        risk_badge_class = "risk-caution"
        risk_desc = "단기 변동성 주의: 분할 매수 및 익절 원칙 준수"
    market_health_score = max(0, min(100, 100 - int(round(float(ai_risk_score)))))

    try:
        from src.track_record import get_latest_closing_record, render_monthly_history_html, evaluate_latest_performance
        for _ in range(5):
            if not evaluate_latest_performance():
                break
        latest_record = get_latest_closing_record()
    except Exception as e:
        print(f"⚠️ 최신 종가베팅 기록 로드 실패: {e}")
        latest_record = None

    try:
        from src.condition_track_record import evaluate_condition_performance
        for _ in range(5):
            if not evaluate_condition_performance():
                break
    except Exception as e:
        print(f"⚠️ 조건식 섀도우 성과 평가 실패: {e}")

    try:
        from src.track_record import get_self_tuning_insights
        tuning_info = get_self_tuning_insights()
    except Exception:
        tuning_info = {'win_rate': 75.0, 'rr_ratio': 2.15, 'half_kelly_pct': 60.0, 'top_sectors_summary': '반도체, 전력/원전'}

    kelly_win_rate = tuning_info.get('win_rate', 75.0)
    kelly_rr = tuning_info.get('rr_ratio', 2.15)
    kelly_base_pct = tuning_info.get('half_kelly_pct', 60.0)
    if ai_risk_score > 60:
        recommended_invest_pct = 0
    else:
        recommended_invest_pct = int(round(max(25.0, min(72.0, kelly_base_pct * (1.0 - (ai_risk_score / 115.0))))))

    # 칼만 필터(Kalman Filter) 기반 최근 승률 적응형 켈리 자기보정 적용
    try:
        from src.kalman_kelly import calibrate_kelly_with_kalman
        kalman_res = calibrate_kelly_with_kalman(base_invest_pct=recommended_invest_pct, risk_score=ai_risk_score)
        kalman_win_rate = kalman_res['filtered_win_rate']
        kalman_rr = kalman_res['filtered_rr_ratio']
        kalman_mom = kalman_res['momentum_label']
        if ai_risk_score <= 60 and kalman_res.get('calibrated_pct', 0) > 0:
            recommended_invest_pct = int(round(kalman_res['calibrated_pct']))
        elif ai_risk_score > 60:
            recommended_invest_pct = 0
    except Exception as e:
        print(f"⚠️ 칼만 켈리 보정 실패(기본 켈리값 사용): {e}")
        kalman_res = None
        kalman_win_rate = kelly_win_rate
        kalman_rr = kelly_rr
        kalman_mom = "⚖️ 정상 중립"

    # 고정 투입률 표시 (2026-12-11: 봇이 칼만 대신 고정 투입률 사용, 봇 config.INVEST_PCT_FIXED 와 같은 값). 시장 안전 차단(리스크 >60 → 0%)은 그대로
    kalman_ref_pct = recommended_invest_pct
    fixed_invest_pct = float(os.getenv('INVEST_PCT_FIXED', '60') or 0)
    if fixed_invest_pct > 0 and ai_risk_score <= 60:
        recommended_invest_pct = int(round(fixed_invest_pct))
    if fixed_invest_pct <= 0:
        invest_mode_note = "🤖 칼만 적응형 투입률"
    elif ai_risk_score > 60:
        invest_mode_note = f"🚨 시장 안전 차단으로 오늘 0% (평소 고정 {int(round(fixed_invest_pct))}%)"
    else:
        invest_mode_note = f"📌 고정 투입률 {int(round(fixed_invest_pct))}% (손실 브레이크 걸리면 40%) · 칼만 참고값 {kalman_ref_pct}%"

    # 종가베팅(15:10)은 익일 09:00~09:20 시초가 대응 전략이므로:
    # - 15:00~15:45 정규장 마감 구간: 당일 실시간 선별 종목 표시
    # - 이전 거래일 종목: 익일 시초가 검증 완료(closing_evaluated) 또는 09:25 이후 장중에는 메인 탭 초기화 (성과 탭에만 보존)
    today_str_kst = now_kst.strftime('%Y-%m-%d')
    if not is_closing_window and latest_record and latest_record.get('picks'):
        closing_ref_date = latest_record['date']
        closing_evaluated = bool(latest_record.get('evaluated', False))
        is_past_closing_pick = (closing_ref_date < today_str_kst)
        if is_past_closing_pick and (closing_evaluated or hm_kst >= 925 or now_kst.weekday() >= 5):
            closing_picks = []
        else:
            closing_picks = latest_record['picks']
    elif is_closing_window and hm_kst > 1545 and latest_record and latest_record.get('date') == today_str_kst and latest_record.get('picks'):
        # 15:45 이후 재빌드 시: 당일 15:10 기록에 90점+ 공식 추천주가 있으면 퇴보 방지 보존,
        # 반대로 15:10 기록이 90점 미만 관망이었는데 최신 스캔에서 90점+ 종목이 나왔으면 최신 결과 반영
        _is_official = lambda p: int(p.get('score', 0)) >= CLOSING_MIN_SCORE and not p.get('is_sub_threshold') and not p.get('gap_d5_block') and '관망' not in str(p.get('status', ''))  # 필터 관망 제외
        saved_has_90 = any(_is_official(p) for p in latest_record['picks'])
        live_has_90 = any(_is_official(p) for p in (closing_picks or []))
        closing_ref_date = today_str_kst
        closing_evaluated = bool(latest_record.get('evaluated', False))
        if saved_has_90 or not live_has_90:
            closing_picks = latest_record['picks']
    else:
        closing_ref_date = today_str_kst
        closing_evaluated = False

    if is_closing_window:
        short_ref_date = closing_ref_date[5:] if len(str(closing_ref_date)) >= 10 else closing_ref_date
        closing_tab_title = "⚡ 오늘 15:10 종가베팅"
        closing_tab_pill = f"{short_ref_date} 골든타임 · 익일 +3~5%"
        closing_banner_html = f"<b>🎯 오늘({closing_ref_date}) 15:10 종가베팅 추천 종목</b>: 오후 15:10~15:30 매수 체결 → 익일 08:00~08:49 NXT 프리마켓 +3.0%↑ 선익절 + 09:00:15 잔량 시초가 시장가 전량 청산"
    else:
        short_ref_date = closing_ref_date[5:] if len(str(closing_ref_date)) >= 10 else closing_ref_date
        if not closing_picks and closing_ref_date < today_str_kst:
            closing_tab_title = "⚡ 15:20 종가베팅"
            closing_tab_pill = "오늘 15:10 선별 대기"
            closing_banner_html = (
                f"<b>🎯 직전({closing_ref_date}) 종가베팅 시초가 검증 완료</b>: 장중 메인 추천 목록 초기화 완료 · "
                "지난 결과는 <b>[📊 1개월 종가베팅 성과]</b> 탭에 보존됩니다 (오늘 15:10 정규장 마감 시 새 종목 자동 선별)"
            )
        elif closing_evaluated:
            closing_tab_title = "⚡ 15:20 종가베팅"
            closing_tab_pill = f"{short_ref_date} 검증완료 · 익일 +3~5%"
            closing_banner_html = f"<b>🎯 직전({closing_ref_date}) 종가베팅 시초가 검증 완료</b>: 익일 시초가 매도 완료 구간 (오늘 15:10 정규장 마감 시 새로운 종목으로 자동 교체됩니다)"
        else:
            closing_tab_title = "⚡ 15:20 종가베팅"
            closing_tab_pill = f"{short_ref_date} 매수대응 · 익일 +3~5%"
            closing_banner_html = f"<b>🎯 직전({closing_ref_date}) 종가베팅 공식 추천 종목</b>: 오늘 아침 08:00~08:49 NXT +3.0%↑ 선익절 + 09:00:15 잔량 시초가 시장가 전량 청산 대응 구간 (오늘 15:10에 새 종목 선별)"

    try:
        history_tab_html = render_monthly_history_html()
    except Exception as e:
        print(f"히스토리 탭 생성 실패: {e}")
        history_tab_html = "<div class='empty-card'>기록을 불러오는 중입니다..</div>"

    try:
        from src.swing_track_record import render_monthly_swing_history_html, evaluate_swing_performance
        evaluate_swing_performance()
        swing_history_tab_html = render_monthly_swing_history_html()
    except Exception as e:
        print(f"스윙 히스토리 탭 생성 실패: {e}")
        swing_history_tab_html = "<div class='empty-card'>스윙 기록을 불러오는 중입니다..</div>"

    # 스윙 What-If 시뮬레이터 카드 생성
    try:
        from src.swing_simulator import render_swing_simulator_card
        swing_sim_card_html = render_swing_simulator_card(swing_picks)
    except Exception as e:
        print(f"스윙 시뮬레이터 생성 실패: {e}")
        swing_sim_card_html = ""

    # 실시간 실전 트랙레코드 PF(수익지수)·MDD(최대낙폭) 요약 바 + v2.0 1년(1~12월) 백테스트 성적표 카드
    def _build_live_pf_mdd_bar(json_name: str, is_swing: bool = False) -> str:
        try:
            _fp = Path(__file__).resolve().parent / 'data' / json_name
            if not _fp.exists():
                return ""
            _hist = json.loads(_fp.read_text(encoding='utf-8')).get('history', [])
            _rets = []
            for _d in sorted(_hist, key=lambda x: str(x.get('date', ''))):
                if _d.get('blocked'):
                    continue
                for _p in _d.get('picks', []):
                    if is_swing:
                        # 진행중 종목의 최고가를 수익으로 넣지 않고, 청산 완료분만 실전 청산 가정으로 계산
                        from src.swing_track_record import swing_realized_pct
                        _v = swing_realized_pct(_p) if _p.get('completed') else None
                    else:
                        _v = _p.get('gap_pct')
                    if _v is not None:
                        _rets.append(float(_v))
            if not _rets:
                return ""
            _gw = sum(x for x in _rets if x > 0)
            _gl = abs(sum(x for x in _rets if x <= 0))
            _pf_str = f"{(_gw / _gl):.2f}" if _gl > 0 else ("∞" if _gw > 0 else "0.00")
            _pf_col = "#34d399" if (_gl == 0 and _gw > 0) or (_gl > 0 and _gw / _gl >= 1.0) else "#f87171"
            _eq = _pk = _mdd = 0.0
            for _r in _rets:
                _eq += _r
                if _eq > _pk:
                    _pk = _eq
                if _pk - _eq > _mdd:
                    _mdd = _pk - _eq
            _mdd_col = "#34d399" if _mdd < 10.0 else ("#fbbf24" if _mdd < 20.0 else "#f87171")
            return (
                '<div style="display:flex;flex-wrap:wrap;gap:10px;align-items:center;margin:8px 0 12px 0;padding:10px 14px;'
                'background:rgba(15,23,42,0.75);border:1px solid rgba(96,165,250,0.28);border-radius:10px;font-size:0.82rem;color:#e2e8f0;">'
                f'<span title="PF(Profit Factor, 수익 지수) = 총 번 돈 ÷ 총 잃은 돈. 1.0 이상이면 흑자, 클수록 좋습니다." style="cursor:help;">'
                f'📈 <b>추천 기록 PF (수익지수)</b> <b style="color:{_pf_col};font-size:0.92rem;">{_pf_str}</b> '
                '<span style="color:#94a3b8;font-size:0.74rem;">(1.0↑ 흑자 · 번돈÷잃은돈)</span></span>'
                '<span style="color:#475569;">|</span>'
                f'<span title="MDD(Maximum Drawdown, 최대 낙폭) = 최고점 대비 가장 크게 빠졌던 하락 폭. 숫자가 작을수록 안전합니다." style="cursor:help;">'
                f'🛡️ <b>추천 기록 MDD (최대낙폭)</b> <b style="color:{_mdd_col};font-size:0.92rem;">{_mdd:.1f}%</b> '
                '<span style="color:#94a3b8;font-size:0.74rem;">(작을수록 안전 · 최대하락폭)</span></span>'
                f'<span style="margin-left:auto;color:#94a3b8;font-size:0.74rem;">최근 30일 검증 {len(_rets)}건 기준</span>'
                '</div>'
            )
        except Exception:
            return ""

    closing_pf_mdd_html = _build_live_pf_mdd_bar('betting_track_record.json', is_swing=False)
    swing_pf_mdd_html = _build_live_pf_mdd_bar('swing_track_record.json', is_swing=True)

    def _fetch_index_states():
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

    def _index_badge(ok: bool, title: str, action: str, detail: str) -> str:
        if ok:
            style, sub = 'background:rgba(16,185,129,0.10);border:1px solid rgba(52,211,153,0.35);color:#d1fae5;', '#6ee7b7'
        else:
            style, sub = 'background:rgba(239,68,68,0.14);border:1px solid rgba(248,113,113,0.45);color:#fecaca;', '#fca5a5'
        return (
            '<div style="display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin:8px 0 12px 0;padding:10px 14px;'
            f'{style}border-radius:10px;font-size:0.82rem;">'
            f'<b>{title}</b><span>➔ {action}</span>'
            f'<span style="margin-left:auto;color:{sub};font-size:0.75rem;">{detail}</span>'
            '</div>'
        )

    def _build_index_badges() -> tuple:
        """(스윙 배지, 종가베팅 배지). 스윙 = 둘 다 20일선·60일선 위 + 쌍데드크로스 아님, 종가 = 코스닥 20일선 위"""
        st_ = _fetch_index_states()
        if not st_:
            return "", ""
        _lbl = lambda sym: f"{'20일선 아래' if st_[sym][1] else '20일선 위'}·{'60일선 아래' if st_[sym][2] else '60일선 위'}"
        detail = f"KOSPI {_lbl('KOSPI')} · KOSDAQ {_lbl('KOSDAQ')}"
        names = (('KOSPI', '코스피'), ('KOSDAQ', '코스닥'))
        below20 = [n for s_, n in names if st_[s_][1]]
        below60 = [n for s_, n in names if st_[s_][2]]
        both_dc = st_['KOSPI'][0] and st_['KOSDAQ'][0]
        if below20:
            sw_why = f"{'·'.join(below20)} 20일선 아래"
        elif below60:
            sw_why = f"{'·'.join(below60)} 60일선 아래"
        elif both_dc:
            sw_why = "양대 지수 5/20 데드크로스"
        else:
            sw_why = ""
        if sw_why:
            swing = _index_badge(False, f"🔴 {sw_why} — 스윙 쉬는 날", "매매봇 <b>자동 스윙 신규 매수 일시 중단</b> (기존 보유 관리는 정상)", detail)
        else:
            swing = _index_badge(True, "🟢 지수 조건 통과 (코스피·코스닥 둘 다 20일선·60일선 위)", "매매봇 <b>자동 스윙 신규 매수 가동</b> (단, 시황 리스크 60점 초과·큰 경제지표 발표 전날 밤에는 쉼)", detail)
        # 종가베팅 = 코스닥만 20일선 위 (2026-12-11~, 매매봇 CLOSING_INDEX_MA20_MODE='kosdaq'와 같은 기준)
        if st_['KOSDAQ'][1]:
            closing = _index_badge(False, "🔴 코스닥 20일선 아래 — 종가베팅 쉬는 날", "매매봇 <b>자동 종가베팅 매수 일시 중단</b>", detail)
        else:
            closing = _index_badge(True, "🟢 지수 조건 통과 (코스닥 20일선 위)", "매매봇 <b>자동 종가베팅 가동</b> (나스닥 선물 하락일·의장 연설일은 절반, 큰 경제지표 전날 밤은 쉼)", detail)
        return swing, closing

    swing_dead_cross_badge_html, closing_index_badge_html = _build_index_badges()
    backtest_1y_card_html = """
        <details open style="margin: 10px 0 14px 0; background: rgba(15, 23, 42, 0.78); border: 1px solid rgba(52, 211, 153, 0.35); border-radius: 10px; padding: 11px 14px;">
            <summary style="cursor: pointer; font-weight: 800; font-size: 0.88rem; color: #34d399; list-style: none; display: flex; justify-content: space-between; align-items: center;">
                <span>📊 v2026-12-17 NXT 최적화 백테스트 성적표 (2025-03-04 ~ 2026-12-10 · 종가1+스윙2 · 투입률 60% 실전 / 80% 참고)</span>
                <span style="font-size: 0.75rem; color: #94a3b8; font-weight: 600;">▼ 클릭해서 접기/펼치기</span>
            </summary>
            <div style="margin-top: 10px; font-size: 0.79rem; color: #cbd5e1; line-height: 1.5;">
                <div style="margin-bottom: 10px; padding: 8px 10px; background: rgba(59,130,246,0.1); border-left: 3px solid #60a5fa; border-radius: 6px;">
                    <b style="color:#93c5fd;">📖 꼭 알아둘 2가지 지표</b><br>
                    • <b>PF (수익 지수)</b> = 총 번 돈 ÷ 총 잃은 돈 → <b style="color:#34d399;">1.0 넘으면 흑자, 클수록 좋음</b> <i>(예: PF 2.75 = 100원 잃을 때 275원 벌음)</i><br>
                    • <b>MDD (최대 낙폭)</b> = 최고점에서 가장 크게 빠졌던 폭 → <b style="color:#34d399;">작을수록 안전</b> <i>(예: MDD 2.3% = 한때 고점 대비 최대 -2.3% 하락)</i>
                </div>
                <div style="font-weight: 700; color: #f8fafc; margin: 8px 0 4px;">💰 100만원 · 1천만원 · 1억원으로 NXT 출범일(2025-03-04)에 시작했다면 (복리 · 1주 단위 · 하루 규칙 4종 전부 포함)</div>
                <div style="overflow-x: auto;">
                    <table style="width:100%; border-collapse:collapse; font-size:0.76rem; text-align:center;">
                        <thead><tr style="border-bottom:1px solid #334155; color:#94a3b8;">
                            <th style="padding:5px; text-align:left;">시작 금액</th><th style="padding:5px;">버전</th><th style="padding:5px;">2025말 (60%)</th><th style="padding:5px;">최종 (60% 실전)</th><th style="padding:5px;">번 돈 (60% 실전)</th><th style="padding:5px;">투입률 80% 참고</th>
                        </tr></thead>
                        <tbody>
                            <tr style="border-bottom:1px solid rgba(51,65,85,0.5);"><td rowspan="2" style="padding:5px; text-align:left;"><b>100만원</b></td><td>기존 (12/16)</td><td>117만</td><td><b>127만</b></td><td><span style="color:#34d399;">+27만 (+26.7%)</span></td><td>137만 (+36.7%)</td></tr>
                            <tr style="border-bottom:1px solid rgba(51,65,85,0.5); background:rgba(250,204,21,0.12);"><td><b>🏆 신규 (12/17)</b></td><td>122만</td><td><b>131만</b></td><td><span style="color:#34d399;"><b>+31만 (+31.4%)</b></span></td><td><b>158만 (+58.2%)</b></td></tr>
                            <tr style="border-bottom:1px solid rgba(51,65,85,0.5);"><td rowspan="2" style="padding:5px; text-align:left;"><b>1천만원</b></td><td>기존 (12/16)</td><td>1,176만</td><td><b>1,283만</b></td><td><span style="color:#34d399;">+283만 (+28.3%)</span></td><td>1,411만 (+41.1%)</td></tr>
                            <tr style="border-bottom:1px solid rgba(51,65,85,0.5); background:rgba(250,204,21,0.12);"><td><b>🏆 신규 (12/17)</b></td><td>1,305만</td><td><b>1,458만</b></td><td><span style="color:#34d399;"><b>+458만 (+45.8%)</b></span></td><td><b>1,671만 (+67.1%)</b></td></tr>
                            <tr style="border-bottom:1px solid rgba(51,65,85,0.5);"><td rowspan="2" style="padding:5px; text-align:left;"><b>1억원</b></td><td>기존 (12/16)</td><td>1억 1,744만</td><td><b>1억 2,843만</b></td><td><span style="color:#34d399;">+2,843만 (+28.4%)</span></td><td>1억 4,133만 (+41.3%)</td></tr>
                            <tr style="border-bottom:1px solid rgba(51,65,85,0.5); background:rgba(250,204,21,0.12);"><td><b>🏆 신규 (12/17)</b></td><td>1억 3,140만</td><td><b>1억 4,745만</b></td><td><span style="color:#34d399;"><b>+4,745만 (+47.5%)</b></span></td><td><b>1억 6,943만 (+69.4%)</b></td></tr>
                        </tbody>
                    </table>
                </div>
                <div style="margin-top:4px; font-size:0.72rem; color:#94a3b8;">※ 실제 수수료(0.015%)·세금(0.20%)·매도 1틱 슬리피지·하루 규칙 4종(리스크·일정·금요일·나스닥×0.5) 전부 반영, NXT 프리장 +3% 선익절 보너스는 미포함된 보수적 계산입니다. 100만원 계좌는 1주 가격이 배정예산 125%를 넘는 고가주를 못 사 23회 건너뛰어 1천만원보다 수익률이 낮습니다.</div>
                <div style="font-weight: 700; color: #f8fafc; margin: 10px 0 4px;">💵 100만원으로 NXT 출범일 시작 · 매월 50만원 추가(21회) vs 추가 없음 (신규 12/17 · 1주 단위)</div>
                <div style="overflow-x: auto;">
                    <table style="width:100%; border-collapse:collapse; font-size:0.76rem; text-align:center;">
                        <thead><tr style="border-bottom:1px solid #334155; color:#94a3b8;"><th style="padding:5px; text-align:left;">방식</th><th style="padding:5px;">넣은 돈 합계</th><th style="padding:5px;">2025말 (60%)</th><th style="padding:5px;">최종 (60% 실전)</th><th style="padding:5px;">번 돈 (60% 실전)</th><th style="padding:5px;">80% 참고</th></tr></thead>
                        <tbody><tr style="border-bottom:1px solid rgba(51,65,85,0.5);"><td style="padding:5px; text-align:left;"><b>추가 없음 (100만원만)</b></td><td>100만</td><td>122만<br><span style="color:#94a3b8; font-size:0.68rem;">원금 100만</span></td><td><b>131만</b></td><td><span style="color:#34d399;"><b>+31만 (+31.4%)</b></span></td><td>158만 (+58.2%)</td></tr><tr style="border-bottom:1px solid rgba(51,65,85,0.5); background:rgba(250,204,21,0.12);"><td style="padding:5px; text-align:left;"><b>매월 50만원 추가 (21회)</b></td><td>1,150만</td><td>650만<br><span style="color:#94a3b8; font-size:0.68rem;">원금 550만</span></td><td><b>1,342만</b></td><td><span style="color:#34d399;"><b>+192만 (+16.7%)</b></span></td><td><b>1,433만 (+24.6%)</b></td></tr></tbody>
                    </table>
                </div>
                <div style="font-weight: 700; color: #f8fafc; margin: 10px 0 4px;">1) 기존(12/16) → 🏆 신규 v2026-12-17 실전판 황금밸런스 + 쌍끌이 우선 (NXT 이후 434일 · 투입률 60% 실전 복리 · 하루 규칙 포함)</div>
                <div style="overflow-x: auto;">
                    <table style="width:100%; border-collapse:collapse; font-size:0.76rem; text-align:center;">
                        <thead><tr style="border-bottom:1px solid #334155; color:#94a3b8;">
                            <th style="padding:5px; text-align:left;">구분</th><th style="padding:5px;">건수</th><th style="padding:5px;">승률</th><th style="padding:5px;">PF</th><th style="padding:5px;">MDD</th><th style="padding:5px;">NXT 누적(60%)</th><th style="padding:5px;">2025 (3~12월)</th><th style="padding:5px;">2026 (1~12월)</th><th style="padding:5px;">80% 참고</th>
                        </tr></thead>
                        <tbody><tr style="border-bottom:1px solid rgba(51,65,85,0.5);"><td style="padding:5px; text-align:left;">기존 규칙 합계 (12/16 기준)</td><td>144</td><td>52.8%</td><td>1.99</td><td>2.9%</td><td><span style="color:#34d399;"><b>+28.4%</b></span></td><td><span style="color:#34d399;">+17.4%</span></td><td><span style="color:#34d399;">+9.4%</span></td><td>+41.4% (MDD 3.9%)</td></tr><tr style="border-bottom:1px solid rgba(51,65,85,0.5); background:rgba(250,204,21,0.12);"><td style="padding:5px; text-align:left;"><b>🏆 신규 합계 (실전판 황금밸런스 + 쌍끌이 우선)</b></td><td>148</td><td>54.1%</td><td><b>2.75</b></td><td><b>2.3%</b></td><td><span style="color:#34d399;"><b>+47.5%</b></span></td><td><span style="color:#34d399;">+31.4%</span></td><td><span style="color:#34d399;">+12.2%</span></td><td><b>+69.6% (MDD 3.1%)</b></td></tr><tr style="border-bottom:1px solid rgba(51,65,85,0.5);"><td style="padding:5px; text-align:left;">┗ 종가베팅 (80점 · 대금≤2,000억 · 회전5%↑ · 이격10% · +3.5~15% · 쌍끌이우선)</td><td>56</td><td>58.9%</td><td>3.66</td><td>0.9%</td><td><span style="color:#34d399;"><b>+14.4%</b></span></td><td><span style="color:#34d399;">+13.6%</span></td><td><span style="color:#34d399;">+0.7%</span></td><td>+19.7%</td></tr><tr style="border-bottom:1px solid rgba(51,65,85,0.5);"><td style="padding:5px; text-align:left;">┗ 스윙 (85점 · 시총1조↑ · 고점-15% · 20일이격8% · 쌍끌이우선)</td><td>92</td><td>51.1%</td><td>2.52</td><td>2.0%</td><td><span style="color:#34d399;"><b>+29.3%</b></span></td><td><span style="color:#34d399;">+16.0%</span></td><td><span style="color:#34d399;">+11.5%</span></td><td>+40.8%</td></tr></tbody>
                    </table>
                </div>
                <div style="font-weight: 700; color: #f8fafc; margin: 10px 0 4px;">2) 신규(12/17) 2026년 월별 성과 (투입률 60% 실전 복리 · 건수 = 종가/스윙 · 월 수익 = 계좌 기준)</div>
                <div style="overflow-x: auto;">
                    <table style="width:100%; border-collapse:collapse; font-size:0.74rem; text-align:center;">
                        <thead><tr style="border-bottom:1px solid #334155; color:#94a3b8;">
                            <th style="padding:4px;">월</th><th style="padding:4px;">건수(종/스)</th><th style="padding:4px;">승률</th><th style="padding:4px;">월 수익</th><th style="padding:4px;">누적</th>
                            <th style="padding:4px; border-left:1px solid #334155;">월</th><th style="padding:4px;">건수(종/스)</th><th style="padding:4px;">승률</th><th style="padding:4px;">월 수익</th><th style="padding:4px;">누적</th>
                        </tr></thead>
                        <tbody><tr style="border-bottom:1px solid rgba(51,65,85,0.4);"><td><b>1월</b></td><td>11 (3/8)</td><td>64%</td><td><span style="color:#34d399;"><b>+0.6%</b></span></td><td><span style="color:#34d399;">+0.6%</span></td><td style="border-left:1px solid #334155;"><b>7월</b></td><td>0 (0/0)</td><td>-</td><td><span style="color:#94a3b8;"><b>+0.0%</b></span></td><td><span style="color:#34d399;">+9.6%</span></td></tr><tr style="border-bottom:1px solid rgba(51,65,85,0.4);"><td><b>2월</b></td><td>16 (6/10)</td><td>50%</td><td><span style="color:#34d399;"><b>+4.8%</b></span></td><td><span style="color:#34d399;">+5.4%</span></td><td style="border-left:1px solid #334155;"><b>8월</b></td><td>2 (2/0)</td><td>50%</td><td><span style="color:#f87171;"><b>-0.1%</b></span></td><td><span style="color:#34d399;">+9.5%</span></td></tr><tr style="border-bottom:1px solid rgba(51,65,85,0.4);"><td><b>3월</b></td><td>0 (0/0)</td><td>-</td><td><span style="color:#34d399;"><b>+4.8%</b></span></td><td><span style="color:#34d399;">+10.4%</span></td><td style="border-left:1px solid #334155;"><b>9월</b></td><td>2 (0/2)</td><td>50%</td><td><span style="color:#34d399;"><b>+0.3%</b></span></td><td><span style="color:#34d399;">+9.8%</span></td></tr><tr style="border-bottom:1px solid rgba(51,65,85,0.4);"><td><b>4월</b></td><td>5 (3/2)</td><td>40%</td><td><span style="color:#34d399;"><b>+0.4%</b></span></td><td><span style="color:#34d399;">+10.8%</span></td><td style="border-left:1px solid #334155;"><b>10월</b></td><td>1 (1/0)</td><td>100%</td><td><span style="color:#34d399;"><b>+1.8%</b></span></td><td><span style="color:#34d399;">+11.8%</span></td></tr><tr style="border-bottom:1px solid rgba(51,65,85,0.4);"><td><b>5월</b></td><td>4 (1/3)</td><td>25%</td><td><span style="color:#f87171;"><b>-1.1%</b></span></td><td><span style="color:#34d399;">+9.6%</span></td><td style="border-left:1px solid #334155;"><b>11월</b></td><td>0 (0/0)</td><td>-</td><td><span style="color:#94a3b8;"><b>+0.0%</b></span></td><td><span style="color:#34d399;">+11.8%</span></td></tr><tr style="border-bottom:1px solid rgba(51,65,85,0.4);"><td><b>6월</b></td><td>0 (0/0)</td><td>-</td><td><span style="color:#94a3b8;"><b>+0.0%</b></span></td><td><span style="color:#34d399;">+9.6%</span></td><td style="border-left:1px solid #334155;"><b>12월</b></td><td>1 (1/0)</td><td>100%</td><td><span style="color:#34d399;"><b>+0.4%</b></span></td><td><span style="color:#34d399;">+12.2%</span></td></tr></tbody>
                    </table>
                </div>
                <div style="margin-top:6px; font-size:0.73rem; color:#94a3b8;">※ <b>v2026-12-17 변경 핵심</b>: NXT 출범 이후(2025-03-04~2026-12-10) 26,360개 조합 다차원 최적화 결과 반영. 하루 규칙 4종(리스크·일정·금요일·나스닥×0.5)·지수 조건·상승끼·바이오 제외 안전장치는 100% 유지하면서, 종가(거래대금 ≤2,000억·회전율 5%↑·5일선 이격 10%·등락 상한 15%·쌍끌이 우선)와 스윙(시총 1조↑·1년 고점 -15%·20일선 이격 8%·쌍끌이 우선)으로 개선해 PF 1.99 → 2.75, MDD 2.9% → 2.3%, 누적 +28.4% → +47.5%(투입률 60% 실전 복리 기준)를 기록했습니다. 3월 수익(+4.8%)은 2월 말 진입한 스윙 러너 포지션의 3월 청산 실현분입니다. 하락장(6·7·11월)에는 지수 조건에 의해 정상적으로 휴식합니다.</div>
            </div>
        </details>
    """

    def render_rec_card(pick, card_theme):
        name = pick.get('name', '종목')
        code = pick.get('code', '')
        market = pick.get('market', 'KRX')
        score = pick.get('score', 92)
        price = pick.get('price', pick.get('close_price', 0))
        change_val = pick.get('change_pct', 0)
        amount_eok = pick.get('amount_eok', 0)
        marcap_str = pick.get('marcap_str', '')
        marcap_val = pick.get('marcap', 0)
        turnover_pct = pick.get('turnover_pct')
        if not turnover_pct and amount_eok and marcap_val and marcap_val > 0:
            turnover_pct = round((float(amount_eok) / (float(marcap_val) / 1e8)) * 100, 2)
        turnover_str = f" · 회전율 {turnover_pct:.2f}%" if turnover_pct else ""
        atr14_pct = float(pick.get('atr14_pct') or 0.0)
        atr_str = f" · ATR {atr14_pct:.1f}%" if atr14_pct > 0 else ""
        marcap_badge = f'<span class="rec-marcap-badge">시총 {marcap_str}{turnover_str}{atr_str}</span>' if marcap_str else ''
        amount_str = f" (거래대금 {amount_eok:,}억{turnover_str})" if amount_eok else ""

        t1 = pick.get('target_1') or (int(round(price * 1.03)) if price else 0)
        t1_pct = pick.get('target_1_pct', '+3.0%')
        t2 = pick.get('target_2') or (int(round(price * 1.05)) if price else 0)
        t2_pct = pick.get('target_2_pct', '+5.0%')
        sl = pick.get('stop_loss') or (int(round(price * 0.98)) if price else 0)
        sl_pct = pick.get('stop_loss_pct', '-2.0%')
        t3 = pick.get('target_3')
        t3_pct = pick.get('target_3_pct', '+9.0%')
        t3_col = f'''
                <div class="target-col col-t3">
                    <div class="t-label">3차 목표가 ({t3_pct})</div>
                    <div class="t-val">{t3:,}원</div>
                </div>''' if t3 else ''
        target_box_cls = 'rec-target-box four-col' if t3 else 'rec-target-box'
        t1_label, t2_label, t2_val = f'1차 목표가 ({t1_pct})', f'2차 목표가 ({t2_pct})', f'{t2:,}원'
        if card_theme in ('theme-closing', 'theme-condition') and price:
            # 실전 봇 종가 청산 규칙과 같게 표시 (2026-12-11): NXT +3% 선익절 / 09:00:15 전량
            t1, t1_label = int(round(price * 1.03)), 'NXT 선익절 (+3%)'
            t2_label, t2_val = '미체결 시 전량', '09:00:15'  # 휴대폰 3칸에서 넘치지 않게 시각만 (시장가는 카드 아래 줄에 표기)
        rec_date_html = pick.get('rec_date_html', '')

        reason = pick.get('reason', '오후 15:10 메이저 수급 집중 및 익일 갭상승 확률 극대화 종목')
        holding_period = pick.get('holding_period', '당일 15:10~15:30 매수 → 익일 09:00~09:20 전량 분할 매도')

        def _tag_cls(t_str):
            ts = str(t_str or '')
            if '수급S+' in ts:
                return 'rec-tag rec-tag-splus'
            if '수급S ' in ts:
                return 'rec-tag rec-tag-s-organ' if '기관' in ts else 'rec-tag rec-tag-s-foreign'
            if '수급A' in ts:
                return 'rec-tag rec-tag-a'
            if '수급B' in ts:
                return 'rec-tag rec-tag-b'
            if '수급C' in ts:
                return 'rec-tag rec-tag-c'
            if '🚨' in ts:
                return 'rec-tag rec-tag-danger'
            if '⚠️' in ts:
                return 'rec-tag rec-tag-warn'
            return 'rec-tag'

        _primary_sup_tag = str(pick.get('supply_tag') or '')
        sup_grade_attr = f' data-supply-grade="{pick.get("supply_grade", "")}"' if (pick.get('supply_grade') and _primary_sup_tag) else ''
        tags_html = "".join([
            f'<span class="{_tag_cls(t)}"{sup_grade_attr if (_primary_sup_tag and str(t) == _primary_sup_tag) else ""}>{t}</span>'
            for t in pick.get('tags', ['종가베팅', '주도주'])
        ])
        change_class = 'up' if change_val > 0 else ('down' if change_val < 0 else '')
        sign = '+' if change_val > 0 else ''
        sec = pick.get('sector')
        sec_badge = f'<span class="rec-sector-badge">[{sec}]</span>' if (sec and sec != '미분류') else ''
        cat = pick.get('catalyst')
        cat_url = pick.get('catalyst_url', f"https://m.stock.naver.com/domestic/stock/{code}/news")
        cat_src = pick.get('catalyst_source', '')
        cat_body = pick.get('catalyst_body', '')
        cat_box = ''
        if cat:
            is_no_news = ('뉴스 없음' in str(cat_src)) or ('실시간 수급' in str(cat_src)) or ('뉴스·공시 없음' in str(cat))
            cat_btn_label = '네이버 뉴스 목록 ↗' if is_no_news else '기사 원문 확인 ↗'
            src_tag = f'<span class="cat-source">{cat_src}</span>' if cat_src else ''
            body_html = f'<div class="cat-body-snippet">{cat_body}</div>' if cat_body else ''
            cat_box = f'''
            <div class="rec-cat-card">
                <div class="cat-card-header">
                    <div class="cat-badge-group">
                        <span class="cat-label">📰 핵심재료</span>
                        {src_tag}
                    </div>
                    <a href="{cat_url}" target="_blank" rel="noopener noreferrer" class="cat-link-btn">
                        {cat_btn_label}
                    </a>
                </div>
                <div class="cat-headline">
                    <a href="{cat_url}" target="_blank" rel="noopener noreferrer">
                        {cat}
                    </a>
                </div>
                {body_html}
            </div>
            '''
        chart_url = pick.get('chart_url', f"https://m.stock.naver.com/domestic/stock/{code}/total")

        sr_status = pick.get('sr_status')
        support_p = pick.get('support_price', sl)
        next_res = pick.get('next_resistance', f"{t1:,}원 (+3% 목표)")
        sr_box = ''
        if sr_status:
            sr_box = f"""
            <div class="rec-sr-box">
                <div class="sr-status-line">📊 <b>차트 분석</b>: <span class="sr-badge">{sr_status}</span></div>
                <div class="sr-price-line">
                    <span class="sr-pill pill-green">🛡️ 1차 지지선: <b>{support_p:,}원</b></span>
                    <span class="sr-pill pill-gold">🚀 상단 저항선: <b>{next_res}</b></span>
                </div>
            </div>
            """

        # [아이디어 1, 2, 3, 6, 9] RVOL · 회전율 · VWAP · NXT 시세 · 켈리 시드 연동 주문량 박스
        rvol_val = pick.get('rvol')
        turn_val = pick.get('turnover_pct')
        vwap_diff = pick.get('vwap_diff_pct')
        peak_t = pick.get('peak_time')
        nxt_info = pick.get('nxt_info')

        micro_pills = []
        if rvol_val:
            micro_pills.append(f'<span class="sr-pill pill-gold">🔥 상대거래량 RVOL <b>{rvol_val:.1f}배</b></span>')
        if turn_val:
            if turn_val > 60.0:
                micro_pills.append(f'<span class="sr-pill pill-red">⚠️ 시총회전율 <b>{turn_val:.1f}% (초과열)</b></span>')
            elif turn_val > 45.0:
                micro_pills.append(f'<span class="sr-pill pill-gold">⚡ 시총회전율 <b>{turn_val:.1f}% (과열주의)</b></span>')
            else:
                micro_pills.append(f'<span class="sr-pill pill-green">💫 시총회전율 <b>{turn_val:.1f}%</b></span>')
        if vwap_diff is not None:
            pk_str = f" · 고점 {peak_t}" if peak_t else ""
            micro_pills.append(f'<span class="sr-pill pill-green">📈 VWAP <b>{vwap_diff:+.1f}%</b>{pk_str}</span>')
        if nxt_info and nxt_info.get('price'):
            n_r = nxt_info.get('ratio', 0.0)
            micro_pills.append(f'<span class="sr-pill pill-gold">🌙 {nxt_info["session"]} <b>{nxt_info["price"]:,}원</b> ({n_r:+.2f}%)</span>')

        micro_pills_html = f'<div class="sr-price-line" style="margin-top:6px;">{"".join(micro_pills)}</div>' if micro_pills else ''
        kelly_order_box = f'<div class="rec-kelly-order-box" data-price="{price}" style="margin-top:8px; padding:7px 10px; background:rgba(59,130,246,0.1); border:1px solid rgba(59,130,246,0.3); border-radius:7px; font-size:0.77rem; color:#93c5fd;">💰 <b>내 시드 맞춤 권장 매수량</b>: 계산 중...</div>' if price else ''
        micro_box = micro_pills_html + kelly_order_box

        eval_box = ""
        open_p = pick.get('open_price')
        gap_p = pick.get('gap_pct')
        if open_p is not None and gap_p is not None:
            gap_sign = '+' if gap_p > 0 else ''
            badge_text = '🎯 익절 성공' if pick.get('is_success') else ('✨ 보합' if gap_p >= 0 else '🔻 손절/이탈')
            badge_color = '#ef4444' if gap_p > 0 else '#3b82f6'
            eval_box = f"""
            <div style="margin: 8px 0; padding: 6px 10px; background: rgba(255,255,255,0.06); border-radius: 6px; font-size: 0.85rem; border-left: 3px solid {badge_color}; display: flex; justify-content: space-between; align-items: center;">
                <span>📊 <b>시초가 성과</b>: 종가 {price:,}원 → 시초가 <b>{open_p:,}원</b></span>
                <span style="font-weight: bold; color: {badge_color};">{gap_sign}{gap_p:.2f}% {badge_text}</span>
            </div>
            """

        _fb_attr = str(pick.get('gap_d5_block', '') or '').replace('&', '&amp;').replace('"', '&quot;').replace('<', '&lt;').replace('>', '&gt;')
        _ov_attr = '1' if any('고점수급주의' in str(t) for t in (pick.get('tags') or [])) else '0'
        return f"""
        <div class="rec-card {card_theme}" data-marcap="{int(pick.get('marcap', 0))}" data-code="{code}" data-score="{score}" data-atr="{atr14_pct:.2f}" data-sector="{str(sec or '').replace('"', '&quot;')}" data-turnover="{float(turnover_pct or 0.0):.2f}" data-amount="{int(amount_eok or 0)}" data-filter-block="{_fb_attr}" data-overheat-supply="{_ov_attr}">
            <div class="rec-card-top">
                <div class="rec-stock-title">
                    <a href="{chart_url}" target="_blank" rel="noopener noreferrer">
                        {name} <span class="rec-code">{code}</span>
                    </a>
                    {sec_badge}
                    <span class="rec-market-badge">{market}</span>
                    {marcap_badge}
                </div>
                <div class="rec-score-badge">⭐ AI 적중도 {score}점</div>
            </div>
            {_bot_gate_badge(score, card_theme, ai_risk_score, pick.get('gap_d5_block', ''))}
            {rec_date_html}
            {eval_box}

            <div class="rec-price-row">
                <div>
                    <span class="rec-label">추천 매수가</span>
                    <span class="rec-price">{price:,}원</span>
                </div>
                <div class="rec-change-box {change_class}">
                    {sign}{change_val:.2f}%{amount_str}
                </div>
            </div>

            <div class="{target_box_cls}">
                <div class="target-col col-t1">
                    <div class="t-label">{t1_label}</div>
                    <div class="t-val">{t1:,}원</div>
                </div>
                <div class="target-col col-t2">
                    <div class="t-label">{t2_label}</div>
                    <div class="t-val">{t2_val}</div>
                </div>{t3_col}
                <div class="target-col col-sl">
                    <div class="t-label">손절 기준 ({sl_pct})</div>
                    <div class="t-val">{sl:,}원</div>
                </div>
            </div>
            {'<div class="rec-exit-rule" style="margin:4px 0 6px 0;font-size:0.74rem;color:#93c5fd;">🤖 실전 봇 청산: 익일 08:00~08:49 NXT +3% 지정가 선익절 · 미체결 시 수익 09:00:15 / 손실 09:10 유예(-6% 비상)</div>' if card_theme in ('theme-closing', 'theme-condition') else ''}

            <div class="rec-tags-row">
                {tags_html}
            </div>

            {cat_box}

            <details class="rec-details-toggle">
                <summary class="rec-details-summary">
                    <span>📊 상세 분석 펼치기 (AI 근거 · 지지/저항 · 수급/VWAP · 내 시드 주문량)</span>
                    <span class="rec-details-chevron">▾</span>
                </summary>
                <div class="rec-desc-box">
                    <div class="rec-desc-title">💡 AI 포착 근거:</div>
                    <div class="rec-desc-text">{reason}</div>
                    {sr_box}
                    {micro_box}
                    <div class="rec-period-tag">⏱️ 매매 타이밍: {holding_period}</div>
                </div>
                <div class="rec-bottom-action">
                    <a href="{chart_url}" target="_blank" rel="noopener noreferrer" class="rec-chart-link">
                        📱 실시간 호가 및 일봉 차트 확인 ↗
                    </a>
                </div>
            </details>
        </div>
        """

    if closing_picks:
        closing_cards_html = "".join([render_rec_card(p, "theme-closing") for p in closing_picks])
    elif not is_closing_window and closing_ref_date < today_str_kst:
        closing_cards_html = (
            "<div class='empty-card'>"
            f"⏳ 직전(<b>{closing_ref_date}</b>) 종가베팅 시초가 대응·검증이 완료되어 추천 카드를 초기화했습니다.<br>"
            "직전 매매 내역은 상단 <b>[📊 1개월 종가베팅 성과]</b> 탭에서 확인할 수 있으며, 오늘 <b>15:10</b> 정규장 마감 시 새 종목으로 자동 갱신됩니다."
            "</div>"
        )
    else:
        closing_cards_html = (
            "<div class='empty-card'>"
            f"🛡️ 오늘(<b>{closing_ref_date}</b>) 엄격한 S급 기준(시총·거래대금·회전율·상단매물·AI {CLOSING_MIN_SCORE}점 이상)을 모두 통과한 종가베팅 종목이 없어 무포지션 현금 보존을 권장합니다."
            "</div>"
        )
    # 시장 환경 연동 스윙 레짐 요약
    active_swing_stg = rec_data.get('swing_regime') or (swing_picks[0] if swing_picks else {})
    swing_regime_label = active_swing_stg.get('mode_label', '🛡️ 방어형 3분할 (하락/혼조장)')
    swing_regime_summary = active_swing_stg.get('mode_desc', '1차 +3%에서 1/3 조기 익절 후 손절선을 본절로 상향')

    # 스윙 추천일 배지: 스캔 시각 + (이전에도 추천된 종목이면) 최초 추천일 D+n
    ko_wd_list = ['월', '화', '수', '목', '금', '토', '일']
    hm_now = now_kst.hour * 100 + now_kst.minute
    if now_kst.weekday() >= 5 or hm_now < 900:
        swing_basis = '직전 거래일 종가 기준'
    elif hm_now <= 1530:
        swing_basis = '장중 실시간 현재가 기준'
    else:
        swing_basis = '당일 종가 기준'
    swing_scan_label = f"{now_kst.strftime('%Y-%m-%d')}({ko_wd_list[now_kst.weekday()]}) {now_kst.strftime('%H:%M')}"
    first_rec_map = {}
    try:
        from src.swing_track_record import load_swing_history
        for h in load_swing_history().get('history', []):
            for hp in h.get('picks', []):
                c = hp.get('code')
                if c and (c not in first_rec_map or h['date'] < first_rec_map[c]['date']) and not hp.get('completed'):
                    first_rec_map[c] = {'date': h['date'], 'entry': hp.get('entry_price', 0), 'status': hp.get('status', '')}
    except Exception as e:
        print(f"스윙 최초 추천일 조회 실패: {e}")
    for sp in swing_picks:
        fr = first_rec_map.get(sp.get('code'))
        prev_html = ''
        if fr and fr['date'] < now_kst.strftime('%Y-%m-%d'):
            prev_html = f" · 🔁 <b>최초 추천 {fr['date']}</b> (진입가 {fr['entry']:,}원 · {fr['status']})"
        m_lbl = sp.get('swing_mode_label', '🛡️ 시장환경 연동')
        sp['rec_date_html'] = (
            f'<div class="rec-date-badge">📅 추천일 <b>{swing_scan_label}</b> 스캔 · {swing_basis} <span style="margin-left:6px; background:rgba(255,255,255,0.12); padding:1px 6px; border-radius:4px; font-weight:700;">{m_lbl}</span>{prev_html}</div>'
        )
    swing_cards_html = "".join([render_rec_card(p, "theme-swing") for p in swing_picks]) if swing_picks else (
        "<div class='empty-card'>"
        "🛡️ 오늘 엄격한 S급 기준(20일선 우상향 눌림목·수급·AI 85점 이상)을 모두 통과한 스윙 종목이 없어 무포지션 현금 보존을 권장합니다."
        "</div>"
    )
    breakout_cards_html = "".join([render_rec_card(p, "theme-breakout") for p in breakout_picks])
    # Track 4 눌림목 카드는 theme-pullback으로 분리해 DashboardClient의 theme-swing 파싱 오염 방지
    pullback_cards_html = "".join([render_rec_card(p, "theme-pullback") for p in pullback_picks]) if pullback_picks else "<div class='empty-card'>현재 과거 기준봉의 5일선·중심선 눌림목 구간에 진입한 종목이 없습니다.</div>"
    cond_cnt = len(condition_picks)
    cond_is_hts = bool(condition_meta.get('is_live_hts'))
    cond_src_badge = "🟢 키움 HTS 실시간 연동" if cond_is_hts else "🔵 클라우드 자체 조건 스캔"
    cond_updated_at = condition_meta.get('updated_at') or now_str
    cond_tab_pill = f"{cond_cnt}종목 포착 · AI 채점" if cond_cnt > 0 else "포착 대기"
    for cp in condition_picks:
        cp['rec_date_html'] = f'<div class="rec-date-badge">🎯 조건식 <b>{condition_meta.get("cond_name", "60일이상추가 1000억")}</b> ({cond_src_badge}) · <b>{cond_updated_at}</b> 기준</div>'
    condition_cards_html = "".join([render_rec_card(p, "theme-condition") for p in condition_picks]) if condition_picks else "<div class='empty-card'>현재 조건검색식('60일이상추가 1000억')에 포착된 종목이 없습니다.</div>"
    # 첫 화면 '🏆 오늘의 매수 후보' (봇 _assemble_trading_plan 과 같은 순서, 화면 전용) (2026-12-11)
    try:
        from src.today_picks import build_today_plan, render_today_box_html, index_reasons
        _tp_kq20, _tp_sw_why = index_reasons(_fetch_index_states())
        _tp_today = closing_ref_date == today_str_kst
        _tp_ready = bool(closing_picks) or (is_closing_window and hm_kst >= 1510)
        _tp_plan = build_today_plan(
            closing_picks, condition_picks if _tp_today else [], swing_picks, ai_risk_score,
            kosdaq_below20=_tp_kq20, swing_index_why=_tp_sw_why,
            event=(event_intel or {}).get('overnight_risk', {}), weekday=now_kst.weekday(), closing_ready=_tp_ready,
        )
        _tp_label = f"{closing_ref_date[5:]} 15:10 확정" if (_tp_ready and closing_picks and (not _tp_today or hm_kst >= 1510)) else f"{now_kst.strftime('%m-%d %H:%M')} 갱신"
        today_box_html = render_today_box_html(_tp_plan, _tp_label, today=closing_ref_date or today_str_kst)  # 🔒 실제 체결 대조 날짜
    except Exception as _tp_err:
        print(f"오늘의 매수 후보 상자 생성 실패: {_tp_err}")
        today_box_html = ""

    hot_sectors_items = []
    for idx_s, hs in enumerate(hot_sectors[:3], 1):
        rank_medal = "🥇 1위" if idx_s == 1 else ("🥈 2위" if idx_s == 2 else "🥉 3위")
        hot_sectors_items.append(f"""
        <div style="flex:1; min-width:220px; background:rgba(255,255,255,0.03); border:1px solid rgba(245,158,11,0.3); border-radius:10px; padding:10px 14px; display:flex; flex-direction:column; gap:4px;">
            <div style="display:flex; justify-content:space-between; align-items:center;">
                <span style="font-weight:800; color:#fbbf24; font-size:0.9rem;">{rank_medal} [{hs.get('sector', '주도주')}]</span>
                <span style="font-size:0.75rem; background:rgba(239,68,68,0.18); color:#f87171; padding:2px 7px; border-radius:999px; font-weight:700;">평균 +{hs.get('avg_chg', 0):.1f}% ({hs.get('count', 1)}종목 폭발)</span>
            </div>
            <div style="font-size:0.78rem; color:#d1d5db;">
                💰 섹터 거래대금 <b>{hs.get('total_amount_eok', 0):,}억</b> | 👑 대장주: <b>{hs.get('leader_name', '-')}</b> (+{hs.get('leader_chg', 0):.1f}%)
            </div>
        </div>
        """)
    hot_sectors_html = "".join(hot_sectors_items)

    # 3. 최근 공시 수집 및 카테고리별 분리 (캐싱 적용으로 빌드 속도 10배 가속)
    disc_cache_file = Path(__file__).parent / "data" / "web_disclosure_cache.json"
    disc_cache = {}
    if disc_cache_file.exists():
        try:
            with open(disc_cache_file, 'r', encoding='utf-8') as f:
                disc_cache = json.load(f)
        except Exception:
            disc_cache = {}

    cached_seen = disc_cache.get('seen', [])
    earnings_cards = [
        c.replace("| YoY ", "| 전년동기대비(YoY) ")
         .replace("| QoQ ", "| 직전분기대비(QoQ) ")
         .replace("(컨센 ", "(증권가예상치 ")
         .replace("(시장예상치 ", "(증권가예상치 ")
         .replace("컨센 부합", "증권가 예상치 부합")
         .replace("(컨센서스 없음)", "(증권가 예상치 없음)")
         .replace("[YoY ", "[전년동기대비 ")
        for c in disc_cache.get('earnings_cards', [])
    ]
    buyback_cards = disc_cache.get('buyback_cards', [])
    ir_cards = disc_cache.get('ir_cards', [])

    def render_disc_card(block, badge_class, badge_label, card_type):
        b = block.replace('<a href=', '<a target="_blank" rel="noopener noreferrer" href=')
        is_burn = '소각' in b
        is_watch = '⭐' in b or is_burn
        b_clean = b.replace('⭐', '').strip()
        lines = [l.strip() for l in b_clean.split('\n') if l.strip()]
        if not lines:
            return ""
        header_text = lines[0]
        details_html = ""
        if len(lines) > 1:
            details_joined = "<br>".join(lines[1:])
            details_html = f"<div class='card-details'>{details_joined}</div>"
        watch_tag = ""
        if is_burn:
            watch_tag = '<span class="watch-tag tag-burn">🔥 초특급 소각</span>'
        elif is_watch:
            if "어닝서프라이즈" in b:
                watch_tag = '<span class="watch-tag tag-surprise">⭐ 어닝 서프라이즈</span>'
            elif "흑자전환" in b:
                watch_tag = '<span class="watch-tag tag-turnaround">⭐ 흑자전환</span>'
            elif "YoY +" in b:
                watch_tag = '<span class="watch-tag tag-growth">⭐ 실적 급증</span>'
            elif "자사주" in b:
                watch_tag = '<span class="watch-tag tag-buyback">⭐ 대규모 자사주(100억+)</span>'
            else:
                watch_tag = '<span class="watch-tag">⭐ 핵심 포착</span>'
        watch_card_class = " is-burn" if is_burn else (" is-watchlist" if is_watch else "")
        return f"""
        <div class="disclosure-card {card_type}{watch_card_class}">
            <div class="card-top-row">
                <span class="badge {badge_class}">{badge_label}</span>
                {watch_tag}
            </div>
            <div class="card-main-title">{header_text}</div>
            {details_html}
        </div>
        """

    try:
        from dotenv import load_dotenv
        load_dotenv()
        api_key = os.getenv('DART_API_KEY')
        if api_key:
            from src import disclosure as d
            dart = d.Dart(api_key)
            temp_state = {'seen': list(cached_seen), 'ir_dates': {}}
            watch = d.load_watchlist()
            sections = d.collect_new_disclosures(dart, temp_state, watch, max_items=20)
            if sections:
                new_burn, new_earn, new_buy, new_ir = [], [], [], []
                for title, blocks in sections:
                    if "소각" in title:
                        for block in blocks:
                            card = render_disc_card(block, "badge-fire", "🔥 주식소각", "type-burn")
                            if card:
                                new_burn.append(card)
                    elif "실적" in title:
                        for block in blocks:
                            card = render_disc_card(block, "badge-green", "📈 실적공시", "type-earnings")
                            if card:
                                new_earn.append(card)
                    elif "자사주" in title:
                        for block in blocks:
                            card = render_disc_card(block, "badge-gold", "💰 자사주(100억+)", "type-buyback")
                            if card:
                                new_buy.append(card)
                    elif "IR" in title:
                        for block in blocks:
                            card = render_disc_card(block, "badge-purple", "🎤 IR일정", "type-ir")
                            if card:
                                new_ir.append(card)

                buyback_cards = new_burn + new_buy + buyback_cards
                earnings_cards = new_earn + earnings_cards
                ir_cards = new_ir + ir_cards

            # 캐시 업데이트 (최대 30개 유지)
            disc_cache['seen'] = list(set(temp_state['seen']))[-300:]
            disc_cache['buyback_cards'] = buyback_cards[:30]
            disc_cache['earnings_cards'] = earnings_cards[:30]
            disc_cache['ir_cards'] = ir_cards[:30]
            try:
                disc_cache_file.parent.mkdir(exist_ok=True)
                _tmp_disc = disc_cache_file.with_suffix('.json.tmp')
                with open(_tmp_disc, 'w', encoding='utf-8') as f:
                    json.dump(disc_cache, f, ensure_ascii=False, indent=2)
                os.replace(_tmp_disc, disc_cache_file)
            except Exception as e:
                print(f"공시 캐시 저장 실패: {e}")
    except Exception as e:
        print(f"공시 수집 중 오류: {e}")

    earnings_count = len(earnings_cards)
    buyback_count = len(buyback_cards)
    ir_count = len(ir_cards)
    total_disc_count = earnings_count + buyback_count + ir_count

    earnings_html = "".join(earnings_cards)
    buyback_html = "".join(buyback_cards)
    ir_html = "".join(ir_cards)

    # 지표 카드 도우미
    def format_ratio(val):
        if val > 0:
            return f"<span class='up'>+{val:.2f}% 🔺</span>"
        elif val < 0:
            return f"<span class='down'>{val:.2f}% 🔻</span>"
        return f"<span>{val:.2f}% ➖</span>"

    fut_display = f"{fut_price:,.1f}" if fut_price else "-"
    fut_badge = format_ratio(fut_ratio)

    sox_display = sox_close or "-"
    sox_badge = format_ratio(sox_ratio)

    fx_display = f"{fx_close}원" if fx_close else "-"
    fx_badge = format_ratio(fx_ratio)

    kp_display = kp_close or "-"
    kp_badge = format_ratio(kp_ratio)

    kd_display = kd_close or "-"
    kd_badge = format_ratio(kd_ratio)

    vix_display = vix_close or "-"
    vix_badge = format_ratio(vix_ratio) if vix_close else "<span>-</span>"

    us10y_display = f"{us10y_price:.2f}%" if us10y_price else "-"
    if us10y_diff and us10y_diff > 0:
        us10y_badge = f"<span class='up'>+{us10y_diff:.2f}%p 🔺</span>"
    elif us10y_diff and us10y_diff < 0:
        us10y_badge = f"<span class='down'>{us10y_diff:.2f}%p 🔻</span>"
    else:
        us10y_badge = "<span>0.00%p ➖</span>"

    # 8대 시장 지표별 호재/악재 판정 배지 및 실전 영향 설명문 산출
    # 1) E-mini 나스닥100 선물
    if fut_ratio >= 0.5:
        fut_impact_badge = '<span class="impact-badge impact-good">🟢 강력 호재</span>'
        fut_impact_desc = "야간 미 증시 랠리 지속. 내일 아침 국내 증시 시초가 갭상승 출발 기대"
    elif fut_ratio >= 0.0:
        fut_impact_badge = '<span class="impact-badge impact-good">🟢 호재 (상승)</span>'
        fut_impact_desc = "미 선물 완만한 상승. 내일 국내 시초가 안정적 방어 및 강보합 출발 우호적"
    elif fut_ratio >= -0.5:
        fut_impact_badge = '<span class="impact-badge impact-neutral">⚪ 중립 (약보합)</span>'
        fut_impact_desc = "미 선물 소폭 하락. 시초가 보합권 출발 예상, 장초반 외인 매매 확인 필요"
    else:
        fut_impact_badge = '<span class="impact-badge impact-bad">🔴 악재 (하락주의)</span>'
        fut_impact_desc = "야간 미 선물 급락. 내일 아침 시초가 갭하락 및 하방 매물 출회 주의"

    # 2) 필라델피아 반도체 지수
    if sox_ratio >= 1.0:
        sox_impact_badge = '<span class="impact-badge impact-good">🟢 강력 호재</span>'
        sox_impact_desc = "미 반도체 급등. 삼성전자, SK하이닉스 및 국내 소부장 테마 강한 상승 견인"
    elif sox_ratio > 0.0:
        sox_impact_badge = '<span class="impact-badge impact-good">🟢 호재 (상승)</span>'
        sox_impact_desc = "글로벌 IT 섹터 호조. 국내 반도체 대형주 중심 지수 상승 분위기 조성"
    elif sox_ratio >= -1.0:
        sox_impact_badge = '<span class="impact-badge impact-neutral">⚪ 중립 (보합)</span>'
        sox_impact_desc = "반도체 지수 소폭 조정. 섹터 전체보다 실적 우량 개별 소부장주 차별화"
    else:
        sox_impact_badge = '<span class="impact-badge impact-bad">🔴 악재 (하락압력)</span>'
        sox_impact_desc = "미 반도체 급락. 국내 반도체 대형주 하방 압력으로 지수 전반 위축 가능성"

    # 3) 코스피 & 수급
    kp_num = kp_for_num if kp_for_num is not None else 0
    if kp_num >= 1000:
        kp_impact_badge = '<span class="impact-badge impact-good">🟢 순매수 (호재)</span>'
        kp_impact_desc = "외국인이 지수를 견인 중. 코스피 대형주 및 지수 전반의 상승 탄력 강화"
    elif kp_num >= 0:
        kp_impact_badge = '<span class="impact-badge impact-neutral">⚪ 매수 우위</span>'
        kp_impact_desc = "외국인 소폭 순매수. 하방 경직성을 확보하며 안정적인 지수 흐름 뒷받침"
    elif kp_num >= -1000:
        kp_impact_badge = '<span class="impact-badge impact-caution">🟡 주의 (매도)</span>'
        kp_impact_desc = "외국인 단기 차익 실현. 지수 상단 제한, 순환매 및 방어적 대응 유리"
    else:
        kp_impact_badge = '<span class="impact-badge impact-bad">🔴 악재 (외인 이탈)</span>'
        kp_impact_desc = "외국인 대규모 매도세. 대형주 중심 지수 하방 압력 지속, 무리한 추격매수 자제"

    # 4) 코스닥 & 수급
    kd_num = kd_for_num if kd_for_num is not None else 0
    if kd_num >= 500:
        kd_impact_badge = '<span class="impact-badge impact-good">🟢 순매수 (호재)</span>'
        kd_impact_desc = "외인 매수세 유입. 바이오, 2차전지, AI 등 성장 테마주의 탄력적인 슈팅 기대"
    elif kd_num >= 0:
        kd_impact_badge = '<span class="impact-badge impact-neutral">⚪ 수급 안정</span>'
        kd_impact_desc = "외인 수급 균형. 테마주 종가베팅 시 비교적 양호한 성공 확률 기대"
    elif kd_num >= -500:
        kd_impact_badge = '<span class="impact-badge impact-caution">🟡 주의 (차익실현)</span>'
        kd_impact_desc = "외인 차익 실현 중. 개별 호재 및 실적 모멘텀이 확실한 주도주로 압축 대응"
    else:
        kd_impact_badge = '<span class="impact-badge impact-bad">🔴 악재 (매도압력)</span>'
        kd_impact_desc = "외인 강한 매도세. 코스닥 중소형주 변동성 확대, 종가베팅 비중 축소 권장"

    # 5) 원/달러 환율 (환율 하락 = 원화 강세 = 호재)
    if fx_ratio <= -0.3:
        fx_impact_badge = '<span class="impact-badge impact-good">🟢 원화강세 (호재)</span>'
        fx_impact_desc = "환율 하락으로 외인 환차익 매력 증가. 국내 증시 외국인 자금 유입 촉진"
    elif fx_ratio <= 0.2:
        fx_impact_badge = '<span class="impact-badge impact-neutral">⚪ 환율 안정</span>'
        fx_impact_desc = "환율 등락폭 제한적. 외국인 수급에 특별한 이탈 압력 없이 중립적 작용"
    elif fx_ratio <= 0.7:
        fx_impact_badge = '<span class="impact-badge impact-caution">🟡 주의 (환율상승)</span>'
        fx_impact_desc = "원화 약세 진행 중. 외국인 매수세 유입이 제한되고 관망세가 짙어질 수 있음"
    else:
        fx_impact_badge = '<span class="impact-badge impact-bad">🔴 악재 (환율급등)</span>'
        fx_impact_desc = "환율 급등으로 외인 환차손 회피 투매 위험. 외국인 자금 이탈 경계 필요"

    # 6) CNN 공포 & 탐욕 지수
    if cnn_score <= 25:
        cnn_impact_badge = '<span class="impact-badge impact-caution">🟡 극단적 공포 (반등기회)</span>'
        cnn_impact_desc = "시장 공포 극대화 구간. 단기 투매 위험 있으나 역발상 저가 매수세/기술적 반등 임박"
    elif cnn_score <= 45:
        cnn_impact_badge = '<span class="impact-badge impact-caution">🟡 공포 (조정구간)</span>'
        cnn_impact_desc = "투자 심리 위축. 시장에 불안감이 팽배한 상태로 우량주 분할 매수 고려 영역"
    elif cnn_score <= 55:
        cnn_impact_badge = '<span class="impact-badge impact-neutral">⚪ 중립 (균형상태)</span>'
        cnn_impact_desc = "공포와 탐욕 균형. 매크로 충격보다 개별 종목 재료와 실적에 정직하게 반응"
    elif cnn_score <= 75:
        cnn_impact_badge = '<span class="impact-badge impact-good">🟢 호재 (낙관적 탐욕)</span>'
        cnn_impact_desc = "투자 심리 강세. 지수 상승 탄력이 좋고 종가베팅 성공 확률이 높은 우호적 환경"
    else:
        cnn_impact_badge = '<span class="impact-badge impact-bad">🔴 주의 (극단적 탐욕/과열)</span>'
        cnn_impact_desc = "시장 과열 극치. 누구나 수익 중인 위험 구간, 차익 매물 출회 및 고점 상투 경계"

    # 7) VIX 변동성 지수
    vix_val = None
    if vix_close:
        try:
            vix_val = float(str(vix_close).replace(',', ''))
        except Exception:
            vix_val = None

    if vix_val is not None:
        if vix_val < 18:
            vix_impact_badge = '<span class="impact-badge impact-good">🟢 안정 (호재)</span>'
            vix_impact_desc = "월가 공포가 매우 낮고 안정적. 급락 위험이 적어 종가베팅 및 오버나잇 유리"
        elif vix_val < 23:
            vix_impact_badge = '<span class="impact-badge impact-neutral">⚪ 보통 (정상범위)</span>'
            vix_impact_desc = "통상적인 변동성 수준. 시스템 리스크 없이 테마주와 지수가 정상적으로 전개"
        elif vix_val < 30:
            vix_impact_badge = '<span class="impact-badge impact-caution">🟡 경계 (변동성확대)</span>'
            vix_impact_desc = "월가 불안감 급증. 지수 등락폭이 커지고 장중 변동성이 심하므로 목표수익 짧게 대응"
        else:
            vix_impact_badge = '<span class="impact-badge impact-bad">🔴 악재 (패닉셀위험)</span>'
            vix_impact_desc = "시장 패닉 상태(30 이상). 지수 급락 및 투매 발생 위험 높아 현금 비중 확대 필수"
    else:
        vix_impact_badge = '<span class="impact-badge impact-neutral">⚪ 데이터 대기</span>'
        vix_impact_desc = "월가 공포지수 수집 대기 중"

    # 8) 미국 10년물 국채금리
    if us10y_diff is not None and us10y_diff <= -0.03:
        us10y_impact_badge = '<span class="impact-badge impact-good">🟢 호재 (금리하락)</span>'
        us10y_impact_desc = "글로벌 긴축 완화 신호. 기술주, 2차전지, 바이오 등 성장주 밸류에이션 부담 완화"
    elif us10y_diff is not None and abs(us10y_diff) < 0.03:
        us10y_impact_badge = '<span class="impact-badge impact-neutral">⚪ 보합 (금리안정)</span>'
        us10y_impact_desc = "채권 금리 안정세. 주식 시장 밸류에이션에 미치는 영향이 중립적"
    elif us10y_diff is not None and us10y_diff > 0.03:
        us10y_impact_badge = '<span class="impact-badge impact-bad">🔴 악재 (금리급등)</span>'
        us10y_impact_desc = "고금리 긴축 우려 재부각. 유동성 축소로 성장주 및 기술주에 주가 하방 압력"
    else:
        us10y_impact_badge = '<span class="impact-badge impact-neutral">⚪ 보합</span>'
        us10y_impact_desc = "글로벌 벤치마크 금리가 기준선 부근에서 안정적인 흐름 유지"

    # 현재 시간대별 기본 활성 가이드 탭 자동 매칭 (아침/정규장/마감/야간)
    if 700 <= hm_kst < 815:
        def_guide_key, def_guide_idx = 'g0740', 0
    elif 815 <= hm_kst < 1300:
        def_guide_key, def_guide_idx = 'g0840', 1
    elif 1300 <= hm_kst < 1700:
        def_guide_key, def_guide_idx = 'g1510', 2
    else:
        def_guide_key, def_guide_idx = 'g1940', 3

    t0_act = ' active' if def_guide_idx == 0 else ''
    t1_act = ' active' if def_guide_idx == 1 else ''
    t2_act = ' active' if def_guide_idx == 2 else ''
    t3_act = ' active' if def_guide_idx == 3 else ''

    # 월간 일별 손익 캘린더 (Daily P&L Calendar Heatmap - 실전 계좌 텔레메트리 + 당일 AI 리스크/종목 점수)
    def _build_daily_pnl_calendar_html():
        import calendar as _cal
        from collections import defaultdict as _dd
        data_dir = Path(__file__).resolve().parent / 'data'
        tel_path = data_dir / 'live_trade_telemetry.json'
        trades = []
        updated_at = ''
        if tel_path.exists():
            try:
                _tj = json.loads(tel_path.read_text(encoding='utf-8'))
                if isinstance(_tj, dict) and _tj.get('encrypted') and _tj.get('payload'):
                    _pw = os.getenv('PNL_CAL_PASSWORD', '').strip()
                    if _pw:
                        import base64 as _b64
                        import hashlib as _hl
                        import hmac as _hm
                        _raw = _b64.b64decode(_tj['payload'])
                        _s, _n, _t, _c = _raw[:16], _raw[16:32], _raw[32:64], _raw[64:]
                        _dk = _hl.pbkdf2_hmac('sha256', _pw.encode('utf-8'), _s, 100000, dklen=64)
                        _ek, _mk = _dk[:32], _dk[32:]
                        if _hm.compare_digest(_hm.new(_mk, _s + _n + _c, _hl.sha256).digest(), _t):
                            _ks = bytearray()
                            _ctr = 0
                            while len(_ks) < len(_c):
                                _ks.extend(_hl.sha256(_ek + _n + _ctr.to_bytes(4, 'big')).digest())
                                _ctr += 1
                            _dec = json.loads(bytes(a ^ b for a, b in zip(_c, _ks)).decode('utf-8'))
                            trades = _dec.get('trades') or []
                            updated_at = str(_dec.get('updated_at') or _tj.get('updated_at') or '')
                else:
                    trades = _tj.get('trades') or []
                    updated_at = str(_tj.get('updated_at') or '')
            except Exception:
                trades = []

        # 당일 시장 AI 리스크 점수 누적 저장/로드 (data/daily_market_meta.json)
        meta_path = data_dir / 'daily_market_meta.json'
        market_meta = {}
        if meta_path.exists():
            try:
                market_meta = json.loads(meta_path.read_text(encoding='utf-8')) or {}
            except Exception:
                market_meta = {}
        today_ymd = now_kst.strftime('%Y-%m-%d')
        if now_kst.weekday() < 5:
            try:
                market_meta[today_ymd] = {'ai_risk_score': int(round(float(ai_risk_score)))}
                tmp_meta = data_dir / 'daily_market_meta.json.tmp'
                tmp_meta.write_text(json.dumps(market_meta, ensure_ascii=False, indent=2), encoding='utf-8')
                os.replace(tmp_meta, meta_path)
            except Exception:
                pass

        # 봇·대시보드를 고친 날 기록 (data/update_log.json: {"YYYY-MM-DD": ["설명", ...]})
        update_log = {}
        try:
            _ul = json.loads((data_dir / 'update_log.json').read_text(encoding='utf-8'))
            for _d, _items in _ul.items():
                update_log[_d] = [str(x).replace("'", "").replace('"', '') for x in _items]
        except Exception:
            update_log = {}

        # 종가/스윙/조건식 트랙레코드에서 종목별 진입 AI 점수 매핑 구축
        pick_score_index = _dd(list)  # name -> [(date_str, track_tag, score)]
        for fn, trk_tag in (
            ('betting_track_record.json', 'CLOSING'),
            ('swing_track_record.json', 'SWING'),
            ('condition_track_record.json', 'CLOSING'),
        ):
            fp = data_dir / fn
            if not fp.exists():
                continue
            try:
                h_list = (json.loads(fp.read_text(encoding='utf-8')) or {}).get('history') or []
                for h in h_list:
                    hd = str(h.get('date') or '')[:10]
                    for pk in h.get('picks') or []:
                        nm = str(pk.get('name') or '').strip()
                        sc = pk.get('score', pk.get('ai_score'))
                        if nm and sc is not None and len(hd) == 10:
                            pick_score_index[nm].append((hd, trk_tag, int(round(float(sc)))))
            except Exception:
                pass

        def _lookup_stock_ai_score(name: str, trade_date: str, is_swing: bool):
            cands = pick_score_index.get(name, [])
            if not cands:
                return None
            try:
                td_dt = datetime.strptime(trade_date, '%Y-%m-%d')
            except Exception:
                return None
            want_tag = 'SWING' if is_swing else 'CLOSING'
            best = None
            for hd, tg, sc in cands:
                try:
                    diff = (td_dt - datetime.strptime(hd, '%Y-%m-%d')).days
                except Exception:
                    continue
                if 0 <= diff <= 8:
                    prio = (0 if tg == want_tag else 1, diff)
                    if best is None or prio < best[0]:
                        best = (prio, sc)
            return best[1] if best else None

        by_month = _dd(lambda: _dd(lambda: {'s1_pnl': 0, 's1_cnt': 0, 's1_names': [], 's2_pnl': 0, 's2_cnt': 0, 's2_names': [], 'items': []}))
        for t in trades:
            d_str = str(t.get('date') or str(t.get('timestamp') or '')[:10]).strip()
            if len(d_str) != 10:
                continue
            ym = d_str[:7]
            pnl = int(t.get('pnl_won', 0) or 0)
            ret = float(t.get('ret_pct', 0.0) or 0.0)
            trk = str(t.get('track') or 'CLOSING_BETTING')
            is_sw = (trk == 'SWING_TREND')
            nm = str(t.get('name', '')).strip()
            ai_sc = _lookup_stock_ai_score(nm, d_str, is_sw)
            cell = by_month[ym][d_str]
            if is_sw:
                cell['s2_pnl'] += pnl
                cell['s2_cnt'] += 1
                if nm and nm not in cell['s2_names']:
                    cell['s2_names'].append(nm)
            else:
                cell['s1_pnl'] += pnl
                cell['s1_cnt'] += 1
                if nm and nm not in cell['s1_names']:
                    cell['s1_names'].append(nm)
            cell['items'].append({
                'name': nm,
                'track': '스윙' if is_sw else '종가',
                'label': str(t.get('action_label') or t.get('action') or ''),
                'pnl': pnl,
                'ret': ret,
                'ai_score': ai_sc,
            })

        cur_ym = now_kst.strftime('%Y-%m')
        if cur_ym not in by_month:
            by_month[cur_ym]
        months = sorted(by_month.keys(), reverse=True)[:4]

        def _fmt_won_short(v):
            sign = '+' if v > 0 else ('-' if v < 0 else '')
            av = abs(v)
            if av >= 1000000:
                return f"{sign}{av/10000:.0f}만"
            return f"{sign}{av:,}원"

        def _risk_pill_html(d_str):
            m = market_meta.get(d_str)
            if not isinstance(m, dict) or m.get('ai_risk_score') is None:
                return ''
            rs = int(m['ai_risk_score'])
            ms = max(0, min(100, 100 - rs))
            r_cls = 'r-safe' if ms >= 60 else ('r-warn' if ms >= 40 else 'r-danger')
            return f'<span class="dpnl-risk-pill {r_cls}" title="당일 AI 시장 안전점수 {ms}점 (높을수록 강세·안전)">시장 {ms}</span>'

        m_btns = []
        m_panels = []
        for idx_m, ym in enumerate(months):
            yr, mo = int(ym[:4]), int(ym[5:7])
            act_cls = ' active' if idx_m == 0 else ''
            disp_style = 'block' if idx_m == 0 else 'none'
            m_btns.append(f'<button class="dpnl-mbtn{act_cls}" onclick="switchPnlMonth(\'{ym}\', this)">{yr}년 {mo}월</button>')

            cal_weeks = _cal.Calendar(firstweekday=0).monthdayscalendar(yr, mo)
            try:
                from src.calendar_view import collect_monthly_schedule_map as _get_sched_map
                sched_map = _get_sched_map(yr, mo, event_intel)
            except Exception:
                sched_map = {}
            day_map = by_month[ym]
            s1_m_pnl = s2_m_pnl = s1_m_cnt = s2_m_cnt = s1_m_stk = s2_m_stk = win_days = loss_days = 0
            cells_html = []
            for wk in cal_weeks:
                wk_5 = wk[:5]
                if all(d == 0 for d in wk_5):
                    continue
                for d_num in wk_5:
                    if d_num == 0:
                        cells_html.append('<div class="dpnl-cell dpnl-empty"></div>')
                        continue
                    d_str = f"{yr:04d}-{mo:02d}-{d_num:02d}"
                    r_pill = _risk_pill_html(d_str)
                    day_evs = sched_map.get(d_str, [])
                    ev_chips_html = ""
                    if day_evs:
                        ev_chips_html = (
                            '<div style="display:flex;flex-wrap:wrap;gap:2px;margin:2px 0;">'
                            + ''.join(
                                f'<span title="{ev["full"]}" style="font-size:0.62rem;font-weight:700;padding:1px 4px;border-radius:4px;'
                                f'background:rgba(45,212,191,0.16);color:#5eead4;border:1px solid rgba(45,212,191,0.35);'
                                f'white-space:nowrap;overflow:hidden;text-overflow:ellipsis;max-width:100%;">{ev["icon"]}{ev["label"]}</span>'
                                for ev in day_evs[:2]
                            )
                            + '</div>'
                        )
                    upd_items = update_log.get(d_str, [])
                    upd_text = f"[고친 것: {', '.join(upd_items)}] " if upd_items else ""
                    upd_html = ""
                    if upd_items:
                        upd_more = f' 외 {len(upd_items) - 1}건' if len(upd_items) > 1 else ''
                        upd_html = (
                            f'<div class="dpnl-upd" title="{" / ".join(upd_items)}" '
                            f'onclick="showPnlDayDetail(\'{d_str}\', this.dataset.detail)" data-detail="{upd_text}">'
                            f'🔧 {upd_items[0]}{upd_more}</div>'
                        )
                    c = day_map.get(d_str)
                    if not c or (c['s1_cnt'] == 0 and c['s2_cnt'] == 0):
                        cells_html.append(
                            f'<div class="dpnl-cell dpnl-none">'
                            f'<div class="dpnl-day-hdr"><span class="dpnl-day">{d_num}</span>{r_pill}</div>'
                            f'{upd_html}'
                            f'{ev_chips_html}'
                            f'<div class="dpnl-notrade">no trade</div>'
                            f'</div>'
                        )
                        continue
                    day_pnl = c['s1_pnl'] + c['s2_pnl']
                    s1_m_pnl += c['s1_pnl']
                    s2_m_pnl += c['s2_pnl']
                    s1_m_cnt += c['s1_cnt']
                    s2_m_cnt += c['s2_cnt']
                    s1_stk = len(c['s1_names']) or (1 if c['s1_cnt'] else 0)
                    s2_stk = len(c['s2_names']) or (1 if c['s2_cnt'] else 0)
                    s1_m_stk += s1_stk
                    s2_m_stk += s2_stk
                    if day_pnl > 0:
                        win_days += 1
                        box_cls = 'dpnl-up'
                    elif day_pnl < 0:
                        loss_days += 1
                        box_cls = 'dpnl-down'
                    else:
                        box_cls = 'dpnl-flat'

                    all_names = list(dict.fromkeys(c['s1_names'] + c['s2_names']))
                    names_str = ' · '.join(all_names)
                    stocks_html = f'<div class="dpnl-stocks" title="{names_str}">{names_str}</div>' if names_str else ''
                    s1_str = f'<span class="{"pos" if c["s1_pnl"]>=0 else "neg"}">{s1_stk}종목 {_fmt_won_short(c["s1_pnl"])}</span>' if c['s1_cnt'] else '<span class="dim">—</span>'
                    s2_str = f'<span class="{"pos" if c["s2_pnl"]>=0 else "neg"}">{s2_stk}종목 {_fmt_won_short(c["s2_pnl"])}</span>' if c['s2_cnt'] else '<span class="dim">—</span>'
                    ai_vals = [it['ai_score'] for it in c['items'] if it.get('ai_score') is not None]
                    ai_badge = f'<span class="dpnl-ai-pill" title="당일 매매 종목 평균 AI 점수">AI {int(round(sum(ai_vals)/len(ai_vals)))}</span>' if ai_vals else ''
                    m_info = market_meta.get(d_str)
                    m_prefix = f"[시장안전 {max(0, min(100, 100 - int(m_info['ai_risk_score'])))}점] " if isinstance(m_info, dict) and m_info.get('ai_risk_score') is not None else ""
                    ev_prefix = (f"[일정: {', '.join(ev['label'] for ev in day_evs)}] " if day_evs else "")
                    det_lines = (upd_text + m_prefix + ev_prefix + ' · '.join(
                        f"[{it['track']}] {it['name']}{(' (AI ' + str(it['ai_score']) + '점)') if it.get('ai_score') is not None else ''} {it['label']} ({it['pnl']:+,}원 / {it['ret']:+.2f}%)"
                        for it in c['items']
                    )).replace("'", "").replace('"', '')
                    cells_html.append(
                        f'<div class="dpnl-cell {box_cls}" onclick="showPnlDayDetail(\'{d_str}\', \'{det_lines}\')" title="클릭하여 당일 상세 보기">'
                        f'<div class="dpnl-day-hdr"><span class="dpnl-day">{d_num}</span><span class="dpnl-hdr-tags">{ai_badge}{r_pill}</span></div>'
                        f'{upd_html}'
                        f'{ev_chips_html}'
                        f'{stocks_html}'
                        f'<div class="dpnl-row"><span>S1</span>{s1_str}</div>'
                        f'<div class="dpnl-row"><span>S2</span>{s2_str}</div>'
                        f'<div class="dpnl-total"><span>DAY</span><b>{_fmt_won_short(day_pnl)}</b></div>'
                        f'</div>'
                    )

            tot_m_pnl = s1_m_pnl + s2_m_pnl
            tot_m_cnt = s1_m_cnt + s2_m_cnt
            tot_m_stk = s1_m_stk + s2_m_stk
            tot_days = win_days + loss_days
            day_wr = round(win_days / tot_days * 100.0, 1) if tot_days > 0 else 0.0
            m_panels.append(f'''
            <div class="dpnl-month-panel" id="dpnl-m-{ym}" style="display:{disp_style};">
                <div class="dpnl-dow"><div>MON</div><div>TUE</div><div>WED</div><div>THU</div><div>FRI</div></div>
                <div class="dpnl-grid">{''.join(cells_html)}</div>
                <div class="dpnl-summary">
                    <div class="dpnl-sum-title">MONTH TO DATE ({yr}년 {mo}월 · 실전 세후 체결 기준)</div>
                    <div class="dpnl-sum-row"><span>S1 종가베팅</span><b class="{"pos" if s1_m_pnl>=0 else "neg"}">{s1_m_pnl:+,}원</b><small>{s1_m_stk}종목 ({s1_m_cnt}체결)</small></div>
                    <div class="dpnl-sum-row"><span>S2 스윙</span><b class="{"pos" if s2_m_pnl>=0 else "neg"}">{s2_m_pnl:+,}원</b><small>{s2_m_stk}종목 ({s2_m_cnt}체결)</small></div>
                    <div class="dpnl-sum-row dpnl-sum-tot"><span>합계 (Combined)</span><b class="{"pos" if tot_m_pnl>=0 else "neg"}">{tot_m_pnl:+,}원</b><small>{tot_m_stk}종목 ({tot_m_cnt}체결) · 수익일 {win_days}/{tot_days}일 ({day_wr}%)</small></div>
                </div>
            </div>
            ''')

        upd_tag = f'최종 동기화: {updated_at}' if updated_at else '실전 봇 체결 시 자동 갱신'
        return f'''
        <div class="dpnl-wrap">
            <div class="dpnl-header">
                <div>
                    <div class="dpnl-title">📅 Daily P&amp;L Calendar <span class="dpnl-badge">실전 계좌</span></div>
                    <div class="dpnl-sub">초록 = 수익일 · 빨강 = 손실일 · S1 = 종가베팅 · S2 = 스윙 · N종목 = 당일 매매종목 수 · AI = 종목 평균 점수 · 시장 = 시장 안전점수(높을수록 좋음) ({upd_tag})</div>
                </div>
                <div class="dpnl-mbtns">{''.join(m_btns)}</div>
            </div>
            {''.join(m_panels)}
            <div id="dpnl-day-detail" class="dpnl-detail-bar">💡 날짜 박스를 클릭하면 해당 일자의 시장 리스크·종목 AI 점수 및 익절·손절 상세 내역이 여기에 표시됩니다.</div>
        </div>
        '''

    def _wrap_encrypted_pnl_calendar(raw_cal_html: str) -> str:
        pnl_pw = os.getenv('PNL_CAL_PASSWORD', '').strip()
        if not pnl_pw:
            return raw_cal_html
        import base64 as _b64
        import hashlib as _hl
        import hmac as _hm
        salt = os.urandom(16)
        nonce = os.urandom(16)
        dk = _hl.pbkdf2_hmac('sha256', pnl_pw.encode('utf-8'), salt, 100000, dklen=64)
        enc_key, mac_key = dk[:32], dk[32:]
        pt = raw_cal_html.encode('utf-8')
        ks = bytearray()
        ctr = 0
        while len(ks) < len(pt):
            ks.extend(_hl.sha256(enc_key + nonce + ctr.to_bytes(4, 'big')).digest())
            ctr += 1
        ct = bytes(a ^ b for a, b in zip(pt, ks))
        tag = _hm.new(mac_key, salt + nonce + ct, _hl.sha256).digest()
        b64_payload = _b64.b64encode(salt + nonce + tag + ct).decode('ascii')
        return f'''
        <div id="dpnl-lock-wrap" class="dpnl-wrap" style="text-align:center; padding:34px 20px;">
            <div style="font-size:1.8rem; margin-bottom:8px;">🔒</div>
            <div style="font-size:1.1rem; font-weight:800; color:#f8fafc; margin-bottom:6px;">개인 실전 손익 캘린더 (암호화 잠금)</div>
            <div style="font-size:0.82rem; color:#94a3b8; margin-bottom:18px;">PBKDF2 + 256-bit 암호화로 보호 중입니다. 본인 비밀번호를 입력해야 열람됩니다.</div>
            <div style="display:flex; justify-content:center; align-items:center; gap:8px; flex-wrap:wrap; max-width:420px; margin:0 auto;">
                <input id="dpnl-pw-input" type="password" placeholder="비밀번호 입력" onkeydown="if(event.key==='Enter') unlockPnlCalendar();" style="flex:1; min-width:180px; padding:9px 12px; border-radius:8px; border:1px solid #334155; background:#0f172a; color:#f8fafc; font-size:0.9rem;" />
                <button type="button" onclick="unlockPnlCalendar()" style="cursor:pointer; padding:9px 16px; border-radius:8px; border:none; background:#10b981; color:#ffffff; font-weight:800; font-size:0.88rem;">🔓 잠금 해제</button>
            </div>
            <label style="display:inline-flex; align-items:center; gap:6px; margin-top:12px; font-size:0.78rem; color:#94a3b8; cursor:pointer;">
                <input id="dpnl-pw-remember" type="checkbox" checked /> 이 기기(내 폰/PC)에서 자동 잠금해제 기억
            </label>
            <div id="dpnl-pw-err" style="margin-top:10px; font-size:0.8rem; color:#f87171; min-height:18px;"></div>
        </div>
        <div id="dpnl-unlocked-area" style="display:none;"></div>
        <script>
        window.__DPNL_ENC__ = "{b64_payload}";
        async function _decryptDpnlPayload(pw) {{
            if (!window.crypto || !window.crypto.subtle) throw new Error("HTTPS 환경에서만 복호화가 지원됩니다.");
            var enc = window.__DPNL_ENC__;
            if (enc && enc.charAt(0) === "@") {{  // 용량 절약: 암호문은 별도 파일, 잠금 해제 때만 받음
                var resp = await fetch(enc.slice(1), {{cache: "no-store"}});
                if (!resp.ok) throw new Error("암호화 파일을 불러오지 못했습니다 (" + resp.status + ")");
                enc = (await resp.text()).trim();
            }}
            var bin = atob(enc);
            var raw = new Uint8Array(bin.length);
            for (var i = 0; i < bin.length; i++) raw[i] = bin.charCodeAt(i);
            var salt = raw.slice(0, 16), nonce = raw.slice(16, 32), tag = raw.slice(32, 64), ct = raw.slice(64);
            var te = new TextEncoder();
            var km = await crypto.subtle.importKey("raw", te.encode(pw), "PBKDF2", false, ["deriveBits"]);
            var dkBuf = await crypto.subtle.deriveBits({{name:"PBKDF2", salt:salt, iterations:100000, hash:"SHA-256"}}, km, 512);
            var dk = new Uint8Array(dkBuf);
            var encKey = dk.slice(0, 32), macKeyBytes = dk.slice(32, 64);
            var macKey = await crypto.subtle.importKey("raw", macKeyBytes, {{name:"HMAC", hash:"SHA-256"}}, false, ["verify"]);
            var macInput = new Uint8Array(32 + ct.length);
            macInput.set(salt, 0); macInput.set(nonce, 16); macInput.set(ct, 32);
            var ok = await crypto.subtle.verify("HMAC", macKey, tag, macInput);
            if (!ok) throw new Error("비밀번호가 일치하지 않습니다.");
            var pt = new Uint8Array(ct.length);
            var blockIn = new Uint8Array(52);
            blockIn.set(encKey, 0); blockIn.set(nonce, 32);
            var dv = new DataView(blockIn.buffer);
            for (var off = 0, ctr = 0; off < ct.length; off += 32, ctr++) {{
                dv.setUint32(48, ctr, false);
                var blk = new Uint8Array(await crypto.subtle.digest("SHA-256", blockIn));
                for (var j = 0; j < 32 && off + j < ct.length; j++) pt[off + j] = ct[off + j] ^ blk[j];
            }}
            return new TextDecoder("utf-8").decode(pt);
        }}
        async function unlockPnlCalendar(savedPw) {{
            var inp = document.getElementById("dpnl-pw-input");
            var err = document.getElementById("dpnl-pw-err");
            var pw = (typeof savedPw === "string") ? savedPw : (inp ? inp.value.trim() : "");
            if (!pw) {{ if (err) err.textContent = "비밀번호를 입력해 주세요."; return; }}
            if (err) err.textContent = "복호화 중...";
            try {{
                var html = await _decryptDpnlPayload(pw);
                var rem = document.getElementById("dpnl-pw-remember");
                if (typeof savedPw !== "string" && rem && rem.checked) {{
                    try {{ localStorage.setItem("binistock_pnl_pw", pw); }} catch(e) {{}}
                }}
                var lockBtn = '<div style="text-align:right; margin-bottom:8px;"><button type="button" onclick="lockPnlCalendar()" style="cursor:pointer; background:rgba(239,68,68,0.16); color:#fca5a5; border:1px solid rgba(239,68,68,0.4); border-radius:7px; padding:4px 10px; font-size:0.76rem; font-weight:700;">🔒 다시 잠그기</button></div>';
                document.getElementById("dpnl-unlocked-area").innerHTML = lockBtn + html;
                document.getElementById("dpnl-unlocked-area").style.display = "block";
                document.getElementById("dpnl-lock-wrap").style.display = "none";
                if (err) err.textContent = "";
            }} catch(e) {{
                if (typeof savedPw === "string") {{
                    if (e && e.message === "비밀번호가 일치하지 않습니다.") {{ try {{ localStorage.removeItem("binistock_pnl_pw"); }} catch(_) {{}} }}  // 파일 못 받은 경우(오프라인)엔 저장 비번 유지
                    if (err) err.textContent = "";
                }} else {{
                    if (err) err.textContent = "❌ " + (e.message || "비밀번호가 틀렸습니다.");
                }}
            }}
        }}
        function lockPnlCalendar() {{
            try {{ localStorage.removeItem("binistock_pnl_pw"); }} catch(e) {{}}
            document.getElementById("dpnl-unlocked-area").innerHTML = "";
            document.getElementById("dpnl-unlocked-area").style.display = "none";
            document.getElementById("dpnl-lock-wrap").style.display = "block";
            var inp = document.getElementById("dpnl-pw-input");
            if (inp) inp.value = "";
        }}
        document.addEventListener("DOMContentLoaded", function() {{
            try {{
                var sp = localStorage.getItem("binistock_pnl_pw");
                if (sp) unlockPnlCalendar(sp);
            }} catch(e) {{}}
        }});
        </script>
        '''

    daily_pnl_cal_html = _wrap_encrypted_pnl_calendar(_build_daily_pnl_calendar_html())
    from src.architecture_view import build_encrypted_architecture_tab_html
    arch_tab_html = build_encrypted_architecture_tab_html()
    from src.theme_bubble import build_theme_bubble_tab_html
    theme_bubble_html = build_theme_bubble_tab_html()
    from src.pink_view import build_pink_tab, build_top_theme
    pink_tab_html, pink_badge = build_pink_tab(with_badge=True)
    pink_top_html = build_top_theme()
    pink_css = (Path(__file__).resolve().parent / 'src' / 'pink_view.css').read_text(encoding='utf-8')
    live_css = (Path(__file__).resolve().parent / 'src' / 'live_view.css').read_text(encoding='utf-8')
    live_js = (Path(__file__).resolve().parent / 'src' / 'live_view.js').read_text(encoding='utf-8')
    build_stamp = int(now_kst.timestamp())

    # HTML 템플릿
    html = f"""<!DOCTYPE html>
<html lang="ko">
<head>
    <meta charset="UTF-8">
    <meta http-equiv="Cache-Control" content="no-cache, no-store, must-revalidate">
    <meta http-equiv="Pragma" content="no-cache">
    <meta http-equiv="Expires" content="0">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>비니stock 실전 트레이딩 대시보드</title>
    <meta name="description" content="E-mini 나스닥 100 선물, 외인/기관 수급, 종가베팅 & 시초가 매도 타이밍 실시간 분석 대시보드">
    <link rel="manifest" href="manifest.json">
    <link rel="icon" type="image/png" href="icons/icon-192.png">
    <link rel="apple-touch-icon" href="icons/apple-touch-icon.png">
    <meta name="theme-color" content="#0b0f19">
    <link rel="preconnect" href="https://fonts.googleapis.com">
    <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
    <link href="https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@500;700&display=swap" rel="stylesheet">
    <!-- Pretendard: Google Fonts 에 없어서 jsDelivr 배포본 사용 (2026-12-12, 화면 그리기를 막지 않게 늦게 적용) -->
    <link rel="preconnect" href="https://cdn.jsdelivr.net" crossorigin>
    <link rel="stylesheet" href="https://cdn.jsdelivr.net/gh/orioncactus/pretendard@v1.3.9/dist/web/static/pretendard-dynamic-subset.min.css" media="print" onload="this.media='all'">
    <noscript><link rel="stylesheet" href="https://cdn.jsdelivr.net/gh/orioncactus/pretendard@v1.3.9/dist/web/static/pretendard-dynamic-subset.min.css"></noscript>
    <style>
        :root {{
            --bg: #0b0f19;
            --surface: #111827;
            --surface-hover: #1f2937;
            --border: rgba(255, 255, 255, 0.08);
            --text-main: #f9fafb;
            --text-sub: #9ca3af;
            --primary: #3b82f6;
            --up: #ef4444;
            --down: #3b82f6;
            --green: #10b981;
            --gold: #f59e0b;
            --purple: #8b5cf6;
        }}
        /* 모바일(갤럭시 S26 울트라 412px 등) 가독성: rem 기준 글자 12.5% 확대 (0.72rem ≈ 13px) */
        @media (max-width: 480px) {{
            html {{ font-size: 18px; -webkit-text-size-adjust: 100%; }}
        }}
        [data-theme="light"] {{
            --bg: #f8fafc;
            --surface: #ffffff;
            --surface-hover: #f1f5f9;
            --border: rgba(0, 0, 0, 0.09);
            --text-main: #0f172a;
            --text-sub: #475569;
            --primary: #2563eb;
        }}
        [data-theme="light"] body {{
            background: #f8fafc;
            color: #0f172a;
        }}
        [data-theme="light"] .metric-card,
        [data-theme="light"] .rec-card,
        [data-theme="light"] .disclosure-card,
        [data-theme="light"] .guide-card,
        [data-theme="light"] .criteria-card,
        [data-theme="light"] .swing-sim-card,
        [data-theme="light"] .risk-banner-card {{
            background: #ffffff;
            border-color: rgba(0, 0, 0, 0.1);
            box-shadow: 0 4px 14px rgba(0, 0, 0, 0.05);
        }}
        [data-theme="light"] .card-main-title,
        [data-theme="light"] .card-main-title a,
        [data-theme="light"] .card-main-title b {{
            color: #0f172a !important;
        }}
        [data-theme="light"] .card-details {{
            background: #f1f5f9;
            color: #1e293b !important;
            border-color: rgba(0, 0, 0, 0.06);
        }}
        [data-theme="light"] .rec-stock-title a {{
            color: #0f172a;
        }}
        [data-theme="light"] .rec-desc-box {{
            background: #f8fafc;
        }}
        [data-theme="light"] .rec-desc-title {{
            color: #334155;
        }}
        [data-theme="light"] .rec-desc-text {{
            color: #1e293b;
        }}
        [data-theme="light"] .sim-table th {{
            background: #f1f5f9;
            color: #334155;
        }}
        [data-theme="light"] .sim-table td {{
            border-bottom-color: rgba(0, 0, 0, 0.06);
            color: #1e293b;
        }}
        [data-theme="light"] .sim-stock-cell b {{
            color: #0f172a;
        }}
        [data-theme="light"] .criteria-item {{
            background: #f8fafc;
        }}
        [data-theme="light"] .ci-title {{
            color: #0f172a;
        }}
        [data-theme="light"] .ci-desc {{
            color: #475569;
        }}
        .header-right-controls {{
            display: flex;
            align-items: center;
            gap: 10px;
            flex-wrap: wrap;
        }}
        .toolbar-btn {{
            background: rgba(255, 255, 255, 0.06);
            color: var(--text-main);
            border: 1px solid var(--border);
            padding: 6px 12px;
            border-radius: 999px;
            font-size: 0.8rem;
            font-weight: 600;
            cursor: pointer;
            display: flex;
            align-items: center;
            gap: 6px;
            transition: all 0.2s;
        }}
        .toolbar-btn:hover {{
            background: rgba(255, 255, 255, 0.12);
            border-color: rgba(255, 255, 255, 0.2);
            transform: translateY(-1px);
        }}
        .toolbar-btn.refresh-btn {{
            background: rgba(16, 185, 129, 0.15);
            color: #34d399;
            border-color: rgba(16, 185, 129, 0.35);
        }}
        .toolbar-btn.refresh-btn:hover {{
            background: rgba(16, 185, 129, 0.28);
            border-color: #34d399;
            box-shadow: 0 0 12px rgba(16, 185, 129, 0.3);
        }}
        .toolbar-btn.cloud-btn {{
            background: rgba(59, 130, 246, 0.15);
            color: #60a5fa;
            border-color: rgba(59, 130, 246, 0.35);
        }}
        .toolbar-btn.cloud-btn:hover {{
            background: rgba(59, 130, 246, 0.28);
            border-color: #60a5fa;
            box-shadow: 0 0 12px rgba(59, 130, 246, 0.3);
        }}
        .risk-quick-refresh-btn {{
            background: rgba(255, 255, 255, 0.08);
            color: var(--text-main);
            border: 1px solid var(--border);
            padding: 3px 10px;
            border-radius: 999px;
            font-size: 0.74rem;
            font-weight: 700;
            cursor: pointer;
            margin-left: 8px;
            transition: all 0.2s;
        }}
        .risk-quick-refresh-btn:hover {{
            background: rgba(255, 255, 255, 0.18);
            color: #34d399;
            border-color: #34d399;
        }}
        .spin {{
            display: inline-block;
            animation: spinAnim 1s linear infinite;
        }}
        @keyframes spinAnim {{
            from {{ transform: rotate(0deg); }}
            to {{ transform: rotate(360deg); }}
        }}
        /* 클라우드 모달 스타일 */
        .modal-overlay {{
            position: fixed;
            top: 0; left: 0; right: 0; bottom: 0;
            background: rgba(0, 0, 0, 0.75);
            backdrop-filter: blur(6px);
            z-index: 9999;
            display: flex;
            align-items: center;
            justify-content: center;
            padding: 16px;
        }}
        .modal-content {{
            background: var(--surface);
            border: 1px solid var(--border);
            border-radius: 16px;
            max-width: 520px;
            width: 100%;
            box-shadow: 0 20px 40px rgba(0, 0, 0, 0.6);
            overflow: hidden;
            animation: modalFadeIn 0.25s ease-out;
        }}
        @keyframes modalFadeIn {{
            from {{ opacity: 0; transform: scale(0.95); }}
            to {{ opacity: 1; transform: scale(1); }}
        }}
        .modal-header {{
            padding: 16px 20px;
            display: flex;
            justify-content: space-between;
            align-items: center;
            border-bottom: 1px solid var(--border);
        }}
        .modal-header h3 {{
            margin: 0;
            font-size: 1.05rem;
            font-weight: 700;
            color: var(--text-main);
        }}
        .modal-close {{
            background: none;
            border: none;
            color: var(--text-sub);
            font-size: 1.3rem;
            cursor: pointer;
            padding: 4px;
            line-height: 1;
        }}
        .modal-body {{
            padding: 18px 20px;
            max-height: 80vh;
            overflow-y: auto;
        }}
        .modal-desc {{
            font-size: 0.85rem;
            color: var(--text-sub);
            line-height: 1.55;
            margin-bottom: 14px;
        }}
        .cloud-action-card {{
            background: rgba(255, 255, 255, 0.03);
            border: 1px solid var(--border);
            border-radius: 12px;
            padding: 12px 14px;
            margin-bottom: 12px;
        }}
        .cac-title {{
            font-size: 0.88rem;
            font-weight: 700;
            color: var(--text-main);
            margin-bottom: 4px;
        }}
        .cac-desc {{
            font-size: 0.78rem;
            color: var(--text-sub);
            line-height: 1.45;
            margin-bottom: 8px;
        }}
        .cac-btn {{
            display: inline-flex;
            align-items: center;
            justify-content: center;
            gap: 6px;
            width: 100%;
            padding: 9px 14px;
            border-radius: 8px;
            font-size: 0.85rem;
            font-weight: 700;
            text-decoration: none;
            cursor: pointer;
            border: none;
            box-sizing: border-box;
            transition: all 0.2s;
        }}
        .cac-btn.primary {{
            background: linear-gradient(135deg, #2563eb, #3b82f6);
            color: #ffffff;
        }}
        .cac-btn.primary:hover {{
            background: #1d4ed8;
            box-shadow: 0 4px 12px rgba(37, 99, 235, 0.4);
        }}
        .cac-btn.green {{
            background: #10b981;
            color: #ffffff;
            width: auto;
            white-space: nowrap;
        }}
        .token-input-row {{
            display: flex;
            gap: 8px;
        }}
        .token-input {{
            flex: 1;
            background: rgba(0, 0, 0, 0.3);
            border: 1px solid var(--border);
            border-radius: 8px;
            padding: 8px 12px;
            color: var(--text-main);
            font-size: 0.82rem;
        }}
        .token-status {{
            font-size: 0.76rem;
            margin-top: 6px;
            min-height: 16px;
        }}
        .cloud-schedule-box {{
            background: rgba(59, 130, 246, 0.05);
            border: 1px solid rgba(59, 130, 246, 0.2);
            border-radius: 12px;
            padding: 12px 14px;
            font-size: 0.8rem;
        }}
        .csb-title {{
            font-weight: 700;
            color: #60a5fa;
            margin-bottom: 4px;
        }}
        .cloud-schedule-box ul {{
            margin: 0;
            padding-left: 18px;
            color: var(--text-main);
            line-height: 1.65;
        }}
        .csb-sub {{
            margin-top: 6px;
            font-size: 0.74rem;
            color: var(--text-sub);
        }}
        .quick-etf-bar {{
            display: flex;
            align-items: center;
            gap: 6px;
            margin-top: 6px;
            flex-wrap: wrap;
        }}
        .quick-label {{
            font-size: 0.74rem;
            color: var(--text-sub);
            font-weight: 600;
        }}
        .quick-tag {{
            font-size: 0.72rem;
            font-weight: 700;
            padding: 2px 7px;
            border-radius: 4px;
            background: rgba(59, 130, 246, 0.12);
            color: #60a5fa;
            border: 1px solid rgba(59, 130, 246, 0.25);
            text-decoration: none;
            transition: all 0.15s;
        }}
        .quick-tag:hover {{
            background: #2563eb;
            color: #ffffff;
        }}
        .risk-banner-card {{
            background: linear-gradient(135deg, rgba(17, 24, 39, 0.95), rgba(15, 23, 42, 0.98));
            border: 1px solid var(--border);
            border-radius: 14px;
            padding: 16px 20px;
            margin-bottom: 24px;
            display: flex;
            justify-content: space-between;
            align-items: center;
            flex-wrap: wrap;
            gap: 16px;
            box-shadow: 0 4px 20px rgba(0, 0, 0, 0.2);
            transition: all 0.3s;
        }}
        .risk-good {{ border-left: 5px solid #10b981; }}
        .risk-caution {{ border-left: 5px solid #f59e0b; }}
        .risk-danger {{ border-left: 5px solid #ef4444; }}
        .risk-left {{ flex: 1; min-width: 280px; }}
        .risk-title-row {{
            display: flex;
            align-items: center;
            gap: 10px;
            margin-bottom: 6px;
            flex-wrap: wrap;
        }}
        .risk-icon-pill {{ font-size: 0.92rem; font-weight: 800; color: var(--text-main); }}
        .risk-status-badge {{
            font-size: 0.78rem;
            font-weight: 800;
            padding: 3px 10px;
            border-radius: 999px;
            background: rgba(255, 255, 255, 0.08);
            border: 1px solid var(--border);
        }}
        .risk-good .risk-status-badge {{
            background: rgba(16, 185, 129, 0.18);
            color: #34d399;
            border-color: rgba(16, 185, 129, 0.4);
        }}
        .risk-caution .risk-status-badge {{
            background: rgba(245, 158, 11, 0.18);
            color: #fbbf24;
            border-color: rgba(245, 158, 11, 0.4);
        }}
        .risk-danger .risk-status-badge {{
            background: rgba(239, 68, 68, 0.18);
            color: #f87171;
            border-color: rgba(239, 68, 68, 0.4);
        }}
        .risk-desc-text {{ font-size: 0.85rem; color: var(--text-sub); line-height: 1.5; }}
        .risk-right {{
            display: flex;
            flex-direction: column;
            align-items: flex-end;
            min-width: 180px;
            gap: 6px;
        }}
        .risk-score-display {{ display: flex; align-items: baseline; gap: 4px; }}
        .risk-score-num, .market-health-num {{
            font-family: 'JetBrains Mono', monospace;
            font-size: 2rem;
            font-weight: 800;
            line-height: 1;
            color: var(--text-main);
        }}
        .risk-score-unit {{ font-size: 0.85rem; color: var(--text-sub); }}
        .risk-meter-bar-container {{
            width: 180px;
            height: 8px;
            background: rgba(255, 255, 255, 0.1);
            border-radius: 999px;
            overflow: hidden;
        }}
        .risk-meter-bar-fill {{ height: 100%; border-radius: 999px; transition: width 0.5s ease; }}
        .marcap-filter-bar {{
            display: flex;
            align-items: center;
            gap: 8px;
            margin: 16px 0 20px;
            flex-wrap: wrap;
            padding: 10px 14px;
            background: rgba(255, 255, 255, 0.03);
            border: 1px solid var(--border);
            border-radius: 10px;
        }}
        .mfilter-label {{ font-size: 0.82rem; font-weight: 700; color: var(--text-sub); margin-right: 4px; }}
        .mfilter-btn {{
            background: rgba(255, 255, 255, 0.05);
            border: 1px solid var(--border);
            color: var(--text-sub);
            padding: 5px 12px;
            border-radius: 6px;
            font-size: 0.8rem;
            font-weight: 600;
            cursor: pointer;
            transition: all 0.2s;
        }}
        .mfilter-btn:hover {{ background: rgba(255, 255, 255, 0.1); color: var(--text-main); }}
        .mfilter-btn.active {{
            background: #2563eb;
            color: #ffffff;
            border-color: #3b82f6;
            box-shadow: 0 0 10px rgba(37, 99, 235, 0.4);
        }}
        .swing-sim-card {{
            background: var(--surface);
            border: 1px solid var(--border);
            border-radius: 14px;
            padding: 20px;
            margin-top: 24px;
            margin-bottom: 24px;
            box-shadow: 0 4px 20px rgba(0, 0, 0, 0.2);
        }}
        .swing-sim-header {{
            display: flex;
            justify-content: space-between;
            align-items: center;
            margin-bottom: 16px;
            flex-wrap: wrap;
            gap: 10px;
        }}
        .swing-sim-header h3 {{ font-size: 1.05rem; font-weight: 800; color: var(--text-main); margin-bottom: 4px; }}
        .sim-desc {{ font-size: 0.82rem; color: var(--text-sub); }}
        .sim-badge {{
            font-size: 0.72rem;
            font-weight: 700;
            padding: 3px 8px;
            border-radius: 999px;
            background: rgba(139, 92, 246, 0.15);
            color: #c084fc;
            border: 1px solid rgba(139, 92, 246, 0.35);
        }}
        .table-responsive {{ overflow-x: auto; -webkit-overflow-scrolling: touch; }}
        .sim-table {{ width: 100%; border-collapse: collapse; font-size: 0.85rem; text-align: left; }}
        .sim-table th {{
            padding: 10px 12px;
            background: rgba(255, 255, 255, 0.04);
            color: var(--text-sub);
            font-weight: 600;
            border-bottom: 1px solid var(--border);
            white-space: nowrap;
        }}
        .sim-table td {{ padding: 12px; border-bottom: 1px solid var(--border); white-space: nowrap; }}
        .sim-stock-cell b {{ color: var(--text-main); font-size: 0.92rem; }}
        .sim-code {{ font-size: 0.78rem; color: var(--text-sub); font-family: 'JetBrains Mono', monospace; margin-left: 4px; }}
        .sim-price-cell {{ font-weight: 700; color: var(--text-main); }}
        .sim-val {{ font-weight: 700; margin-right: 6px; }}
        .sim-pct {{ font-size: 0.72rem; font-weight: 700; padding: 2px 6px; border-radius: 4px; }}
        .badge-blue {{ background: rgba(59, 130, 246, 0.18); color: #93c5fd; }}
        * {{ margin: 0; padding: 0; box-sizing: border-box; }}
        body {{
            background: var(--bg);
            color: var(--text-main);
            font-family: 'Pretendard', -apple-system, sans-serif;
            padding: 16px 24px;
            max-width: 1560px;
            width: 96%;
            margin: 0 auto;
            line-height: 1.5;
        }}
        header {{
            display: flex;
            justify-content: space-between;
            align-items: center;
            padding: 16px 0 24px;
            border-bottom: 1px solid var(--border);
            margin-bottom: 24px;
            flex-wrap: wrap;
            gap: 12px;
        }}
        .logo-area h1 {{
            font-size: 1.5rem;
            font-weight: 800;
            background: linear-gradient(135deg, #60a5fa, #a78bfa);
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
            display: flex;
            align-items: center;
            gap: 8px;
        }}
        .time-badge {{
            font-size: 0.82rem;
            color: var(--text-sub);
            font-family: 'JetBrains Mono', monospace;
            background: rgba(255,255,255,0.05);
            padding: 6px 12px;
            border-radius: 999px;
            border: 1px solid var(--border);
        }}
        .live-dot {{
            display: inline-block;
            width: 8px;
            height: 8px;
            background: #10b981;
            border-radius: 50%;
            margin-right: 6px;
            box-shadow: 0 0 10px #10b981;
            animation: pulse 2s infinite;
        }}
        @keyframes pulse {{
            0% {{ transform: scale(0.95); opacity: 0.7; }}
            50% {{ transform: scale(1.2); opacity: 1; }}
            100% {{ transform: scale(0.95); opacity: 0.7; }}
        }}

        /* 지표 그리드 */
        .grid-indicators {{
            display: grid;
            grid-template-columns: repeat(4, minmax(0, 1fr));
            gap: 12px;
            margin-bottom: 24px;
        }}
        @media (max-width: 1080px) {{
            .grid-indicators {{
                grid-template-columns: repeat(2, minmax(0, 1fr));
            }}
        }}
        @media (max-width: 560px) {{
            .grid-indicators {{
                grid-template-columns: 1fr;
            }}
        }}
        .metric-card {{
            background: var(--surface);
            border: 1px solid var(--border);
            border-radius: 14px;
            padding: 16px;
            display: flex;
            flex-direction: column;
            justify-content: space-between;
            transition: transform 0.2s, border-color 0.2s, box-shadow 0.2s;
        }}
        .metric-card:hover {{
            border-color: rgba(255,255,255,0.22);
            transform: translateY(-2px);
            box-shadow: 0 8px 24px rgba(0, 0, 0, 0.35);
        }}
        .metric-top-row {{
            display: flex;
            justify-content: space-between;
            align-items: center;
            margin-bottom: 8px;
            gap: 6px;
        }}
        .metric-label {{
            font-size: 0.82rem;
            color: var(--text-sub);
            font-weight: 600;
            display: flex;
            align-items: center;
            gap: 6px;
        }}
        .impact-badge {{
            font-size: 0.72rem;
            font-weight: 700;
            padding: 2px 8px;
            border-radius: 999px;
            white-space: nowrap;
        }}
        .impact-good {{
            background: rgba(16, 185, 129, 0.15);
            color: #34d399;
            border: 1px solid rgba(16, 185, 129, 0.35);
        }}
        .impact-bad {{
            background: rgba(239, 68, 68, 0.15);
            color: #f87171;
            border: 1px solid rgba(239, 68, 68, 0.35);
        }}
        .impact-caution {{
            background: rgba(245, 158, 11, 0.15);
            color: #fbbf24;
            border: 1px solid rgba(245, 158, 11, 0.35);
        }}
        .impact-neutral {{
            background: rgba(156, 163, 175, 0.15);
            color: #e5e7eb;
            border: 1px solid rgba(156, 163, 175, 0.3);
        }}
        .metric-main-row {{
            display: flex;
            align-items: baseline;
            justify-content: space-between;
            margin-bottom: 2px;
        }}
        .metric-value {{
            font-size: 1.4rem;
            font-weight: 800;
            font-family: 'JetBrains Mono', monospace;
            color: #ffffff;
        }}
        .live-quote-link {{
            font-size: 0.72rem;
            font-weight: 700;
            color: #60a5fa;
            background: rgba(59, 130, 246, 0.12);
            border: 1px solid rgba(59, 130, 246, 0.3);
            border-radius: 6px;
            padding: 2px 8px;
            text-decoration: none;
            transition: all 0.2s;
            margin-left: 6px;
            white-space: nowrap;
            display: inline-flex;
            align-items: center;
            gap: 3px;
        }}
        .live-quote-link:hover {{
            background: #2563eb;
            color: #ffffff;
            border-color: #2563eb;
        }}
        .up {{ color: #f87171; }}
        .down {{ color: #60a5fa; }}
        .metric-sub {{
            font-size: 0.78rem;
            color: var(--text-sub);
            margin-bottom: 10px;
        }}
        .metric-desc {{
            background: rgba(0, 0, 0, 0.32);
            border: 1px solid rgba(255, 255, 255, 0.06);
            border-radius: 8px;
            padding: 9px 11px;
            font-size: 0.78rem;
            line-height: 1.45;
            color: #d1d5db;
            margin-top: auto;
        }}
        .metric-desc-title {{
            color: #9ca3af;
            font-weight: 700;
            font-size: 0.72rem;
            margin-bottom: 3px;
            display: flex;
            align-items: center;
            gap: 4px;
        }}
        .metric-desc-text {{
            color: #f3f4f6;
        }}

        /* 섹션 제목 */
        .section-title {{
            font-size: 1.15rem;
            font-weight: 700;
            margin: 28px 0 14px;
            display: flex;
            align-items: center;
            gap: 8px;
        }}

        /* AI 시장 안전도 레짐 배너 */
        .rec-market-alert {{
            border-radius: 14px;
            padding: 14px 18px;
            margin-bottom: 18px;
            display: flex;
            flex-direction: column;
            gap: 6px;
            border: 1px solid var(--border);
            transition: all 0.2s;
        }}
        .regime-warning {{
            background: rgba(239, 68, 68, 0.12);
            border-color: rgba(239, 68, 68, 0.4);
        }}
        .regime-bull {{
            background: rgba(16, 185, 129, 0.12);
            border-color: rgba(16, 185, 129, 0.4);
        }}
        .regime-neutral {{
            background: rgba(59, 130, 246, 0.08);
            border-color: rgba(59, 130, 246, 0.28);
        }}
        .regime-header {{
            display: flex;
            justify-content: space-between;
            align-items: center;
            flex-wrap: wrap;
            gap: 8px;
        }}
        .regime-badge {{
            font-size: 0.95rem;
            font-weight: 800;
        }}
        .regime-advice {{
            font-size: 0.82rem;
            color: #d1d5db;
        }}
        .regime-advice b {{
            color: #ffffff;
            background: rgba(255, 255, 255, 0.12);
            padding: 3px 9px;
            border-radius: 6px;
        }}
        .regime-msg {{
            font-size: 0.85rem;
            color: #f3f4f6;
            line-height: 1.55;
        }}

        /* 종목 발굴 기준 설명 카드 */
        .criteria-card {{
            background: rgba(255, 255, 255, 0.02);
            border: 1px solid rgba(255, 255, 255, 0.08);
            border-radius: 14px;
            padding: 16px 18px;
            margin-bottom: 18px;
        }}
        .criteria-head {{
            display: flex;
            justify-content: space-between;
            align-items: center;
            flex-wrap: wrap;
            gap: 8px;
            margin-bottom: 12px;
            padding-bottom: 8px;
            border-bottom: 1px solid rgba(255, 255, 255, 0.06);
            font-weight: 700;
            font-size: 0.95rem;
            color: #ffffff;
        }}
        .criteria-sub-tag {{
            font-size: 0.72rem;
            padding: 2px 8px;
            border-radius: 999px;
            background: rgba(59, 130, 246, 0.15);
            color: #60a5fa;
            border: 1px solid rgba(59, 130, 246, 0.3);
        }}
        .criteria-sub-tag.tag-purple {{
            background: rgba(139, 92, 246, 0.15);
            color: #c084fc;
            border-color: rgba(139, 92, 246, 0.3);
        }}
        .criteria-grid {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(240px, 1fr));
            gap: 12px;
        }}
        .criteria-item {{
            display: flex;
            gap: 10px;
            background: rgba(0, 0, 0, 0.25);
            border: 1px solid rgba(255, 255, 255, 0.04);
            border-radius: 10px;
            padding: 10px 12px;
        }}
        .ci-num {{
            font-family: 'JetBrains Mono', monospace;
            font-size: 0.95rem;
            font-weight: 800;
            color: #f59e0b;
            flex-shrink: 0;
            line-height: 1.2;
            padding-top: 2px;
        }}
        .ci-num.num-purple {{
            color: #a78bfa;
        }}
        .ci-content {{
            display: flex;
            flex-direction: column;
            gap: 3px;
        }}
        .ci-title {{
            font-size: 0.84rem;
            font-weight: 700;
            color: #f9fafb;
        }}
        .ci-desc {{
            font-size: 0.76rem;
            color: #9ca3af;
            line-height: 1.45;
        }}

        /* AI 추천 종목 레이더 - 1줄 5칸 대칭형 카드 네비게이션 (2줄 x 5칸) */
        .rec-nav {{
            display: grid;
            grid-template-columns: repeat(5, minmax(0, 1fr));
            gap: 9px;
            width: 100%;
            margin-bottom: 16px;
        }}
        @media (max-width: 1120px) {{
            .rec-nav {{
                grid-template-columns: repeat(3, minmax(0, 1fr));
            }}
        }}
        @media (max-width: 680px) {{
            .rec-nav {{
                grid-template-columns: repeat(2, minmax(0, 1fr));
                gap: 8px;
            }}
        }}
        .rec-tab {{
            background: linear-gradient(180deg, rgba(31, 41, 55, 0.78), rgba(17, 24, 39, 0.95));
            border: 1.5px solid rgba(255, 255, 255, 0.11);
            border-top: 3px solid rgba(255, 255, 255, 0.2);
            color: var(--text-main);
            padding: 11px 6px;
            min-height: 70px;
            border-radius: 12px;
            cursor: pointer;
            display: flex;
            flex-direction: column;
            justify-content: center;
            align-items: center;
            text-align: center;
            gap: 6px;
            transition: all 0.22s ease;
            box-shadow: 0 4px 12px rgba(0, 0, 0, 0.25);
        }}
        .rec-tab-title {{
            font-size: 0.88rem;
            font-weight: 800;
            color: #f3f4f6;
            letter-spacing: -0.03em;
            line-height: 1.25;
            white-space: nowrap;
            max-width: 100%;
            overflow: hidden;
            text-overflow: ellipsis;
        }}
        .rec-tab:hover {{
            transform: translateY(-2px);
            border-color: rgba(255, 255, 255, 0.32);
            background: linear-gradient(180deg, rgba(55, 65, 81, 0.85), rgba(31, 41, 55, 0.95));
            box-shadow: 0 8px 20px rgba(0, 0, 0, 0.38);
        }}
        .rec-tab.tab-amber {{ border-top-color: #f59e0b; }}
        .rec-tab.tab-purple {{ border-top-color: #8b5cf6; }}
        .rec-tab.tab-red {{ border-top-color: #ef4444; }}
        .rec-tab.tab-blue {{ border-top-color: #3b82f6; }}
        .rec-tab.tab-indigo {{ border-top-color: #a855f7; }}
        .rec-tab.tab-emerald {{ border-top-color: #10b981; }}
        .rec-tab.tab-cyan {{ border-top-color: #06b6d4; }}
        .rec-tab.tab-cyan.active {{
            background: linear-gradient(135deg, rgba(6, 182, 212, 0.22), rgba(59, 130, 246, 0.2));
            border-color: #06b6d4;
            border-top: 3px solid #22d3ee;
            box-shadow: 0 6px 20px rgba(6, 182, 212, 0.28);
        }}
        .rec-tab.tab-rose {{ border-top-color: #f43f5e; }}
        .rec-tab.tab-rose.active {{
            background: linear-gradient(135deg, rgba(244, 63, 94, 0.22), rgba(37, 99, 235, 0.22));
            border-color: #f43f5e;
            border-top: 3px solid #fb7185;
            box-shadow: 0 6px 20px rgba(244, 63, 94, 0.32);
        }}
        .rec-tab.tab-teal {{ border-top-color: #14b8a6; }}
        .rec-tab.tab-teal.active {{
            background: linear-gradient(135deg, rgba(20, 184, 166, 0.22), rgba(13, 148, 136, 0.22));
            border-color: #14b8a6;
            border-top: 3px solid #2dd4bf;
            box-shadow: 0 6px 20px rgba(20, 184, 166, 0.32);
        }}
        .pill-teal {{
            background: rgba(20, 184, 166, 0.2);
            color: #2dd4bf;
            border-color: rgba(20, 184, 166, 0.4);
        }}

        /* 실시간 머니플로우 전광판 (어웨이크형) 전용 CSS */
        .tmf-container {{
            display: flex;
            flex-direction: column;
            gap: 16px;
            margin-top: 6px;
        }}
        .tmf-hero-box {{
            display: flex;
            justify-content: space-between;
            align-items: center;
            flex-wrap: wrap;
            gap: 12px;
            padding: 16px 20px;
            background: linear-gradient(135deg, rgba(244, 63, 94, 0.14), rgba(30, 41, 59, 0.75));
            border: 1px solid rgba(244, 63, 94, 0.32);
            border-left: 4px solid #f43f5e;
            border-radius: 14px;
        }}
        .tmf-hero-title {{
            font-size: 1.05rem;
            font-weight: 800;
            color: #ffffff;
            display: flex;
            align-items: center;
            gap: 8px;
            flex-wrap: wrap;
        }}
        .tmf-live-badge {{
            font-size: 0.72rem;
            font-weight: 700;
            padding: 2px 8px;
            border-radius: 999px;
            background: rgba(244, 63, 94, 0.25);
            color: #fda4af;
            border: 1px solid rgba(244, 63, 94, 0.5);
        }}
        .tmf-hero-desc {{
            font-size: 0.8rem;
            color: #94a3b8;
            margin-top: 4px;
        }}
        .tmf-hero-right {{
            display: flex;
            flex-direction: column;
            align-items: flex-end;
            gap: 4px;
        }}
        .tmf-stat-badge {{
            font-size: 0.76rem;
            color: #cbd5e1;
            background: rgba(0, 0, 0, 0.35);
            padding: 4px 10px;
            border-radius: 8px;
            border: 1px solid rgba(255, 255, 255, 0.08);
        }}
        .tmf-filter-bar {{
            display: flex;
            gap: 8px;
            flex-wrap: wrap;
            margin-bottom: 2px;
        }}
        .tmf-filter-btn {{
            background: var(--surface);
            border: 1px solid var(--border);
            color: var(--text-sub);
            padding: 8px 14px;
            border-radius: 10px;
            font-size: 0.82rem;
            font-weight: 600;
            cursor: pointer;
            transition: all 0.2s;
        }}
        .tmf-filter-btn:hover {{
            color: var(--text-main);
            border-color: rgba(255, 255, 255, 0.25);
        }}
        .tmf-filter-btn.active {{
            background: #2563eb;
            color: #fff;
            border-color: #3b82f6;
            box-shadow: 0 4px 12px rgba(37, 99, 235, 0.35);
        }}
        .tmf-filter-btn.tmf-btn-up.active {{
            background: #059669;
            border-color: #10b981;
            box-shadow: 0 4px 12px rgba(16, 185, 129, 0.35);
        }}
        .tmf-filter-btn.tmf-btn-down.active {{
            background: #dc2626;
            border-color: #ef4444;
            box-shadow: 0 4px 12px rgba(239, 68, 68, 0.35);
        }}
        .tmf-grid {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(min(100%, 380px), 1fr));
            gap: 16px;
        }}
        @media (max-width: 768px) {{
            .tmf-grid {{
                grid-template-columns: 1fr;
            }}
            .tmf-hero-right {{
                align-items: flex-start;
            }}
        }}
        .tmf-card {{
            background: var(--surface);
            border: 1px solid var(--border);
            border-radius: 14px;
            overflow: hidden;
            display: flex;
            flex-direction: column;
            box-shadow: 0 4px 16px rgba(0, 0, 0, 0.25);
            transition: transform 0.2s, box-shadow 0.2s;
        }}
        .tmf-card:hover {{
            transform: translateY(-2px);
            box-shadow: 0 8px 24px rgba(0, 0, 0, 0.35);
        }}
        .tmf-card.tmf-up {{
            border-top: 3px solid #10b981;
        }}
        .tmf-card.tmf-down {{
            border-top: 3px solid #3b82f6;
        }}
        .tmf-card-header {{
            padding: 12px 16px;
            background: rgba(0, 0, 0, 0.25);
            border-bottom: 1px solid var(--border);
            display: flex;
            flex-direction: column;
            gap: 8px;
        }}
        .tmf-header-title-row {{
            display: flex;
            justify-content: space-between;
            align-items: center;
        }}
        .tmf-sector-name {{
            font-size: 0.98rem;
            font-weight: 800;
            color: #f8fafc;
            display: flex;
            align-items: center;
            gap: 6px;
        }}
        .tmf-sector-stars {{
            color: #fbbf24;
            font-size: 0.88rem;
        }}
        .tmf-dir-badge {{
            font-size: 0.72rem;
            font-weight: 700;
            padding: 3px 8px;
            border-radius: 6px;
        }}
        .tmf-dir-badge.tmf-up {{
            background: rgba(16, 185, 129, 0.2);
            color: #34d399;
            border: 1px solid rgba(16, 185, 129, 0.4);
        }}
        .tmf-dir-badge.tmf-down {{
            background: rgba(59, 130, 246, 0.2);
            color: #60a5fa;
            border: 1px solid rgba(59, 130, 246, 0.4);
        }}
        .tmf-header-sub-row {{
            display: flex;
            gap: 8px;
            align-items: center;
            font-size: 0.75rem;
            color: #94a3b8;
            flex-wrap: wrap;
        }}
        .tmf-vol-pill {{
            background: rgba(255, 255, 255, 0.06);
            padding: 2px 8px;
            border-radius: 6px;
            border: 1px solid rgba(255, 255, 255, 0.08);
        }}
        .tmf-cnt-pill {{
            background: rgba(255, 255, 255, 0.04);
            padding: 2px 8px;
            border-radius: 6px;
        }}
        .tmf-star-rank {{
            color: #fbbf24;
            font-weight: 700;
        }}
        .tmf-table-scroll {{
            overflow-y: auto;
            scrollbar-width: thin;
            scrollbar-color: rgba(255, 255, 255, 0.2) transparent;
        }}
        .tmf-table-scroll::-webkit-scrollbar {{
            width: 6px;
        }}
        .tmf-table-scroll::-webkit-scrollbar-thumb {{
            background: rgba(255, 255, 255, 0.2);
            border-radius: 3px;
        }}
        .tmf-table {{
            width: 100%;
            border-collapse: collapse;
            font-size: 0.83rem;
        }}
        .tmf-table th {{
            background: rgba(15, 23, 42, 0.85);
            color: #94a3b8;
            font-weight: 600;
            font-size: 0.74rem;
            padding: 8px 12px;
            border-bottom: 1px solid var(--border);
            position: sticky;
            top: 0;
            z-index: 2;
        }}
        .tmf-table td {{
            padding: 8px 12px;
            border-bottom: 1px solid rgba(255, 255, 255, 0.04);
            vertical-align: middle;
        }}
        .tmf-table tr:hover td {{
            background: rgba(255, 255, 255, 0.035);
        }}
        .tmf-td-name {{
            display: flex;
            align-items: center;
            gap: 6px;
            flex-wrap: wrap;
        }}
        .tmf-stock-link {{
            color: #f1f5f9;
            text-decoration: none;
            font-weight: 700;
            transition: color 0.15s;
        }}
        .tmf-stock-link:hover {{
            color: #38bdf8;
            text-decoration: underline;
        }}
        .tmf-stock-stars {{
            color: #fbbf24;
            font-size: 0.8rem;
            margin-left: 2px;
        }}
        .tmf-crown-badge {{
            font-size: 0.65rem;
            background: rgba(245, 158, 11, 0.22);
            color: #fbbf24;
            padding: 1px 5px;
            border-radius: 4px;
            border: 1px solid rgba(245, 158, 11, 0.4);
            font-weight: 800;
        }}
        .tmf-crown-badge-2 {{
            font-size: 0.65rem;
            background: rgba(59, 130, 246, 0.2);
            color: #60a5fa;
            padding: 1px 5px;
            border-radius: 4px;
            border: 1px solid rgba(59, 130, 246, 0.35);
            font-weight: 700;
        }}
        .tmf-crown-badge-3 {{
            font-size: 0.65rem;
            background: rgba(255, 255, 255, 0.08);
            color: #cbd5e1;
            padding: 1px 5px;
            border-radius: 4px;
        }}
        .tmf-td-change {{
            text-align: right;
            font-family: 'JetBrains Mono', monospace;
            font-size: 0.84rem;
        }}
        .tmf-txt-up {{
            color: #f87171 !important;
        }}
        .tmf-txt-down {{
            color: #60a5fa !important;
        }}
        .tmf-txt-even {{
            color: #94a3b8 !important;
        }}
        .tmf-td-vol {{
            text-align: right;
            font-family: 'JetBrains Mono', monospace;
            color: #e2e8f0;
            font-size: 0.78rem;
            font-weight: 600;
        }}
        .tmf-td-note {{
            text-align: center;
        }}
        .tmf-note-pill {{
            font-size: 0.68rem;
            background: rgba(255, 255, 255, 0.08);
            color: #cbd5e1;
            padding: 1px 5px;
            border-radius: 4px;
        }}
        .rec-tab.active {{
            background: linear-gradient(135deg, rgba(245, 158, 11, 0.22), rgba(37, 99, 235, 0.22));
            border-color: #f59e0b;
            border-top: 3px solid #fbbf24;
            color: #ffffff;
            transform: translateY(-2px);
            box-shadow: 0 6px 20px rgba(245, 158, 11, 0.32);
        }}
        .rec-tab.active .rec-tab-title {{
            color: #ffffff;
            text-shadow: 0 0 10px rgba(251, 191, 36, 0.35);
        }}
        [data-theme="light"] .rec-tab {{
            background: #ffffff;
            border-color: rgba(0, 0, 0, 0.12);
            box-shadow: 0 2px 8px rgba(0, 0, 0, 0.05);
        }}
        [data-theme="light"] .rec-tab-title {{
            color: #0f172a;
        }}
        [data-theme="light"] .rec-tab.active {{
            background: linear-gradient(135deg, rgba(245, 158, 11, 0.14), rgba(37, 99, 235, 0.12));
            border-color: #d97706;
        }}
        .rec-tag-pill {{
            font-size: 0.70rem;
            font-weight: 700;
            padding: 3px 8px;
            border-radius: 999px;
            background: rgba(245, 158, 11, 0.22);
            color: #fbbf24;
            border: 1px solid rgba(245, 158, 11, 0.42);
            white-space: nowrap;
            max-width: 100%;
            overflow: hidden;
            text-overflow: ellipsis;
        }}
        .pill-emerald {{
            background: rgba(16, 185, 129, 0.22);
            color: #34d399;
            border-color: rgba(16, 185, 129, 0.45);
        }}
        .pill-purple {{
            background: rgba(139, 92, 246, 0.2);
            color: #c084fc;
            border-color: rgba(139, 92, 246, 0.35);
        }}
        .pill-red {{
            background: rgba(239, 68, 68, 0.2);
            color: #f87171;
            border-color: rgba(239, 68, 68, 0.35);
        }}
        .ci-num.num-red {{
            color: #ef4444;
        }}
        .criteria-sub-tag.tag-red {{
            background: rgba(239, 68, 68, 0.15);
            color: #f87171;
            border-color: rgba(239, 68, 68, 0.3);
        }}
        .rec-strategy-banner {{
            border-radius: 12px;
            padding: 12px 16px;
            font-size: 0.85rem;
            line-height: 1.5;
            margin-bottom: 16px;
        }}
        .banner-orange {{
            background: rgba(245, 158, 11, 0.08);
            border: 1px solid rgba(245, 158, 11, 0.25);
            color: #fde68a;
        }}
        .banner-purple {{
            background: rgba(139, 92, 246, 0.08);
            border: 1px solid rgba(139, 92, 246, 0.25);
            color: #e9d5ff;
        }}
        .banner-red {{
            background: rgba(239, 68, 68, 0.08);
            border: 1px solid rgba(239, 68, 68, 0.25);
            color: #fca5a5;
        }}
        .pill-blue {{
            background: rgba(59, 130, 246, 0.2);
            color: #60a5fa;
            border-color: rgba(59, 130, 246, 0.35);
        }}
        .banner-blue {{
            background: rgba(59, 130, 246, 0.08);
            border: 1px solid rgba(59, 130, 246, 0.25);
            color: #93c5fd;
        }}
        .pill-cyan {{
            background: rgba(6, 182, 212, 0.2);
            color: #22d3ee;
            border-color: rgba(6, 182, 212, 0.38);
        }}
        .banner-cyan {{
            background: rgba(6, 182, 212, 0.08);
            border: 1px solid rgba(6, 182, 212, 0.28);
            color: #a5f3fc;
        }}
        .num-cyan {{
            background: rgba(6, 182, 212, 0.22);
            color: #22d3ee;
            border-color: rgba(6, 182, 212, 0.4);
        }}
        .tag-cyan {{
            background: rgba(6, 182, 212, 0.16);
            color: #67e8f9;
            border-color: rgba(6, 182, 212, 0.35);
        }}
        .rec-sector-badge {{
            font-size: 0.74rem;
            color: #a78bfa;
            font-weight: 700;
            margin-left: 4px;
        }}
        .rec-cat-box, .rec-cat-card {{
            font-size: 0.84rem;
            color: #f0f9ff;
            background: linear-gradient(135deg, rgba(30, 58, 138, 0.28), rgba(15, 23, 42, 0.75));
            border: 1px solid rgba(56, 189, 248, 0.35);
            border-left: 3px solid #38bdf8;
            border-radius: 10px;
            padding: 10px 12px;
            margin: 10px 0;
            line-height: 1.5;
            word-break: keep-all;
        }}
        .cat-card-header {{
            display: flex;
            justify-content: space-between;
            align-items: center;
            flex-wrap: wrap;
            gap: 6px;
            margin-bottom: 6px;
        }}
        .cat-badge-group {{
            display: flex;
            align-items: center;
            gap: 6px;
        }}
        .cat-label {{
            font-size: 0.74rem;
            font-weight: 800;
            color: #38bdf8;
            background: rgba(56, 189, 248, 0.15);
            border: 1px solid rgba(56, 189, 248, 0.3);
            border-radius: 4px;
            padding: 2px 6px;
            white-space: nowrap;
        }}
        .cat-source {{
            font-size: 0.72rem;
            font-weight: 600;
            color: #94a3b8;
            background: rgba(148, 163, 184, 0.12);
            border-radius: 4px;
            padding: 2px 6px;
        }}
        .cat-link-btn {{
            font-size: 0.73rem;
            font-weight: 700;
            color: #38bdf8;
            text-decoration: none;
            padding: 2px 8px;
            background: rgba(56, 189, 248, 0.1);
            border: 1px solid rgba(56, 189, 248, 0.35);
            border-radius: 6px;
            transition: all 0.2s;
        }}
        .cat-link-btn:hover {{
            background: rgba(56, 189, 248, 0.25);
            color: #ffffff;
            border-color: #38bdf8;
        }}
        .cat-headline {{
            font-size: 0.86rem;
            font-weight: 700;
            line-height: 1.45;
            margin-bottom: 4px;
        }}
        .cat-headline a {{
            color: #f1f5f9;
            text-decoration: none;
            transition: color 0.15s;
        }}
        .cat-headline a:hover {{
            color: #38bdf8;
            text-decoration: underline;
        }}
        .cat-body-snippet {{
            font-size: 0.76rem;
            color: #94a3b8;
            line-height: 1.4;
        }}
        .cat-text {{
            color: #e2e8f0;
            font-weight: 500;
        }}
        .hist-cat-link {{
            color: #38bdf8;
            text-decoration: none;
            font-weight: 600;
        }}
        .hist-cat-link:hover {{
            text-decoration: underline;
        }}
        .hist-cat-src {{
            color: #94a3b8;
            font-size: 0.75rem;
        }}
        .rec-sr-box {{
            font-size: 0.78rem;
            color: #f3f4f6;
            background: rgba(16, 185, 129, 0.05);
            border: 1px solid rgba(16, 185, 129, 0.22);
            border-radius: 8px;
            padding: 8px 10px;
            margin: 8px 0;
            line-height: 1.45;
        }}
        .sr-status-line {{
            color: #f9fafb;
            margin-bottom: 5px;
        }}
        .sr-badge {{
            font-weight: 700;
            color: #34d399;
        }}
        .sr-price-line {{
            display: flex;
            flex-wrap: wrap;
            gap: 6px;
        }}
        .sr-pill {{
            font-size: 0.72rem;
            padding: 2px 7px;
            border-radius: 5px;
        }}
        .sr-pill.pill-green {{
            background: rgba(16, 185, 129, 0.15);
            color: #34d399;
            border: 1px solid rgba(16, 185, 129, 0.3);
        }}
        .sr-pill.pill-gold {{
            background: rgba(245, 158, 11, 0.15);
            color: #fbbf24;
            border: 1px solid rgba(245, 158, 11, 0.3);
        }}
        .rec-bottom-action {{
            margin-top: 10px;
            margin-bottom: 8px;
        }}
        .rec-chart-link {{
            display: inline-block;
            font-size: 0.78rem;
            font-weight: 700;
            color: #38bdf8;
            text-decoration: none;
            background: rgba(56, 189, 248, 0.1);
            border: 1px solid rgba(56, 189, 248, 0.25);
            border-radius: 8px;
            padding: 6px 12px;
            transition: all 0.2s;
        }}
        .rec-chart-link:hover {{
            background: rgba(56, 189, 248, 0.2);
            border-color: #38bdf8;
            color: #ffffff;
        }}
        /* 트랙 레코드 30일 히스토리 */
        .track-summary-grid {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
            gap: 14px;
            margin-bottom: 20px;
        }}
        .track-stat-card {{
            background: var(--surface);
            border: 1px solid var(--border);
            border-radius: 14px;
            padding: 16px 20px;
        }}
        .track-stat-card.stat-winrate {{
            background: linear-gradient(135deg, rgba(16, 185, 129, 0.14), rgba(17, 24, 39, 0.95));
            border-color: rgba(16, 185, 129, 0.35);
        }}
        .track-stat-card.stat-rr {{
            background: linear-gradient(135deg, rgba(245, 158, 11, 0.14), rgba(17, 24, 39, 0.95));
            border-color: rgba(245, 158, 11, 0.35);
        }}
        .track-stat-card.stat-cum {{
            background: linear-gradient(135deg, rgba(59, 130, 246, 0.14), rgba(17, 24, 39, 0.95));
            border-color: rgba(59, 130, 246, 0.35);
        }}
        .stat-label {{
            font-size: 0.82rem;
            color: var(--text-sub);
            font-weight: 600;
            margin-bottom: 6px;
        }}
        .stat-value {{
            font-size: 1.6rem;
            font-weight: 800;
            color: #ffffff;
            margin-bottom: 4px;
        }}
        .stat-winrate .stat-value {{
            color: #34d399;
        }}
        .stat-rr .stat-value {{
            color: #fbbf24;
        }}
        .stat-cum .stat-value {{
            color: #60a5fa;
        }}
        .stat-swing-winrate .stat-value {{
            color: #c084fc;
        }}
        .stat-swing-rr .stat-value {{
            color: #fbbf24;
        }}
        .stat-swing-cum .stat-value {{
            color: #34d399;
        }}
        .stat-swing-period .stat-value {{
            color: #818cf8;
        }}
        .stat-sub {{
            font-size: 0.74rem;
            color: #9ca3af;
        }}
        .history-timeline {{
            display: flex;
            flex-direction: column;
            gap: 16px;
        }}
        .history-day-card {{
            background: var(--surface);
            border: 1px solid var(--border);
            border-radius: 14px;
            padding: 18px;
        }}
        .history-day-header {{
            display: flex;
            justify-content: space-between;
            align-items: center;
            border-bottom: 1px solid rgba(255, 255, 255, 0.08);
            padding-bottom: 12px;
            margin-bottom: 14px;
        }}
        .day-title {{
            font-size: 0.95rem;
            color: #f9fafb;
        }}
        .hist-badge {{
            font-size: 0.75rem;
            font-weight: 700;
            padding: 3px 8px;
            border-radius: 6px;
        }}
        .badge-done {{
            background: rgba(16, 185, 129, 0.18);
            color: #34d399;
            border: 1px solid rgba(16, 185, 129, 0.3);
        }}
        .badge-wait {{
            background: rgba(245, 158, 11, 0.18);
            color: #fbbf24;
            border: 1px solid rgba(245, 158, 11, 0.3);
        }}
        .history-day-body {{
            display: flex;
            flex-direction: column;
            gap: 10px;
        }}
        .hist-item {{
            background: rgba(255, 255, 255, 0.02);
            border: 1px solid rgba(255, 255, 255, 0.05);
            border-radius: 10px;
            padding: 12px 14px;
        }}
        .hist-item-header {{
            display: flex;
            justify-content: space-between;
            align-items: center;
            flex-wrap: wrap;
            gap: 8px;
        }}
        .hist-name-box a {{
            color: #ffffff;
            font-size: 0.95rem;
            text-decoration: none;
        }}
        .hist-name-box a:hover {{
            color: #60a5fa;
            text-decoration: underline;
        }}
        .hist-code {{
            font-size: 0.76rem;
            color: #9ca3af;
            font-family: 'JetBrains Mono', monospace;
        }}
        .hist-sector {{
            font-size: 0.75rem;
            color: #a78bfa;
            margin-left: 6px;
            font-weight: 700;
        }}
        .hist-marcap {{
            font-size: 0.72rem;
            color: #93c5fd;
            background: rgba(59, 130, 246, 0.12);
            border: 1px solid rgba(59, 130, 246, 0.25);
            padding: 1px 6px;
            border-radius: 4px;
            font-weight: 600;
            margin-left: 6px;
        }}
        .hist-result {{
            font-size: 0.85rem;
            color: #d1d5db;
        }}
        .res-badge {{
            font-size: 0.74rem;
            font-weight: 700;
            padding: 2px 7px;
            border-radius: 5px;
            margin-left: 6px;
        }}
        .res-badge.win {{
            background: rgba(16, 185, 129, 0.2);
            color: #34d399;
            border: 1px solid rgba(16, 185, 129, 0.35);
        }}
        .res-badge.even {{
            background: rgba(59, 130, 246, 0.2);
            color: #60a5fa;
            border: 1px solid rgba(59, 130, 246, 0.35);
        }}
        .res-badge.loss {{
            background: rgba(239, 68, 68, 0.2);
            color: #f87171;
            border: 1px solid rgba(239, 68, 68, 0.35);
        }}
        .res-badge.win-gold {{
            background: rgba(245, 158, 11, 0.2);
            color: #fbbf24;
            border: 1px solid rgba(245, 158, 11, 0.4);
        }}
        .res-badge.wait {{
            background: rgba(156, 163, 175, 0.15);
            color: #d1d5db;
            border: 1px solid rgba(156, 163, 175, 0.3);
        }}
        .hist-cat {{
            font-size: 0.78rem;
            color: #9ca3af;
            margin-top: 6px;
            padding-top: 6px;
            border-top: 1px dashed rgba(255, 255, 255, 0.06);
        }}
        .rec-grid {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(min(100%, 320px), 1fr));
            gap: 16px;
            margin-bottom: 28px;
        }}
        .rec-card {{
            background: var(--surface);
            border: 1px solid var(--border);
            border-radius: 14px;
            padding: 18px;
            display: flex;
            flex-direction: column;
            justify-content: space-between;
            transition: all 0.25s;
            position: relative;
        }}
        .rec-card:hover {{
            transform: translateY(-3px);
            box-shadow: 0 10px 28px rgba(0, 0, 0, 0.4);
        }}
        .rec-card.theme-closing {{
            border-top: 3px solid #f59e0b;
        }}
        .rec-card.theme-swing, .rec-card.theme-pullback {{
            border-top: 3px solid #8b5cf6;
        }}
        .rec-card.theme-breakout {{
            border-top: 3px solid #ef4444;
        }}
        .rec-card.theme-condition {{
            border-top: 3px solid #06b6d4;
        }}
        .rec-card-top {{
            display: flex;
            justify-content: space-between;
            align-items: center;
            margin-bottom: 12px;
        }}
        .rec-stock-title a {{
            font-size: 1.15rem;
            font-weight: 800;
            color: #ffffff !important;
            text-decoration: none;
            display: inline-flex;
            align-items: center;
            gap: 6px;
        }}
        .rec-stock-title a:hover {{
            text-decoration: underline;
        }}
        .rec-code {{
            font-size: 0.8rem;
            color: #9ca3af;
            font-family: 'JetBrains Mono', monospace;
            font-weight: 600;
        }}
        .rec-market-badge {{
            font-size: 0.7rem;
            padding: 2px 6px;
            border-radius: 4px;
            background: rgba(255, 255, 255, 0.08);
            color: #d1d5db;
            margin-left: 4px;
        }}
        .rec-marcap-badge {{
            font-size: 0.7rem;
            padding: 2px 6px;
            border-radius: 4px;
            background: rgba(59, 130, 246, 0.12);
            color: #93c5fd;
            border: 1px solid rgba(59, 130, 246, 0.25);
            margin-left: 4px;
            font-weight: 600;
        }}
        .rec-score-badge {{
            font-size: 0.74rem;
            font-weight: 700;
            padding: 3px 9px;
            border-radius: 999px;
            background: rgba(16, 185, 129, 0.15);
            color: #34d399;
            border: 1px solid rgba(16, 185, 129, 0.35);
        }}
        .rec-price-row {{
            display: flex;
            justify-content: space-between;
            align-items: baseline;
            margin-bottom: 14px;
            padding-bottom: 10px;
            border-bottom: 1px solid rgba(255, 255, 255, 0.06);
        }}
        .rec-label {{
            font-size: 0.78rem;
            color: var(--text-sub);
            margin-right: 6px;
        }}
        .rec-price {{
            font-size: 1.35rem;
            font-weight: 800;
            font-family: 'JetBrains Mono', monospace;
            color: #ffffff;
        }}
        .rec-change-box {{
            font-size: 0.88rem;
            font-weight: 700;
            font-family: 'JetBrains Mono', monospace;
        }}
        .rec-target-box {{
            display: grid;
            grid-template-columns: 1fr 1fr 1fr;
            gap: 6px;
            background: rgba(0, 0, 0, 0.35);
            border: 1px solid rgba(255, 255, 255, 0.06);
            border-radius: 10px;
            padding: 10px;
            margin-bottom: 12px;
            text-align: center;
        }}
        .target-col .t-label {{
            font-size: 0.68rem;
            color: #9ca3af;
            margin-bottom: 4px;
        }}
        .target-col .t-val {{
            font-size: 0.88rem;
            font-weight: 700;
            font-family: 'JetBrains Mono', monospace;
        }}
        .col-t1 .t-val {{ color: #f87171; }}
        .col-t2 .t-val {{ color: #ef4444; }}
        .col-sl .t-val {{ color: #60a5fa; }}
        .col-t3 .t-val {{ color: #fbbf24; }}
        .rec-target-box.four-col {{ grid-template-columns: repeat(4, 1fr); }}
        @media (max-width: 480px) {{
            .rec-target-box.four-col {{ grid-template-columns: repeat(2, 1fr); }}
        }}
        .rec-date-badge {{
            font-size: 0.76rem;
            color: #c4b5fd;
            background: rgba(139, 92, 246, 0.12);
            border: 1px solid rgba(139, 92, 246, 0.35);
            border-radius: 8px;
            padding: 5px 10px;
            margin: 6px 0 10px;
            line-height: 1.5;
        }}
        .rec-desc-box {{
            background: rgba(0, 0, 0, 0.2);
            border: 1px solid rgba(255, 255, 255, 0.04);
            border-radius: 8px;
            padding: 10px;
            font-size: 0.8rem;
            line-height: 1.5;
            margin-bottom: 10px;
        }}
        .rec-desc-title {{
            color: #9ca3af;
            font-weight: 600;
            font-size: 0.74rem;
            margin-bottom: 3px;
        }}
        .rec-desc-text {{
            color: #f3f4f6;
            margin-bottom: 6px;
        }}
        .rec-period-tag {{
            font-size: 0.72rem;
            color: #fbbf24;
            font-weight: 600;
        }}
        .rec-tags-row {{
            display: flex;
            gap: 6px;
            flex-wrap: wrap;
        }}
        .rec-tag {{
            font-size: 0.7rem;
            padding: 2px 7px;
            border-radius: 4px;
            background: rgba(255, 255, 255, 0.06);
            color: #9ca3af;
        }}
        .rec-tag-splus {{
            background: rgba(251, 191, 36, 0.18);
            color: #fcd34d;
            border: 1px solid rgba(251, 191, 36, 0.45);
            font-weight: 700;
        }}
        .rec-tag-s-foreign {{
            background: rgba(249, 115, 22, 0.18);
            color: #fdba74;
            border: 1px solid rgba(249, 115, 22, 0.45);
            font-weight: 700;
        }}
        .rec-tag-s-organ {{
            background: rgba(16, 185, 129, 0.18);
            color: #6ee7b7;
            border: 1px solid rgba(16, 185, 129, 0.45);
            font-weight: 700;
        }}
        .rec-tag-a {{
            background: rgba(59, 130, 246, 0.18);
            color: #93c5fd;
            border: 1px solid rgba(59, 130, 246, 0.4);
            font-weight: 600;
        }}
        .rec-tag-b {{
            background: rgba(148, 163, 184, 0.16);
            color: #cbd5e1;
            border: 1px solid rgba(148, 163, 184, 0.35);
            font-weight: 600;
        }}
        .rec-tag-c {{
            background: rgba(100, 116, 139, 0.12);
            color: #94a3b8;
            border: 1px solid rgba(100, 116, 139, 0.25);
        }}
        .rec-tag-warn {{
            background: rgba(234, 179, 8, 0.16);
            color: #fde047;
            border: 1px solid rgba(234, 179, 8, 0.4);
            font-weight: 600;
        }}
        .rec-tag-danger {{
            background: rgba(239, 68, 68, 0.2);
            color: #fca5a5;
            border: 1px solid rgba(239, 68, 68, 0.45);
            font-weight: 700;
        }}

        /* 가이드 탭 & 박스 */
        .tabs {{
            display: flex;
            gap: 8px;
            flex-wrap: wrap;
            align-items: center;
            padding-bottom: 4px;
            margin-bottom: 14px;
            scrollbar-width: none;
            -ms-overflow-style: none;
        }}
        .tabs::-webkit-scrollbar {{
            display: none;
        }}
        .tab-btn {{
            background: var(--surface);
            border: 1px solid var(--border);
            color: var(--text-sub);
            padding: 10px 16px;
            border-radius: 10px;
            font-size: 0.88rem;
            font-weight: 600;
            cursor: pointer;
            white-space: nowrap;
            transition: all 0.2s;
        }}
        .tab-btn.active {{
            background: #2563eb;
            color: #fff;
            border-color: #3b82f6;
            box-shadow: 0 4px 14px rgba(37,99,235,0.4);
        }}
        .guide-content {{
            background: var(--surface);
            border: 1px solid var(--border);
            border-radius: 16px;
            padding: 22px;
            line-height: 1.8;
            font-size: 0.95rem;
            white-space: pre-line;
            box-shadow: 0 10px 30px rgba(0,0,0,0.3);
        }}

        /* 공시 카테고리 탭 네비게이션 */
        .disclosure-nav {{
            display: flex;
            gap: 10px;
            flex-wrap: wrap;
            align-items: center;
            padding-bottom: 4px;
            margin-bottom: 20px;
            scrollbar-width: none;
            -ms-overflow-style: none;
        }}
        .disclosure-nav::-webkit-scrollbar {{
            display: none;
        }}
        .disc-tab {{
            background: var(--surface);
            border: 1px solid var(--border);
            color: var(--text-sub);
            padding: 10px 18px;
            border-radius: 12px;
            font-size: 0.9rem;
            font-weight: 600;
            cursor: pointer;
            white-space: nowrap;
            display: flex;
            align-items: center;
            gap: 8px;
            transition: all 0.2s;
        }}
        .disc-tab:hover {{
            border-color: rgba(255,255,255,0.2);
            color: var(--text-main);
        }}
        .disc-tab.active {{
            background: rgba(59, 130, 246, 0.18);
            border-color: #3b82f6;
            color: #ffffff;
            box-shadow: 0 4px 14px rgba(59, 130, 246, 0.25);
        }}
        .tab-count {{
            display: inline-block;
            font-size: 0.75rem;
            padding: 2px 7px;
            border-radius: 999px;
            background: rgba(255, 255, 255, 0.08);
            color: var(--text-sub);
            font-family: 'JetBrains Mono', monospace;
        }}
        .disc-tab.active .tab-count {{
            background: #3b82f6;
            color: #fff;
        }}
        .count-green {{ background: rgba(16, 185, 129, 0.2); color: #34d399; }}
        .count-gold {{ background: rgba(245, 158, 11, 0.2); color: #fbbf24; }}
        .count-purple {{ background: rgba(139, 92, 246, 0.2); color: #a78bfa; }}

        /* 카테고리 그룹 컨테이너 */
        .category-group {{
            background: var(--surface);
            border: 1px solid var(--border);
            border-radius: 16px;
            padding: 20px;
            margin-bottom: 24px;
            transition: all 0.3s;
        }}
        .category-header {{
            display: flex;
            justify-content: space-between;
            align-items: center;
            flex-wrap: wrap;
            gap: 8px;
            padding-bottom: 14px;
            margin-bottom: 16px;
            border-bottom: 1px solid rgba(255, 255, 255, 0.06);
        }}
        summary.category-header {{ cursor: pointer; list-style: none; }}
        summary.category-header::-webkit-details-marker {{ display: none; }}
        details.category-group:not([open]) > summary.category-header {{ padding-bottom: 0; margin-bottom: 0; border-bottom: none; }}
        details.category-group > summary .cat-toggle {{ font-size: 0.76rem; color: #94a3b8; font-weight: 600; margin-left: 6px; }}
        details.category-group[open] > summary .cat-toggle::before {{ content: '▲ 접기'; }}
        details.category-group:not([open]) > summary .cat-toggle::before {{ content: '▼ 펼치기'; }}
        .cat-title {{
            font-size: 1.1rem;
            font-weight: 700;
            display: flex;
            align-items: center;
            gap: 8px;
        }}
        .cat-badge {{
            font-size: 0.78rem;
            font-weight: 600;
            padding: 4px 10px;
            border-radius: 999px;
        }}
        .header-green .cat-title {{ color: #34d399; }}
        .header-green .cat-badge {{ background: rgba(16, 185, 129, 0.15); color: #34d399; border: 1px solid rgba(16, 185, 129, 0.3); }}
        .header-gold .cat-title {{ color: #fbbf24; }}
        .header-gold .cat-badge {{ background: rgba(245, 158, 11, 0.15); color: #fbbf24; border: 1px solid rgba(245, 158, 11, 0.3); }}
        .header-purple .cat-title {{ color: #c084fc; }}
        .header-purple .cat-badge {{ background: rgba(139, 92, 246, 0.15); color: #c084fc; border: 1px solid rgba(139, 92, 246, 0.3); }}

        /* 공시 카드 스타일 */
        .disclosure-grid {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(min(100%, 320px), 1fr));
            gap: 14px;
        }}
        .disclosure-card {{
            background: rgba(17, 24, 39, 0.7);
            border: 1px solid var(--border);
            border-radius: 12px;
            padding: 16px;
            transition: transform 0.2s, border-color 0.2s, box-shadow 0.2s;
            position: relative;
        }}
        .disclosure-card:hover {{
            transform: translateY(-2px);
            border-color: rgba(255, 255, 255, 0.2);
            box-shadow: 0 8px 24px rgba(0, 0, 0, 0.3);
        }}
        .disclosure-card.type-earnings {{
            border-left: 4px solid #10b981;
        }}
        .disclosure-card.type-burn {{
            border-left: 4px solid #ef4444;
            background: linear-gradient(135deg, rgba(239, 68, 68, 0.08), rgba(17, 24, 39, 0.95));
        }}
        .disclosure-card.type-buyback {{
            border-left: 4px solid #f59e0b;
        }}
        .disclosure-card.type-ir {{
            border-left: 4px solid #8b5cf6;
        }}
        .disclosure-card.is-burn {{
            border-color: rgba(239, 68, 68, 0.5);
            box-shadow: 0 4px 20px rgba(239, 68, 68, 0.15);
        }}
        .disclosure-card.is-watchlist {{
            background: linear-gradient(135deg, rgba(245, 158, 11, 0.06), rgba(17, 24, 39, 0.95));
            border-color: rgba(245, 158, 11, 0.35);
        }}
        .card-top-row {{
            display: flex;
            justify-content: space-between;
            align-items: center;
            margin-bottom: 10px;
        }}
        .watch-tag {{
            font-size: 0.74rem;
            font-weight: 700;
            color: #fbbf24;
            background: rgba(245, 158, 11, 0.15);
            padding: 3px 8px;
            border-radius: 6px;
            border: 1px solid rgba(245, 158, 11, 0.35);
        }}
        .watch-tag.tag-burn {{
            color: #fca5a5;
            background: rgba(239, 68, 68, 0.22);
            border-color: rgba(239, 68, 68, 0.5);
            box-shadow: 0 0 10px rgba(239, 68, 68, 0.2);
        }}
        .watch-tag.tag-surprise {{
            color: #34d399;
            background: rgba(16, 185, 129, 0.18);
            border-color: rgba(16, 185, 129, 0.4);
        }}
        .watch-tag.tag-turnaround {{
            color: #60a5fa;
            background: rgba(59, 130, 246, 0.18);
            border-color: rgba(59, 130, 246, 0.4);
        }}
        .watch-tag.tag-growth {{
            color: #a78bfa;
            background: rgba(139, 92, 246, 0.18);
            border-color: rgba(139, 92, 246, 0.4);
        }}
        .watch-tag.tag-buyback {{
            color: #fbbf24;
            background: rgba(245, 158, 11, 0.18);
            border-color: rgba(245, 158, 11, 0.4);
        }}
        .badge-fire {{
            background: rgba(239, 68, 68, 0.2);
            color: #f87171;
            border: 1px solid rgba(239, 68, 68, 0.4);
        }}
        .badge {{
            font-size: 0.75rem;
            font-weight: 700;
            padding: 3px 8px;
            border-radius: 6px;
        }}
        .badge-green {{ background: rgba(16,185,129,0.2); color: #34d399; }}
        .badge-gold {{ background: rgba(245,158,11,0.2); color: #fbbf24; }}
        .badge-purple {{ background: rgba(139,92,246,0.2); color: #a78bfa; }}
        .card-main-title {{
            font-size: 0.98rem;
            font-weight: 700;
            color: #ffffff !important;
            margin-bottom: 8px;
            line-height: 1.45;
        }}
        .card-main-title a,
        .card-main-title a:link,
        .card-main-title a:visited,
        .card-main-title a:hover,
        .card-main-title a:active,
        .card-main-title b {{
            color: #ffffff !important;
            text-decoration: underline;
            text-decoration-color: rgba(255, 255, 255, 0.4);
            font-weight: 700;
        }}
        .card-main-title a:hover {{
            color: #ffffff !important;
            text-decoration-color: #ffffff;
        }}
        .card-details {{
            font-size: 0.85rem;
            color: #f3f4f6 !important;
            line-height: 1.65;
            background: rgba(0, 0, 0, 0.35);
            padding: 10px 12px;
            border-radius: 8px;
            border: 1px solid rgba(255, 255, 255, 0.08);
        }}
        .card-details a,
        .card-details a:link,
        .card-details a:visited,
        .card-details a:hover {{
            color: #ffffff !important;
            text-decoration: underline;
        }}
        .card-details b {{
            color: #ffffff !important;
        }}
        .empty-card {{
            padding: 30px;
            text-align: center;
            color: var(--text-sub);
            background: rgba(0, 0, 0, 0.2);
            border-radius: 12px;
            border: 1px dashed rgba(255, 255, 255, 0.08);
            grid-column: 1 / -1;
            font-size: 0.88rem;
        }}

        footer {{
            margin-top: 48px;
            padding: 24px 0;
            text-align: center;
            border-top: 1px solid var(--border);
            color: var(--text-sub);
            font-size: 0.82rem;
        }}

        /* 🔝 상단 고정(Sticky) 퀵 탭바 */
        .top-sticky-nav {{
            position: sticky;
            top: 0;
            z-index: 120;
            display: flex;
            align-items: center;
            gap: 8px;
            padding: 10px 14px;
            margin: 0 0 14px 0;
            background: rgba(15, 23, 42, 0.92);
            backdrop-filter: blur(12px);
            border: 1px solid var(--border);
            border-radius: 14px;
            overflow-x: auto;
            scrollbar-width: none;
            box-shadow: 0 6px 20px rgba(0, 0, 0, 0.28);
        }}
        .top-sticky-nav::-webkit-scrollbar {{ display: none; }}
        .top-nav-pill {{
            flex: 0 0 auto;
            padding: 8px 14px;
            border-radius: 10px;
            border: 1px solid rgba(255, 255, 255, 0.12);
            background: rgba(255, 255, 255, 0.05);
            color: var(--text-main);
            font-size: 0.84rem;
            font-weight: 700;
            cursor: pointer;
            transition: all 0.15s ease;
            white-space: nowrap;
        }}
        .top-nav-pill:hover {{ background: rgba(255, 255, 255, 0.12); transform: translateY(-1px); }}
        .top-nav-pill.active {{
            background: linear-gradient(135deg, #f59e0b, #ea580c);
            color: #ffffff;
            border-color: transparent;
            box-shadow: 0 3px 12px rgba(245, 158, 11, 0.38);
        }}
        .top-nav-pill.pill-pnl.active {{
            background: linear-gradient(135deg, #10b981, #059669);
            box-shadow: 0 3px 12px rgba(16, 185, 129, 0.4);
        }}
        body.light-theme .top-sticky-nav {{ background: rgba(255, 255, 255, 0.94); box-shadow: 0 4px 16px rgba(15, 23, 42, 0.08); }}
        body.light-theme .top-nav-pill {{ border-color: rgba(15, 23, 42, 0.12); background: rgba(15, 23, 42, 0.04); color: #1e293b; }}

        /* 📐 상단 상세 시황 접기/펼치기 아코디언 */
        .macro-accordion {{
            margin: 0 0 16px 0;
            border: 1px solid var(--border);
            border-radius: 14px;
            background: rgba(255, 255, 255, 0.02);
            overflow: hidden;
        }}
        .macro-accordion > summary {{
            list-style: none;
            cursor: pointer;
            padding: 12px 16px;
            font-size: 0.88rem;
            font-weight: 700;
            color: var(--text-main);
            display: flex;
            justify-content: space-between;
            align-items: center;
            background: rgba(255, 255, 255, 0.03);
            user-select: none;
        }}
        .macro-accordion > summary::-webkit-details-marker {{ display: none; }}
        .macro-accordion > summary .acc-hint {{ font-size: 0.78rem; color: var(--text-sub); font-weight: 500; }}
        .macro-accordion[open] > summary {{ border-bottom: 1px solid var(--border); }}
        .macro-accordion-body {{ padding: 14px; }}

        /* 📅 Daily P&L Calendar Heatmap */
        .dpnl-wrap {{
            background: #111827;
            border: 1px solid rgba(255, 255, 255, 0.1);
            border-radius: 16px;
            padding: 18px;
            color: #f3f4f6;
        }}
        .dpnl-header {{
            display: flex;
            justify-content: space-between;
            align-items: flex-start;
            flex-wrap: wrap;
            gap: 10px;
            margin-bottom: 14px;
        }}
        .dpnl-title {{ font-size: 1.25rem; font-weight: 800; letter-spacing: -0.02em; }}
        .dpnl-badge {{
            font-size: 0.72rem;
            padding: 3px 8px;
            border-radius: 999px;
            background: rgba(16, 185, 129, 0.2);
            color: #34d399;
            border: 1px solid rgba(16, 185, 129, 0.45);
            vertical-align: middle;
            margin-left: 6px;
        }}
        .dpnl-sub {{ font-size: 0.78rem; color: #9ca3af; margin-top: 4px; }}
        .dpnl-mbtns {{ display: flex; gap: 6px; flex-wrap: wrap; }}
        .dpnl-mbtn {{
            padding: 6px 12px;
            border-radius: 8px;
            border: 1px solid rgba(255, 255, 255, 0.14);
            background: rgba(255, 255, 255, 0.05);
            color: #d1d5db;
            font-size: 0.8rem;
            font-weight: 700;
            cursor: pointer;
        }}
        .dpnl-mbtn.active {{ background: #10b981; color: #052e16; border-color: #34d399; }}
        .dpnl-dow {{
            display: grid;
            grid-template-columns: repeat(5, minmax(0, 1fr));  /* 긴 🔧 기록이 칸을 밀어내지 않게 (2026-12-11) */
            gap: 8px;
            text-align: center;
            font-size: 0.74rem;
            font-weight: 700;
            color: #9ca3af;
            margin-bottom: 6px;
        }}
        .dpnl-grid {{
            display: grid;
            grid-template-columns: repeat(5, minmax(0, 1fr));  /* 긴 🔧 기록이 칸을 밀어내지 않게 (2026-12-11) */
            gap: 8px;
        }}
        .dpnl-cell {{
            border-radius: 10px;
            padding: 9px 10px;
            min-height: 92px;
            min-width: 0;
            display: flex;
            flex-direction: column;
            justify-content: space-between;
            border: 1px solid rgba(255, 255, 255, 0.08);
            transition: transform 0.12s ease;
        }}
        .dpnl-cell.dpnl-up {{
            background: linear-gradient(180deg, rgba(16, 185, 129, 0.28), rgba(6, 78, 59, 0.45));
            border-color: rgba(52, 211, 153, 0.65);
            cursor: pointer;
        }}
        .dpnl-cell.dpnl-down {{
            background: linear-gradient(180deg, rgba(239, 68, 68, 0.28), rgba(127, 29, 29, 0.48));
            border-color: rgba(248, 113, 113, 0.65);
            cursor: pointer;
        }}
        .dpnl-cell.dpnl-flat {{
            background: rgba(100, 116, 139, 0.25);
            border-color: rgba(148, 163, 184, 0.5);
            cursor: pointer;
        }}
        .dpnl-cell.dpnl-up:hover, .dpnl-cell.dpnl-down:hover {{ transform: translateY(-2px); }}
        .dpnl-cell.dpnl-none {{ background: rgba(31, 41, 55, 0.75); }}
        .dpnl-cell.dpnl-empty {{ background: transparent; border-color: transparent; }}
        .dpnl-day-hdr {{ display: flex; justify-content: space-between; align-items: center; gap: 4px; margin-bottom: 3px; }}
        .dpnl-stocks {{
            font-size: 0.69rem; font-weight: 700; color: #e2e8f0;
            white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
            margin-bottom: 4px; letter-spacing: -0.02em;
        }}
        .dpnl-day {{ font-size: 0.92rem; font-weight: 800; color: #f9fafb; }}
        .dpnl-hdr-tags {{ display: inline-flex; align-items: center; gap: 3px; flex-wrap: nowrap; }}
        .dpnl-ai-pill {{
            font-size: 0.62rem; font-weight: 800; padding: 1px 5px; border-radius: 5px;
            background: rgba(59, 130, 246, 0.25); color: #93c5fd; border: 1px solid rgba(59, 130, 246, 0.45);
            font-family: 'JetBrains Mono', monospace; white-space: nowrap;
        }}
        .dpnl-risk-pill {{
            font-size: 0.62rem; font-weight: 800; padding: 1px 5px; border-radius: 5px;
            font-family: 'JetBrains Mono', monospace; white-space: nowrap;
        }}
        .dpnl-risk-pill.r-safe {{ background: rgba(16, 185, 129, 0.22); color: #6ee7b7; border: 1px solid rgba(16, 185, 129, 0.45); }}
        .dpnl-risk-pill.r-warn {{ background: rgba(245, 158, 11, 0.22); color: #fcd34d; border: 1px solid rgba(245, 158, 11, 0.45); }}
        .dpnl-risk-pill.r-danger {{ background: rgba(239, 68, 68, 0.24); color: #fca5a5; border: 1px solid rgba(239, 68, 68, 0.5); }}
        .dpnl-notrade {{ font-size: 0.72rem; color: #6b7280; text-align: center; margin: auto 0; }}
        .dpnl-upd {{ font-size: 0.64rem; font-weight: 700; color: #fcd34d; background: rgba(251,191,36,0.14); border: 1px solid rgba(251,191,36,0.4); border-radius: 4px; padding: 1px 4px; margin: 2px 0; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; cursor: pointer; }}
        .dpnl-row {{
            display: flex;
            justify-content: space-between;
            font-size: 0.72rem;
            font-family: 'JetBrains Mono', monospace;
            color: #d1d5db;
            gap: 4px;
        }}
        .dpnl-row .pos, .dpnl-sum-row .pos {{ color: #4ade80; font-weight: 700; }}
        .dpnl-row .neg, .dpnl-sum-row .neg {{ color: #f87171; font-weight: 700; }}
        .dpnl-row .dim {{ color: #6b7280; }}
        .dpnl-total {{
            display: flex;
            justify-content: space-between;
            align-items: center;
            margin-top: 6px;
            padding-top: 5px;
            border-top: 1px solid rgba(255, 255, 255, 0.14);
            font-size: 0.76rem;
            font-family: 'JetBrains Mono', monospace;
            color: #ffffff;
        }}
        .dpnl-summary {{
            margin-top: 16px;
            padding: 14px 16px;
            border-radius: 12px;
            background: rgba(0, 0, 0, 0.35);
            border: 1px solid rgba(255, 255, 255, 0.08);
        }}
        .dpnl-sum-title {{ font-size: 0.75rem; font-weight: 700; color: #9ca3af; letter-spacing: 0.04em; margin-bottom: 8px; }}
        .dpnl-sum-row {{
            display: flex;
            justify-content: space-between;
            align-items: center;
            padding: 4px 0;
            font-size: 0.88rem;
            font-family: 'JetBrains Mono', monospace;
        }}
        .dpnl-sum-row small {{ color: #9ca3af; font-size: 0.76rem; min-width: 110px; text-align: right; }}
        .dpnl-sum-tot {{
            margin-top: 6px;
            padding-top: 8px;
            border-top: 1px solid rgba(255, 255, 255, 0.12);
            font-size: 0.96rem;
            font-weight: 800;
        }}
        .dpnl-detail-bar {{
            margin-top: 12px;
            padding: 10px 14px;
            border-radius: 10px;
            background: rgba(59, 130, 246, 0.12);
            border: 1px solid rgba(96, 165, 250, 0.3);
            font-size: 0.8rem;
            color: #dbeafe;
            line-height: 1.5;
        }}
        @media (max-width: 640px) {{
            .dpnl-grid, .dpnl-dow {{ gap: 4px; }}
            .dpnl-cell {{ padding: 6px 5px; min-height: 78px; }}
            .dpnl-row, .dpnl-total {{ font-size: 0.63rem; }}
            .dpnl-day {{ font-size: 0.8rem; }}
        }}
        /* === BiniStock Fintech UI v2.1.1: 큼직한 핵심 4대 빅버튼 · 보조 6대 서브탭 · 선명한 카드 타이포 === */
        body {{
            background-color: #090d16;
            letter-spacing: -0.015em;
        }}
        .rec-price, .t-val, .rec-change-box, .rec-score-badge, .market-health-num, .metric-value {{
            font-variant-numeric: tabular-nums;
        }}
        .top-sticky-nav {{
            position: relative;
            top: auto;
            display: flex;
            flex-direction: column;
            align-items: stretch;
            width: 100%;
            box-sizing: border-box;
            gap: 10px;
            background: transparent;
            border: none;
            box-shadow: none;
            padding: 0;
            margin: 14px 0 18px 0;
            overflow: visible;
        }}
        .nav-primary-grid {{
            display: grid;
            grid-template-columns: repeat(5, minmax(0, 1fr));
            width: 100%;
            box-sizing: border-box;
            gap: 12px;
        }}
        @media (max-width: 1080px) {{
            .nav-primary-grid {{
                grid-template-columns: repeat(6, minmax(0, 1fr));
                gap: 9px;
            }}
            .nav-primary-grid .nav-big-btn {{ grid-column: span 2; }}
            .nav-primary-grid .nav-big-btn:nth-child(n+4) {{ grid-column: span 3; }}
        }}
        .nav-big-btn {{
            width: 100%;
            box-sizing: border-box;
            display: flex;
            flex-direction: column;
            align-items: flex-start;
            justify-content: space-between;
            gap: 6px;
            padding: 15px 18px;
            border-radius: 14px;
            overflow: hidden;
            background: linear-gradient(180deg, #131c2e 0%, #0f172a 100%);
            border: 1.5px solid rgba(148, 163, 184, 0.22);
            color: #e2e8f0;
            cursor: pointer;
            text-align: left;
            transition: all 0.16s ease;
            box-shadow: 0 4px 14px rgba(0, 0, 0, 0.25);
        }}
        .nav-big-btn:hover {{
            transform: translateY(-2px);
            border-color: rgba(148, 163, 184, 0.5);
            background: linear-gradient(180deg, #18243b 0%, #111c32 100%);
        }}
        .nav-big-top {{
            width: 100%;
            display: flex;
            align-items: center;
            justify-content: space-between;
            gap: 8px;
        }}
        .nav-big-title {{
            font-size: 1.08rem;
            font-weight: 900;
            color: #f8fafc;
            letter-spacing: -0.02em;
        }}
        .nav-big-sub {{
            font-size: 0.78rem;
            font-weight: 600;
            color: #94a3b8;
        }}
        .nav-big-cnt {{
            padding: 3px 9px;
            border-radius: 999px;
            font-size: 0.76rem;
            font-weight: 800;
            background: rgba(255, 255, 255, 0.1);
            color: #f1f5f9;
            font-variant-numeric: tabular-nums;
            white-space: nowrap;
        }}
        .nav-big-btn.tone-amber {{ border-top: 3px solid #f59e0b; }}
        .nav-big-btn.tone-purple {{ border-top: 3px solid #a855f7; }}
        .nav-big-btn.tone-pink {{ border-top: 3px solid #f472a1; }}
        .nav-big-btn.active.tone-pink {{
            background: linear-gradient(135deg, #702544, #271931);
            border-color: #f472a1;
        }}
        .nav-big-btn.tone-cyan {{ border-top: 3px solid #06b6d4; }}
        .nav-big-btn.tone-emerald {{ border-top: 3px solid #10b981; }}
        .nav-big-btn.active.tone-amber {{
            background: linear-gradient(135deg, rgba(245, 158, 11, 0.24), rgba(15, 23, 42, 0.95));
            border-color: #f59e0b;
            box-shadow: 0 0 0 1px rgba(245, 158, 11, 0.35), 0 8px 22px rgba(245, 158, 11, 0.18);
        }}
        .nav-big-btn.active.tone-purple {{
            background: linear-gradient(135deg, rgba(168, 85, 247, 0.24), rgba(15, 23, 42, 0.95));
            border-color: #a855f7;
            box-shadow: 0 0 0 1px rgba(168, 85, 247, 0.35), 0 8px 22px rgba(168, 85, 247, 0.18);
        }}
        .nav-big-btn.active.tone-cyan {{
            background: linear-gradient(135deg, rgba(6, 182, 212, 0.24), rgba(15, 23, 42, 0.95));
            border-color: #06b6d4;
            box-shadow: 0 0 0 1px rgba(6, 182, 212, 0.35), 0 8px 22px rgba(6, 182, 212, 0.18);
        }}
        .nav-big-btn.active.tone-emerald {{
            background: linear-gradient(135deg, rgba(16, 185, 129, 0.24), rgba(15, 23, 42, 0.95));
            border-color: #10b981;
            box-shadow: 0 0 0 1px rgba(16, 185, 129, 0.35), 0 8px 22px rgba(16, 185, 129, 0.18);
        }}
        .nav-big-btn.active .nav-big-sub {{ color: #e2e8f0; }}
        .nav-big-btn.active .nav-big-cnt {{ background: rgba(255, 255, 255, 0.22); color: #ffffff; }}
        .nav-secondary-row {{
            display: grid;
            grid-template-columns: repeat(9, minmax(0, 1fr));
            width: 100%;
            box-sizing: border-box;
            gap: 8px;
            padding: 8px;
            border-radius: 12px;
            background: rgba(15, 23, 42, 0.72);
            border: 1px solid rgba(148, 163, 184, 0.14);
        }}
        @media (max-width: 1080px) {{
            .nav-secondary-row {{
                grid-template-columns: repeat(3, minmax(0, 1fr));
            }}
        }}
        .nav-sub-btn {{
            width: 100%;
            box-sizing: border-box;
            padding: 10px 10px;
            border-radius: 9px;
            font-size: 0.88rem;
            font-weight: 700;
            color: #cbd5e1;
            background: rgba(30, 41, 59, 0.55);
            border: 1px solid rgba(148, 163, 184, 0.16);
            cursor: pointer;
            transition: all 0.15s ease;
            text-align: center;
            white-space: nowrap;
        }}
        .nav-sub-btn:hover {{
            background: rgba(51, 65, 85, 0.75);
            color: #ffffff;
            border-color: rgba(148, 163, 184, 0.38);
        }}
        .nav-sub-btn.active {{
            background: linear-gradient(135deg, #2563eb, #4f46e5);
            border-color: #60a5fa;
            color: #ffffff;
            box-shadow: 0 4px 14px rgba(37, 99, 235, 0.35);
        }}
        .nav-cnt {{
            display: inline-block;
            margin-left: 6px;
            padding: 1px 7px;
            font-size: 0.74rem;
            font-weight: 800;
            border-radius: 999px;
            background: rgba(255, 255, 255, 0.14);
            color: #e2e8f0;
            font-variant-numeric: tabular-nums;
        }}
        .nav-sub-btn.active .nav-cnt {{
            background: rgba(255, 255, 255, 0.25);
            color: #ffffff;
        }}
        .risk-banner-card {{
            padding: 14px 18px;
            margin-bottom: 12px;
            border-radius: 14px;
            border: 1px solid rgba(148, 163, 184, 0.16);
        }}
        .macro-accordion {{
            margin-bottom: 14px;
            border-radius: 14px;
        }}
        .rec-card {{
            background: linear-gradient(180deg, rgba(17, 25, 42, 0.98), rgba(11, 17, 30, 0.99));
            border: 1px solid rgba(148, 163, 184, 0.18);
            border-radius: 16px;
            padding: 16px 18px;
            justify-content: flex-start;
            box-shadow: 0 8px 26px rgba(0, 0, 0, 0.32);
        }}
        .rec-card-top {{
            margin-bottom: 8px;
        }}
        .rec-price-row {{
            margin-bottom: 10px;
            padding-bottom: 8px;
        }}
        .rec-card.theme-closing {{ border-top: 4px solid #f59e0b; }}
        .rec-card.theme-swing, .rec-card.theme-pullback {{ border-top: 4px solid #a855f7; }}
        .rec-card.theme-breakout {{ border-top: 4px solid #ef4444; }}
        .rec-card.theme-condition {{ border-top: 4px solid #06b6d4; }}
        .rec-card:hover {{
            border-color: rgba(96, 165, 250, 0.45);
        }}
        .rec-stock-title a {{
            font-size: 1.32rem !important;
            font-weight: 900 !important;
            letter-spacing: -0.02em;
        }}
        .rec-score-badge {{
            font-size: 0.94rem !important;
            font-weight: 900 !important;
            padding: 6px 13px !important;
            border-radius: 10px !important;
        }}
        .rec-price {{
            font-size: 1.58rem !important;
            font-weight: 900 !important;
            color: #ffffff !important;
        }}
        .rec-change-box {{
            font-size: 1.02rem !important;
            font-weight: 800 !important;
        }}
        .rec-target-box {{
            gap: 8px !important;
            padding: 8px !important;
            margin: 0 0 10px 0 !important;
        }}
        .target-col {{
            padding: 8px 8px !important;
            border-radius: 10px !important;
            background: rgba(15, 23, 42, 0.78) !important;
            border: 1px solid rgba(148, 163, 184, 0.14) !important;
        }}
        .target-col .t-label {{
            font-size: 0.76rem !important;
            font-weight: 700 !important;
            margin-bottom: 4px !important;
        }}
        .target-col .t-val {{
            font-size: 1.12rem !important;
            font-weight: 900 !important;
        }}
        .rec-tags-row {{
            margin-top: 0;
            margin-bottom: 10px;
            gap: 6px;
        }}
        .rec-tag {{
            font-size: 0.78rem !important;
            padding: 3px 9px !important;
        }}
        .rec-cat-card {{
            margin-top: 0;
            margin-bottom: 10px;
            padding: 10px 12px;
            border-radius: 10px;
            background: rgba(15, 23, 42, 0.72);
            border: 1px solid rgba(148, 163, 184, 0.14);
        }}
        .rec-details-toggle {{
            margin-top: auto;
            border: 1px solid rgba(148, 163, 184, 0.18);
            border-radius: 10px;
            background: rgba(15, 23, 42, 0.5);
            overflow: hidden;
        }}
        .rec-details-summary {{
            list-style: none;
            cursor: pointer;
            padding: 10px 14px;
            font-size: 0.84rem;
            font-weight: 700;
            color: #cbd5e1;
            display: flex;
            justify-content: space-between;
            align-items: center;
            user-select: none;
            transition: color 0.15s ease, background 0.15s ease;
        }}
        .rec-details-summary::-webkit-details-marker {{ display: none; }}
        .rec-details-summary:hover {{
            color: #ffffff;
            background: rgba(148, 163, 184, 0.1);
        }}
        .rec-details-toggle[open] .rec-details-chevron {{
            transform: rotate(180deg);
        }}
        .rec-details-chevron {{
            transition: transform 0.18s ease;
            font-size: 0.9rem;
        }}
        .rec-details-toggle .rec-desc-box {{
            margin: 0;
            border: none;
            border-top: 1px solid rgba(148, 163, 184, 0.12);
            border-radius: 0;
            background: transparent;
            padding: 14px;
        }}
        .rec-details-toggle .rec-bottom-action {{
            padding: 0 14px 14px 14px;
            margin-top: 4px;
        }}
        .guide-accordion {{
            margin-top: 20px;
            margin-bottom: 18px;
            border-radius: 14px;
            overflow: hidden;
            transition: border-color 0.18s ease, box-shadow 0.18s ease;
        }}
        .guide-accordion:hover {{
            border-color: rgba(56, 189, 248, 0.45);
        }}
        .guide-accordion > summary.cat-header {{
            list-style: none;
            display: flex;
            align-items: center;
            justify-content: space-between;
            flex-wrap: wrap;
            gap: 12px;
            padding: 14px 18px;
            cursor: pointer;
            user-select: none;
            background: linear-gradient(135deg, rgba(15, 23, 42, 0.88), rgba(30, 41, 59, 0.55));
            transition: background 0.16s ease;
        }}
        .guide-accordion > summary.cat-header::-webkit-details-marker {{
            display: none;
        }}
        .guide-accordion > summary.cat-header:hover {{
            background: linear-gradient(135deg, rgba(30, 41, 59, 0.92), rgba(37, 99, 235, 0.18));
        }}
        .guide-accordion[open] > summary.cat-header {{
            border-bottom: 1px solid rgba(148, 163, 184, 0.18);
        }}
        .guide-accordion .cat-header-left {{
            display: flex;
            flex-direction: column;
            gap: 3px;
            min-width: 0;
        }}
        .guide-accordion .cat-title {{
            font-size: 1.0rem;
            font-weight: 800;
            color: #f8fafc;
            letter-spacing: -0.01em;
        }}
        .guide-accordion .cat-sub {{
            font-size: 0.8rem;
            color: #94a3b8;
        }}
        .guide-accordion .cat-header-right {{
            display: flex;
            align-items: center;
            gap: 8px;
            flex-shrink: 0;
        }}
        .guide-accordion .cat-toggle-pill {{
            display: inline-flex;
            align-items: center;
            gap: 5px;
            padding: 5px 12px;
            border-radius: 999px;
            font-size: 0.78rem;
            font-weight: 700;
            color: #e2e8f0;
            background: rgba(51, 65, 85, 0.75);
            border: 1px solid rgba(148, 163, 184, 0.28);
            transition: all 0.16s ease;
        }}
        .guide-accordion > summary.cat-header:hover .cat-toggle-pill {{
            background: rgba(37, 99, 235, 0.35);
            border-color: rgba(96, 165, 250, 0.55);
            color: #ffffff;
        }}
        .guide-accordion .cat-chevron {{
            display: inline-block;
            transition: transform 0.2s ease;
        }}
        .guide-accordion[open] .cat-chevron {{
            transform: rotate(180deg);
        }}
        .guide-accordion .cat-toggle-close {{ display: none; }}
        .guide-accordion[open] .cat-toggle-open {{ display: none; }}
        .guide-accordion[open] .cat-toggle-close {{ display: inline; }}
        body.light-theme .guide-accordion > summary.cat-header {{
            background: linear-gradient(135deg, #ffffff, #f1f5f9);
        }}
        body.light-theme .guide-accordion .cat-title {{ color: #0f172a; }}
        body.light-theme .guide-accordion .cat-sub {{ color: #475569; }}
        body.light-theme .guide-accordion .cat-toggle-pill {{
            background: #e2e8f0;
            color: #1e293b;
            border-color: #cbd5e1;
        }}
        .guide-accordion-body {{
            padding: 14px 16px 16px 16px;
        }}
        body.light-theme {{
            background-color: #f1f5f9;
        }}
        body.light-theme .nav-big-btn {{
            background: #ffffff;
            border-color: #cbd5e1;
            color: #0f172a;
            box-shadow: 0 4px 12px rgba(15, 23, 42, 0.06);
        }}
        body.light-theme .nav-big-title {{ color: #0f172a; }}
        body.light-theme .nav-big-sub {{ color: #475569; }}
        body.light-theme .nav-big-cnt {{ background: #e2e8f0; color: #1e293b; }}
        body.light-theme .nav-secondary-row {{
            background: #ffffff;
            border-color: #cbd5e1;
        }}
        body.light-theme .nav-sub-btn {{
            background: #f8fafc;
            border-color: #cbd5e1;
            color: #334155;
        }}
        body.light-theme .nav-sub-btn.active {{
            background: #2563eb;
            color: #ffffff;
            border-color: #2563eb;
        }}
        body.light-theme .rec-card {{
            background: #ffffff;
            border-color: #cbd5e1;
            box-shadow: 0 4px 14px rgba(15, 23, 42, 0.07);
        }}
        body.light-theme .rec-price {{ color: #0f172a !important; }}
        body.light-theme .target-col {{
            background: #f8fafc !important;
            border-color: #e2e8f0 !important;
        }}
        body.light-theme .rec-details-toggle {{
            background: #f8fafc;
            border-color: #cbd5e1;
        }}
        body.light-theme .rec-details-summary {{
            color: #334155;
        }}
        body.light-theme .rec-cat-card {{
            background: #f8fafc;
            border-color: #e2e8f0;
        }}
        /* === 📱 모바일(≤640px) 전용 앱 UX (PC >640px 및 봇 파싱 100% 무영향) === */
        .mobile-bottom-nav {{
            display: none;
        }}
        @media (max-width: 640px) {{
            body {{
                padding-bottom: 84px !important;
            }}
            .container, .main-wrap {{
                padding-left: 10px !important;
                padding-right: 10px !important;
            }}
            /* 모바일에서 아키텍처 & 일별손익 캘린더 & 클라우드 갱신 숨김 */
            [data-track="arch"], [data-track="pnl_cal"],
            #rec-arch-container, #rec-pnl-cal-container,
            #cloud-modal-btn, #cloud-modal {{
                display: none !important;
            }}
            /* 종가·스윙·분홍봉은 같은 줄에 두고 조건식은 하단에서 연다. */
            .nav-primary-grid [data-track="condition"], .criteria-card {{
                display: none !important;
            }}
            .nav-primary-grid {{ gap: 5px; }}
            .nav-primary-grid .nav-big-btn {{ padding: 9px 1px; border-radius: 11px; }}
            .nav-primary-grid .nav-big-top {{ flex-direction: column; gap: 5px; }}
            .nav-primary-grid .nav-big-title {{ font-size: clamp(11px, 3.4vw, 15px); white-space: nowrap; }}
            .nav-primary-grid .nav-big-cnt {{ font-size: 11px; padding: 2px 6px; }}
            .nav-primary-grid .nav-big-sub {{ display: none; }}
            .top-sticky-nav {{
                margin: 6px 0 10px 0 !important;
            }}
            /* 보조 메뉴 8개를 두 줄로 정렬한다. */
            .nav-secondary-row {{
                display: grid !important;
                grid-template-columns: repeat(4, minmax(0, 1fr)) !important;
                gap: 6px !important;
                padding: 6px !important;
                width: 100% !important;
                box-sizing: border-box !important;
            }}
            .nav-sub-btn .nav-cnt {{
                display: none;
            }}
            .nav-sub-btn {{
                width: 100% !important;
                min-width: 0 !important;
                padding: 7px 0 !important;
                font-size: 0.66rem !important;
                letter-spacing: -0.5px !important;
                border-radius: 10px !important;
                white-space: nowrap !important;
                overflow: hidden !important;
                text-overflow: ellipsis !important;
                text-align: center !important;
            }}
            /* 헤더: 1단 5등분 글로벌 퀵 + 2단 꽉찬 '오늘 돈 몰리는 곳' + 3단 3열 툴바 */
            header {{
                padding: 8px 0 6px !important;
                gap: 7px !important;
                margin-bottom: 6px !important;
                flex-direction: column !important;
                align-items: stretch !important;
            }}
            .logo-area {{
                width: 100% !important;
            }}
            header h1 {{
                font-size: 1.08rem !important;
                line-height: 1.25 !important;
            }}
            .quick-etf-bar {{
                display: grid !important;
                grid-template-columns: repeat(5, minmax(0, 1fr)) !important;
                gap: 5px !important;
                width: 100% !important;
                margin-top: 6px !important;
                padding-bottom: 0 !important;
            }}
            .quick-etf-bar .quick-label {{
                display: none !important;
            }}
            .quick-etf-bar .quick-tag {{
                width: 100% !important;
                box-sizing: border-box !important;
                text-align: center !important;
                white-space: nowrap !important;
                font-size: 0.69rem !important;
                padding: 5px 2px !important;
            }}
            .quick-etf-bar .quick-tag:last-child {{
                grid-column: 1 / -1 !important;
                padding: 6px 8px !important;
                font-size: 0.73rem !important;
            }}
            .header-right-controls {{
                display: grid !important;
                grid-template-columns: 1fr 1fr auto !important;
                gap: 6px !important;
                width: 100% !important;
                align-items: center !important;
            }}
            .header-right-controls .toolbar-btn {{
                width: 100% !important;
                justify-content: center !important;
                box-sizing: border-box !important;
                padding: 6px 6px !important;
                font-size: 0.71rem !important;
                white-space: nowrap !important;
            }}
            .header-right-controls .time-badge {{
                margin-left: 0 !important;
                padding: 5px 8px !important;
                font-size: 0.67rem !important;
                white-space: nowrap !important;
                text-align: center !important;
            }}
            /* AI 시장 안전점수 배너 1줄 슬림화 (220px -> 54px) */
            .risk-banner-card {{
                padding: 10px 12px !important;
                margin-bottom: 8px !important;
                flex-direction: row !important;
                align-items: center !important;
                justify-content: space-between !important;
                gap: 8px !important;
            }}
            .risk-desc-text, .risk-quick-refresh-btn {{
                display: none !important;
            }}
            .risk-icon-pill {{
                font-size: 0.78rem !important;
            }}
            .risk-status-badge {{
                font-size: 0.7rem !important;
                padding: 2px 7px !important;
            }}
            .risk-right {{
                min-width: auto !important;
                flex-shrink: 0 !important;
            }}
            .macro-accordion {{
                margin-bottom: 8px !important;
            }}
            .macro-accordion > summary {{
                display: flex !important;
                justify-content: space-between !important;
                align-items: center !important;
                padding: 9px 11px !important;
                font-size: 0.72rem !important;
                gap: 8px !important;
                line-height: 1.3 !important;
            }}
            .macro-accordion > summary > span:first-child {{
                min-width: 0 !important;
                overflow: hidden !important;
                text-overflow: ellipsis !important;
                white-space: nowrap !important;
            }}
            .macro-accordion > summary .acc-hint {{
                white-space: nowrap !important;
                flex-shrink: 0 !important;
                font-size: 0.68rem !important;
            }}
            /* 추천 종목 카드 컴팩트 & 줄바꿈 최소화 */
            .rec-card {{
                padding: 12px 11px !important;
                border-radius: 14px !important;
                gap: 8px !important;
            }}
            .rec-stock-title {{
                font-size: 1.02rem !important;
            }}
            .rec-price {{
                font-size: 1.02rem !important;
            }}
            .rec-score-badge {{
                font-size: 0.74rem !important;
                padding: 3px 8px !important;
            }}
            .rec-marcap-badge, .rec-sector-badge {{
                font-size: 0.68rem !important;
                padding: 2px 6px !important;
            }}
            .rec-target-box, .rec-target-box.four-col {{
                grid-template-columns: repeat(2, minmax(0, 1fr)) !important;
                gap: 6px !important;
            }}
            .target-col {{
                padding: 6px 8px !important;
            }}
            .t-label {{
                font-size: 0.68rem !important;
            }}
            .t-val {{
                font-size: 0.88rem !important;
            }}
            .rec-sr-box, .rec-cat-card, .rec-desc-box {{
                padding: 8px 10px !important;
                font-size: 0.76rem !important;
                line-height: 1.45 !important;
            }}
            .cat-body-snippet {{
                display: -webkit-box !important;
                -webkit-line-clamp: 2;
                -webkit-box-orient: vertical;
                overflow: hidden;
            }}
            .sr-pill {{
                font-size: 0.7rem !important;
                padding: 2px 6px !important;
            }}
            .rec-strategy-banner {{
                padding: 8px 11px !important;
                font-size: 0.76rem !important;
                margin-bottom: 8px !important;
            }}
            /* 스마트폰 하단 메뉴 가운데에 분홍봉 배치 */
            .mobile-bottom-nav {{
                display: grid !important;
                grid-template-columns: repeat(5, minmax(0, 1fr)) !important;
                position: fixed;
                left: 0;
                right: 0;
                bottom: 0;
                height: calc(66px + env(safe-area-inset-bottom, 0px));
                box-sizing: border-box !important;
                z-index: 9999;
                background: rgba(9, 14, 26, 0.97);
                backdrop-filter: blur(14px);
                -webkit-backdrop-filter: blur(14px);
                border-top: 1px solid rgba(148, 163, 184, 0.25);
                align-items: center;
                gap: 6px;
                padding: 6px 10px calc(6px + env(safe-area-inset-bottom, 0px));
                box-shadow: 0 -8px 26px rgba(0, 0, 0, 0.55);
            }}
            .mobile-bottom-nav .mob-tab-btn {{
                width: 100% !important;
                height: 48px !important;
                box-sizing: border-box !important;
                margin: 0 !important;
                display: flex;
                flex-direction: column;
                align-items: center;
                justify-content: center;
                gap: 2px;
                background: rgba(30, 41, 59, 0.82) !important;
                border: 1px solid rgba(148, 163, 184, 0.26) !important;
                border-radius: 12px !important;
                box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.06), 0 2px 6px rgba(0, 0, 0, 0.28) !important;
                color: #cbd5e1;
                font-size: 0.71rem;
                font-weight: 700;
                padding: 4px 2px !important;
                cursor: pointer;
                transition: transform 0.12s ease, background 0.15s ease, border-color 0.15s ease;
            }}
            .mobile-bottom-nav .mob-tab-btn:active {{
                transform: scale(0.96);
            }}
            .mobile-bottom-nav .mob-tab-btn .mob-ico {{
                font-size: 1.12rem;
                line-height: 1.1;
            }}
            .mobile-bottom-nav .mob-tab-btn.active {{
                background: linear-gradient(135deg, rgba(245, 158, 11, 0.26), rgba(217, 119, 6, 0.16)) !important;
                border-color: rgba(251, 191, 36, 0.72) !important;
                color: #fbbf24 !important;
                font-weight: 900;
                box-shadow: 0 0 12px rgba(245, 158, 11, 0.22), inset 0 1px 0 rgba(253, 224, 71, 0.25) !important;
            }}
            body.light-theme .mobile-bottom-nav {{
                background: rgba(248, 250, 252, 0.97);
                border-top-color: rgba(15, 23, 42, 0.14);
            }}
            body.light-theme .mobile-bottom-nav .mob-tab-btn {{
                background: #ffffff !important;
                border-color: rgba(15, 23, 42, 0.14) !important;
                box-shadow: 0 1px 4px rgba(15, 23, 42, 0.08) !important;
                color: #475569;
            }}
            body.light-theme .mobile-bottom-nav .mob-tab-btn.active {{
                background: linear-gradient(135deg, rgba(254, 243, 199, 0.95), rgba(253, 230, 138, 0.7)) !important;
                border-color: rgba(217, 119, 6, 0.65) !important;
                color: #b45309 !important;
            }}
        }}
        /* 412px급 폰(갤럭시 S26 울트라) 추천 카드 요약 우선 배치 */
        @media (max-width: 480px) {{
            .header-right-controls {{
                grid-template-columns: 1fr 1fr !important;
            }}
            .header-right-controls .time-badge {{
                grid-column: 1 / -1;
            }}
            .rec-card-top {{
                align-items: flex-start !important;
                gap: 8px;
            }}
            .rec-stock-title {{
                min-width: 0;
                flex: 1 1 auto;
            }}
            .rec-score-badge {{
                white-space: nowrap;
                flex-shrink: 0;
            }}
            .rec-market-badge, .rec-marcap-badge, .rec-sector-badge {{
                display: inline-block;
                white-space: nowrap;
                margin-top: 3px;
            }}
            .rec-price-row {{
                flex-wrap: wrap;
                row-gap: 2px;
            }}
            .rec-price-row > div:first-child {{
                white-space: nowrap;
            }}
            .rec-change-box {{
                flex-basis: 100%;
                font-size: 0.8rem !important;
                line-height: 1.35;
            }}
            .rec-target-box:not(.four-col) {{
                grid-template-columns: repeat(3, minmax(0, 1fr)) !important;
                gap: 4px !important;
            }}
            .rec-target-box:not(.four-col) .target-col {{
                padding: 6px 3px !important;
            }}
            .rec-target-box:not(.four-col) .t-label {{
                font-size: 0.6rem !important;
                white-space: nowrap;
            }}
            .rec-target-box:not(.four-col) .t-val {{
                font-size: 0.8rem !important;
                white-space: nowrap;
            }}
            .rec-tags-row {{
                flex-wrap: nowrap !important;
                overflow-x: auto;
                scrollbar-width: none;
                -webkit-overflow-scrolling: touch;
            }}
            .rec-tags-row::-webkit-scrollbar {{ display: none; }}
            .rec-tag {{
                flex-shrink: 0;
                white-space: nowrap;
            }}
        }}
        {pink_css}
        {live_css}
    </style>
</head>
<body>
    <div id="offline-banner" style="display:none; position:sticky; top:0; z-index:9999; background:#facc15; color:#1f2937; font-weight:700; font-size:0.9rem; text-align:center; padding:8px 12px; cursor:pointer;">⚠️ 인터넷 연결 안 됨 · 저장된 화면입니다 (기준 {now_str}) — 최신 정보가 아닐 수 있어요</div>
    <header>
        <div class="logo-area">
            <h1>🧭 비니stock 트레이딩 대시보드</h1>
            <div class="quick-etf-bar">
                <span class="quick-label">⚡ 글로벌 퀵:</span>
                <a href="https://m.stock.naver.com/worldstock/index/.IXIC" target="_blank" rel="noopener noreferrer" class="quick-tag">나스닥</a>
                <a href="https://m.stock.naver.com/worldstock/etf/QQQ" target="_blank" rel="noopener noreferrer" class="quick-tag">QQQ</a>
                <a href="https://m.stock.naver.com/worldstock/etf/SPY" target="_blank" rel="noopener noreferrer" class="quick-tag">SPY</a>
                <a href="https://m.stock.naver.com/worldstock/etf/SOXX" target="_blank" rel="noopener noreferrer" class="quick-tag">SOXX</a>
                <a href="https://m.stock.naver.com/worldstock/stock/NVDA.O/total" target="_blank" rel="noopener noreferrer" class="quick-tag">NVDA</a>
                <a href="javascript:void(0)" onclick="switchRecTrack('flow', document.querySelector('.rec-tab.tab-rose')); document.getElementById('rec-flow-container').scrollIntoView({{behavior: 'smooth'}});" class="quick-tag" style="background: rgba(244,63,94,0.22); color: #fb7185; border-color: rgba(244,63,94,0.45); font-weight: 700;">💸 오늘 돈 몰리는 곳</a>
            </div>
        </div>
        <div class="header-right-controls">
            <button id="refresh-now-btn" class="toolbar-btn refresh-btn" onclick="refreshDashboardNow()" title="최신 데이터 실시간 새로고침 (캐시 우회)">
                🔄 <span id="refresh-btn-text">실시간 새로고침</span>
            </button>
            <button id="cloud-modal-btn" class="toolbar-btn cloud-btn" onclick="openCloudModal()" title="관리자 전용 (비밀번호 잠금) — 깃허브 클라우드 즉시 재분석 실행">
                🔒 <span>클라우드 갱신</span>
            </button>
            <button id="theme-toggle-btn" class="toolbar-btn" onclick="toggleTheme()" title="다크/라이트 테마 변경">
                🌓 <span id="theme-btn-text">라이트모드</span>
            </button>
            <div class="time-badge">
                <span class="live-dot"></span>정기판 {now_str}
            </div>
        </div>
    </header>
    <div id="live-board" class="lv" data-build="{build_stamp}">
        <div class="lv-line"><strong>10분 시황</strong><span id="live-status" role="status">07:00~20:00 · 확인 중</span></div>
        <div id="live-market"></div>
    </div>
    {today_box_html}

    <!-- 🔝 메인 내비게이션: 핵심 5개 + 보조 9개 -->
    <nav class="top-sticky-nav" aria-label="메인 빠른 탭">
        <div class="nav-primary-grid">
            <button class="top-nav-pill nav-big-btn tone-amber active" data-track="closing" onclick="switchRecTrack('closing', this, true)">
                <div class="nav-big-top">
                    <span class="nav-big-title">🎯 종가베팅</span>
                    <span class="nav-big-cnt">{len(closing_picks)}종목</span>
                </div>
                <span class="nav-big-sub">15:20 오버나잇 · 익일 시초가 청산</span>
            </button>
            <button class="top-nav-pill nav-big-btn tone-purple" data-track="swing" onclick="switchRecTrack('swing', this, true)">
                <div class="nav-big-top">
                    <span class="nav-big-title">🌊 스윙추천</span>
                    <span class="nav-big-cnt">{len(swing_picks)}종목</span>
                </div>
                <span class="nav-big-sub">2~5일 추세 · +3% 본절 · +6% 1차</span>
            </button>
            <button type="button" class="top-nav-pill nav-big-btn tone-pink" data-track="pink" onclick="switchRecTrack('pink', this, true)">
                <div class="nav-big-top">
                    <span class="nav-big-title">🌸 분홍봉</span>
                    <span class="nav-big-cnt">{pink_badge}</span>
                </div>
                <span class="nav-big-sub">V5 점수 · 제외 사유 · 테마 순위</span>
            </button>
            <button class="top-nav-pill nav-big-btn tone-cyan" data-track="condition" onclick="switchRecTrack('condition', this, true)">
                <div class="nav-big-top">
                    <span class="nav-big-title">📡 내 조건식</span>
                    <span class="nav-big-cnt">{cond_cnt}종목</span>
                </div>
                <span class="nav-big-sub">60일 1000억 · 실시간 AI 채점</span>
            </button>
            <button class="top-nav-pill nav-big-btn tone-emerald pill-pnl" data-track="pnl_cal" onclick="switchRecTrack('pnl_cal', this, true)">
                <div class="nav-big-top">
                    <span class="nav-big-title">📅 일별손익</span>
                    <span class="nav-big-cnt">캘린더</span>
                </div>
                <span class="nav-big-sub">실전 익절·손절 월간 누적 현황</span>
            </button>
        </div>
        <div class="nav-secondary-row">
            <button class="top-nav-pill nav-sub-btn" data-track="breakout" onclick="switchRecTrack('breakout', this, true)">🔥 돌파·눌림<span class="nav-cnt">{len(breakout_picks) + len(pullback_picks)}</span></button>
            <button class="top-nav-pill nav-sub-btn" data-track="history" onclick="switchRecTrack('history', this, true)">📜 종가성과</button>
            <button class="top-nav-pill nav-sub-btn" data-track="swing_history" onclick="switchRecTrack('swing_history', this, true)">📊 스윙성과</button>
            <button class="top-nav-pill nav-sub-btn" data-track="flow" onclick="switchRecTrack('flow', this, true)">💸 수급플로우</button>
            <button class="top-nav-pill nav-sub-btn" data-track="theme" onclick="switchRecTrack('theme', this, true)">🫧 테마</button>
            <button class="top-nav-pill nav-sub-btn" data-track="disclosure" onclick="switchRecTrack('disclosure', this, true)">📢 공시</button>
            <button class="top-nav-pill nav-sub-btn" data-track="calendar" onclick="switchRecTrack('calendar', this, true)">🗓️ 주요일정</button>
            <button class="top-nav-pill nav-sub-btn" data-track="playbook" onclick="switchRecTrack('playbook', this, true)">📘 매매공식</button>
            <button class="top-nav-pill nav-sub-btn" data-track="arch" onclick="switchRecTrack('arch', this, true)">🛠️ 아키텍처</button>
        </div>
    </nav>

    <!-- 실시간 클라우드 재분석 모달 -->
    <div id="cloud-modal" class="modal-overlay" style="display:none;" onclick="if(event.target===this)closeCloudModal()">
        <div class="modal-content">
            <div class="modal-header">
                <h3>⚡ 실시간 클라우드 재분석 & 배포</h3>
                <button class="modal-close" onclick="closeCloudModal()">✕</button>
            </div>
            <div class="modal-body">
                <div class="modal-desc">
                    스마트폰(길거리)이나 외부 PC에서도 버튼 하나로 깃허브 클라우드를 깨워 <b>실시간 나스닥 선물, 반도체, 환율, 수급을 즉시 재수집하고 대시보드를 새로고침</b>할 수 있습니다.
                </div>
                
                <div class="cloud-action-card">
                    <div class="cac-title">🚀 방법 1. 원클릭 깃허브 액션 즉시 실행 (가장 추천)</div>
                    <div class="cac-desc">모바일 브라우저에서 깃허브 액션 페이지로 바로 이동하여 [Run workflow] 버튼을 누릅니다. (약 1분 후 최신 웹 자동 배포)</div>
                    <a href="https://github.com/parkseungbin1/binistock/actions/workflows/deploy-web.yml" target="_blank" rel="noopener noreferrer" class="cac-btn primary">
                        ⚡ 깃허브 실행창 바로가기 (Run workflow)
                    </a>
                </div>

                <div class="cloud-action-card">
                    <div class="cac-title">🔑 방법 2. 스마트폰 원터치 직접 실행 (GitHub 토큰 1회 저장)</div>
                    <div class="cac-desc">GitHub 토큰(PAT)을 내 폰에 1회만 저장해두면, 위 페이지로 이동할 필요도 없이 이 화면에서 1초 만에 클라우드 빌드를 시작합니다.</div>
                    <div class="token-input-row">
                        <input type="password" id="gh-token-input" placeholder="ghp_... (GitHub Personal Access Token)" class="token-input">
                        <button onclick="saveAndTriggerWorkflow()" class="cac-btn green">🚀 즉시 실행</button>
                    </div>
                    <div id="token-status" class="token-status"></div>
                </div>

                <div class="cloud-schedule-box">
                    <div class="csb-title">⏰ BiniStock 실시간 자동 배포 스케줄 (텔레그램 8대 알림 100% 동기화)</div>
                    <ul>
                        <li>🌅 <b>07:00 KST</b> : 모닝 시황 브리핑 & 주간 캘린더</li>
                        <li>⚡ <b>07:35 KST</b> : NXT 개장 전 1차 시초가 매도 가이드</li>
                        <li>📑 <b>08:10 KST</b> : DART 실적 & 핵심 공시</li>
                        <li>🎯 <b>08:35 KST</b> : 정규장 개장 전 최종 시초가 매도 가이드</li>
                        <li>☀️ <b>13:00 KST</b> : 오후장 개시 시황 & 수급 중간점검</li>
                        <li>🎯 <b>14:00 KST</b> : 종가베팅 1시간 전 사전 레이더 & 리스크 점검</li>
                        <li>🔥 <b>15:10 KST</b> : 정규장 15:10 공식 종가베팅 골든타임</li>
                        <li>🌙 <b>19:40 KST</b> : NXT 야간 최종 종가베팅 가이드</li>
                    </ul>
                    <div class="csb-sub">※ 텔레그램 8대 알림 발송과 동시에 웹 대시보드가 실시간으로 자동 갱신됩니다.</div>
                </div>
            </div>
        </div>
    </div>

    <!-- 0. AI 실시간 복합 시장 안전점수 배너 (높을수록 강세·안전 · 봇 파싱용 원본 risk-score-num 숨김 보존) -->
    <div class="risk-banner-card {risk_badge_class}">
        <div class="risk-left">
            <div class="risk-title-row">
                <span class="risk-icon-pill">🛡️ 정기판 시장 안전점수 (높을수록 좋음)</span>
                <span class="risk-status-badge">{risk_grade}</span>
                <button class="risk-quick-refresh-btn" onclick="refreshDashboardNow()" title="실시간 최신 데이터 동기화">🔄 새로고침</button>
            </div>
            <div class="risk-desc-text">{risk_desc}</div>
        </div>
        <div class="risk-right">
            <div class="risk-score-display">
                <span class="risk-score-num" style="display:none;">{ai_risk_score}</span>
                <span class="market-health-num" style="color: {risk_color};">{market_health_score}</span>
                <span class="risk-score-unit">/ 100점</span>
            </div>
            <div class="risk-meter-bar-container">
                <div class="risk-meter-bar-fill" style="width: {market_health_score}%; background: {risk_color};"></div>
            </div>
        </div>
    </div>

    <!-- 1. 핵심 지표 그리드 (상세 시황·시드 계산기 기본 접기 ➔ 첫 화면에서 종목·탭 즉시 노출) -->
    <details class="macro-accordion">
        <summary>
            <span>📊 글로벌 핵심 지표 · 하프 켈리 시드 계산기 (시장 안전점수 {market_health_score}점)</span>
            <span class="acc-hint">▼ 클릭해서 펼치기</span>
        </summary>
        <div class="macro-accordion-body">
    <div class="grid-indicators">
        <div class="metric-card">
            <div class="metric-top-row">
                <span class="metric-label">🇺🇸 E-mini 나스닥100 선물</span>
                {fut_impact_badge}
            </div>
            <div class="metric-main-row">
                <div class="metric-value">{fut_display}</div>
                <a href="https://kr.tradingview.com/symbols/CME_MINI-NQ1!/" target="_blank" rel="noopener noreferrer" class="live-quote-link" title="트레이딩뷰 실시간 CME 나스닥100 선물 틱 차트 및 호가 보기">🔴 실시간 호가 ↗</a>
            </div>
            <div class="metric-sub">{fut_badge} (CME 실시간 수집)</div>
            <div class="metric-desc">
                <div class="metric-desc-title">💡 시장 영향 & 실전 의미</div>
                <div class="metric-desc-text">{fut_impact_desc}</div>
            </div>
        </div>

        <div class="metric-card">
            <div class="metric-top-row">
                <span class="metric-label">💻 필라델피아 반도체</span>
                {sox_impact_badge}
            </div>
            <div class="metric-main-row">
                <div class="metric-value">{sox_display}</div>
                <a href="https://m.stock.naver.com/worldstock/index/.SOX" target="_blank" rel="noopener noreferrer" class="live-quote-link" title="네이버 증권 실시간 반도체 지수 보기">🔴 실시간 ↗</a>
            </div>
            <div class="metric-sub">{sox_badge}</div>
            <div class="metric-desc">
                <div class="metric-desc-title">💡 시장 영향 & 실전 의미</div>
                <div class="metric-desc-text">{sox_impact_desc}</div>
            </div>
        </div>

        <div class="metric-card">
            <div class="metric-top-row">
                <span class="metric-label">🇰🇷 코스피 & 수급</span>
                {kp_impact_badge}
            </div>
            <div class="metric-main-row">
                <div class="metric-value">{kp_display}</div>
            </div>
            <div class="metric-sub">{kp_badge} | 외인 {kp_for}억 · 기관 {kp_inst}억 (윗꼬리 {kp_pb:.2f}%p)</div>
            <div class="metric-desc">
                <div class="metric-desc-title">💡 시장 영향 & 실전 의미</div>
                <div class="metric-desc-text">{kp_impact_desc}</div>
            </div>
        </div>

        <div class="metric-card">
            <div class="metric-top-row">
                <span class="metric-label">🇰🇷 코스닥 & 수급</span>
                {kd_impact_badge}
            </div>
            <div class="metric-main-row">
                <div class="metric-value">{kd_display}</div>
            </div>
            <div class="metric-sub">{kd_badge} | 외인 {kd_for}억 · 기관 {kd_inst}억 (상승종목 {breadth_val:.0f}%)</div>
            <div class="metric-desc">
                <div class="metric-desc-title">💡 시장 영향 & 실전 의미</div>
                <div class="metric-desc-text">{kd_impact_desc}</div>
            </div>
        </div>

        <div class="metric-card">
            <div class="metric-top-row">
                <span class="metric-label">💱 원/달러 환율</span>
                {fx_impact_badge}
            </div>
            <div class="metric-main-row">
                <div class="metric-value">{fx_display}</div>
                <a href="https://m.stock.naver.com/marketindex/exchange/FX_USDKRW" target="_blank" rel="noopener noreferrer" class="live-quote-link" title="네이버 증권 실시간 환율 보기">🔴 실시간 ↗</a>
            </div>
            <div class="metric-sub">{fx_badge}</div>
            <div class="metric-desc">
                <div class="metric-desc-title">💡 시장 영향 & 실전 의미</div>
                <div class="metric-desc-text">{fx_impact_desc}</div>
            </div>
        </div>

        <div class="metric-card">
            <div class="metric-top-row">
                <span class="metric-label">🧭 CNN 공포/탐욕</span>
                {cnn_impact_badge}
            </div>
            <div class="metric-main-row">
                <div class="metric-value">{cnn_score:.0f}점</div>
            </div>
            <div class="metric-sub">{cnn_rating.upper()} (월가 투자심리)</div>
            <div class="metric-desc">
                <div class="metric-desc-title">💡 시장 영향 & 실전 의미</div>
                <div class="metric-desc-text">{cnn_impact_desc}</div>
            </div>
        </div>

        <div class="metric-card">
            <div class="metric-top-row">
                <span class="metric-label">🌪️ VIX 변동성 지수</span>
                {vix_impact_badge}
            </div>
            <div class="metric-main-row">
                <div class="metric-value">{vix_display}</div>
            </div>
            <div class="metric-sub">{vix_badge} (월가 공포)</div>
            <div class="metric-desc">
                <div class="metric-desc-title">💡 시장 영향 & 실전 의미</div>
                <div class="metric-desc-text">{vix_impact_desc}</div>
            </div>
        </div>

        <div class="metric-card">
            <div class="metric-top-row">
                <span class="metric-label">📈 미국 10년물 국채금리</span>
                {us10y_impact_badge}
            </div>
            <div class="metric-main-row">
                <div class="metric-value">{us10y_display}</div>
            </div>
            <div class="metric-sub">{us10y_badge} (글로벌 긴축)</div>
            <div class="metric-desc">
                <div class="metric-desc-title">💡 시장 영향 & 실전 의미</div>
                <div class="metric-desc-text">{us10y_impact_desc}</div>
            </div>
        </div>
    </div>

    <!-- 2. AI 실전 추천 레이더 (라씨 벤치마킹) -->
    <div class="section-title">
        <span>🎯 AI 실전 추천 레이더 (라씨 벤치마킹)</span>
    </div>
    <div style="font-size: 0.85rem; color: #9ca3af; margin-top: -8px; margin-bottom: 16px;">
        💡 코스피·코스닥 2,800개 전 종목의 수급, 거래대금, 20일선 눌림목을 분석하여 <b>[당일 종가베팅]</b>과 <b>[2~5일 스윙]</b> 최우량주를 엄선합니다.
    </div>

    <!-- 시장 안전도(Market Regime) 레짐 배너 -->
    <div class="rec-market-alert {rec_regime.get('badge_class', 'regime-neutral')}">
        <div class="regime-header">
            <span class="regime-badge">{rec_regime.get('badge', '🔵 시장 환경 분석')}</span>
            <span class="regime-advice">AI 권장 포지션: <b>{rec_regime.get('position_advice', '원칙 분할 매매')}</b></span>
        </div>
        <div class="regime-msg">{rec_regime.get('message', '')}</div>
    </div>

    <!-- [아이디어 5] 오늘의 최강 주도 섹터 TOP 3 (Sector Sympathy 레이더) -->
    <div style="background: var(--surface); border: 1px solid var(--border); border-radius: 14px; padding: 14px 18px; margin-bottom: 16px;">
        <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px; margin-bottom:10px;">
            <span style="font-size:0.92rem; font-weight:800; color:var(--text-main);">🔥 오늘의 최강 주도 섹터 TOP 3 (Sector Sympathy 동조화 레이더)</span>
            <span style="font-size:0.75rem; color:#9ca3af;">💡 단독 상승주보다 자금이 집결된 주도 섹터 1등주 공략 시 승률 극대화 (AI 추천 자동 가산점 부여)</span>
        </div>
        <div style="display:flex; gap:12px; flex-wrap:wrap;">
            {hot_sectors_html}
        </div>
    </div>

    <!-- [아이디어 9] 리스크 스코어 × 하프 켈리(Half-Kelly) 연동 실전 시드머니 & 포지션 사이징 계산기 -->
    <div style="background: linear-gradient(135deg, rgba(30, 58, 138, 0.22), rgba(17, 24, 39, 0.95)); border: 1px solid rgba(59, 130, 246, 0.35); border-left: 4px solid #3b82f6; border-radius: 14px; padding: 16px 20px; margin-bottom: 18px;">
        <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:12px; margin-bottom:12px;">
            <div>
                <div style="font-size:0.96rem; font-weight:800; color:#f9fafb; display:flex; align-items:center; gap:8px; flex-wrap:wrap;">
                    💰 AI 리스크 & 하프 켈리(Half-Kelly) 실전 시드머니 계산기
                    <span style="font-size:0.72rem; background:rgba(59,130,246,0.2); color:#60a5fa; padding:2px 8px; border-radius:999px; border:1px solid rgba(59,130,246,0.4);">전체 종목 카드 실시간 연동</span>
                    <span style="font-size:0.72rem; background:rgba(168,85,247,0.2); color:#c084fc; padding:2px 8px; border-radius:999px; border:1px solid rgba(168,85,247,0.4);">🤖 칼만 필터(Kalman) 적응형 자기보정</span>
                </div>
                <div style="font-size:0.78rem; color:#9ca3af; margin-top:2px;">
                    최근 30일 승률(<b>{kelly_win_rate}%</b>) · 칼만 추정 승률(<b>{kalman_win_rate}%</b>) · 손익비(<b>{kalman_rr}:1</b>) · 모멘텀(<b>{kalman_mom}</b>) · AI 리스크(<b>{ai_risk_score}점</b>) 결합 최적 베팅액 산출
                </div>
            </div>
            <div style="display:flex; align-items:center; gap:8px; background:rgba(0,0,0,0.35); padding:8px 12px; border-radius:10px; border:1px solid rgba(255,255,255,0.1);">
                <label for="seed-money-input" style="font-size:0.82rem; font-weight:700; color:#e5e7eb;">나의 총 운용 시드:</label>
                <input id="seed-money-input" type="number" value="1000" min="10" step="100" oninput="updateKellyCalculator()" style="width:90px; background:#0b0f19; color:#34d399; font-family:'JetBrains Mono',monospace; font-weight:800; font-size:0.95rem; border:1px solid #3b82f6; border-radius:6px; padding:4px 8px; text-align:right;">
                <span style="font-size:0.85rem; font-weight:700; color:#e5e7eb;">만원</span>
            </div>
        </div>
        <div style="display:grid; grid-template-columns:repeat(auto-fit, minmax(190px, 1fr)); gap:10px; font-size:0.82rem;">
            <div style="background:rgba(0,0,0,0.3); padding:10px 12px; border-radius:8px; border:1px solid rgba(255,255,255,0.06);">
                <div style="color:#9ca3af; font-size:0.74rem;">🎯 오늘 권장 총 투입 비중 ({recommended_invest_pct}%)</div>
                <div id="kelly-total-invest" style="font-family:'JetBrains Mono',monospace; font-size:1.05rem; font-weight:800; color:#34d399; margin-top:2px;">-</div>
                <div style="color:#9ca3af; font-size:0.68rem; margin-top:2px;">{invest_mode_note}</div>
            </div>
            <div style="background:rgba(0,0,0,0.3); padding:10px 12px; border-radius:8px; border:1px solid rgba(255,255,255,0.06);">
                <div style="color:#9ca3af; font-size:0.74rem;">🛡️ 의무 현금 보유액 ({100 - recommended_invest_pct}%)</div>
                <div id="kelly-cash-reserve" style="font-family:'JetBrains Mono',monospace; font-size:1.05rem; font-weight:800; color:#60a5fa; margin-top:2px;">-</div>
            </div>
            <div style="background:rgba(0,0,0,0.3); padding:10px 12px; border-radius:8px; border:1px solid rgba(255,255,255,0.06);">
                <div style="color:#9ca3af; font-size:0.74rem;">⚡ 1종목당 권장 매수액 (3종목 분산)</div>
                <div id="kelly-per-stock" style="font-family:'JetBrains Mono',monospace; font-size:1.05rem; font-weight:800; color:#fbbf24; margin-top:2px;">-</div>
            </div>
            <div style="background:rgba(0,0,0,0.3); padding:10px 12px; border-radius:8px; border:1px solid rgba(255,255,255,0.06);">
                <div style="color:#9ca3af; font-size:0.74rem;">🚨 1종목 손절(-2%) 시 최대 손실액</div>
                <div id="kelly-max-loss" style="font-family:'JetBrains Mono',monospace; font-size:1.05rem; font-weight:800; color:#f87171; margin-top:2px;">-</div>
            </div>
        </div>
    </div>
        </div>
    </details>

    <div id="rec-main-anchor"></div>
    <div id="rec-pink-container" class="rec-container" style="display: none;">
        <details class="pk pk-watch" id="live-pink" hidden>
            <summary><span>🌸 장중 분홍봉 · 10분 간격</span><small id="live-pink-info"></small></summary>
            <div id="live-pink-content"></div>
        </details>
        {pink_top_html}
        {pink_tab_html}
    </div>
    <!-- 시가총액 필터 바 (중복 대형 rec-nav 제거 → 상단 단일 탭바와 즉시 연결) -->
    <div class="marcap-filter-bar">
        <span class="mfilter-label">🏷️ 시가총액 필터:</span>
        <button class="mfilter-btn active" onclick="filterByMarcap('all', this)">전체보기</button>
        <button class="mfilter-btn" onclick="filterByMarcap('large', this)">대형주 (1조원+)</button>
        <button class="mfilter-btn" onclick="filterByMarcap('mid', this)">중형주 (3천억~1조)</button>
        <button class="mfilter-btn" onclick="filterByMarcap('small', this)">스몰캡 (3천억 미만)</button>
    </div>

    <!-- 1) 종가베팅 컨테이너 -->
    <div id="rec-closing-container" class="rec-container">
        <div class="rec-strategy-banner banner-orange">
            <div>
                {closing_banner_html}
            </div>
        </div>
        {closing_index_badge_html}

        <!-- 🔍 15:10 종가베팅 4대 선별 기준 설명 박스 -->
        <div class="criteria-card">
            <div class="criteria-head">
                <span>🔍 AI 15:10 종가베팅 4대 엄격 선별 기준 (당일 승률 극대화)</span>
                <span class="criteria-sub-tag">오버나잇 승률 모델</span>
            </div>
            <div class="criteria-grid">
                <div class="criteria-item">
                    <div class="ci-num">01</div>
                    <div class="ci-content">
                        <div class="ci-title">거래대금 최우선 집중 (수백억~1,000억+)</div>
                        <div class="ci-desc">시장의 메이저 자금이 쏠린 최상위 주도주만 선별 (호가창이 얇아 매도 시 손해보는 소형 거래량 종목 원천 배제)</div>
                    </div>
                </div>
                <div class="criteria-item">
                    <div class="ci-num">02</div>
                    <div class="ci-content">
                        <div class="ci-title">마감 양봉 완성도 (윗꼬리 38% 이하)</div>
                        <div class="ci-desc">15:10 장마감까지 차익실현 매물에 밀리지 않고 고가 부근을 단단하게 지켜낸 최상위 매수세 검증</div>
                    </div>
                </div>
                <div class="criteria-item">
                    <div class="ci-num">03</div>
                    <div class="ci-content">
                        <div class="ci-title">과열 없는 최적 상승률 (+3.5% ~ +10.0%)</div>
                        <div class="ci-desc">너무 적게 오르면(+3% 미만) 힘이 없고, 너무 많이 폭등하면(+10% 초과) 다음 날 아침 차익 매물(상투)을 맞기 때문에 갭상승 확률이 가장 높은 '딱 좋은 상승 구간'만 선별</div>
                    </div>
                </div>
                <div class="criteria-item">
                    <div class="ci-num">04</div>
                    <div class="ci-content">
                        <div class="ci-title">익일 아침 기계적 청산 (NXT +3% / 09:00:15)</div>
                        <div class="ci-desc">익일 08:00~08:49 NXT 프리마켓 +3% 지정가 선익절, 미체결이면 09:00:15 전량 시장가로 끝내는 오버나잇 단기 승부 원칙</div>
                    </div>
                </div>
            </div>
        </div>

        <div class="rec-grid">
            {closing_cards_html}
        </div>
    </div>

    <!-- 2) 2~5일 스윙 컨테이너 -->
    <div id="rec-swing-container" class="rec-container" style="display: none;">
        <div class="rec-strategy-banner banner-purple">
            <div>
                <b>🌊 2~5일 스윙 전략 핵심 가이드 ({swing_scan_label} 스캔)</b>: 현재 시장 환경(<b>{swing_regime_label}</b>) 연동 → <b>{swing_regime_summary}</b> (손절 -3% · 산 다음 날 하루만 -4%, 최대 5영업일 보유)
            </div>
        </div>
        {swing_dead_cross_badge_html}

        <!-- 🔍 2~5일 스윙 4대 선별 기준 설명 박스 -->
        <div class="criteria-card">
            <div class="criteria-head">
                <span>🔍 AI 2~5일 스윙 4대 엄격 선별 기준 (추세 파동 승률 모델)</span>
                <span class="criteria-sub-tag tag-purple">안정적 손익비 모델</span>
            </div>
            <div class="criteria-grid">
                <div class="criteria-item">
                    <div class="ci-num num-purple">01</div>
                    <div class="ci-content">
                        <div class="ci-title">20일선 우상향 & 5% 이내 눌림목 지지</div>
                        <div class="ci-desc">중기 추세가 살아있는 종목이 20일선 부근까지 건강하게 조정을 마치고 하방 경직성을 확보한 골든 변곡점 포착</div>
                    </div>
                </div>
                <div class="criteria-item">
                    <div class="ci-num num-purple">02</div>
                    <div class="ci-content">
                        <div class="ci-title">스마트머니 지지 & 거래량 수축</div>
                        <div class="ci-desc">주가가 조정을 받을 때는 매도세가 마르고, 반등할 때 거래대금이 재차 실리는 세력/기관 매집 패턴 확인</div>
                    </div>
                </div>
                <div class="criteria-item">
                    <div class="ci-num num-purple">03</div>
                    <div class="ci-content">
                        <div class="ci-title">시총 3천억 ~ 30조원 중대형 우량주</div>
                        <div class="ci-desc">초대형 지수주(30조 초과)의 무거운 움직임과 소형주(3천억 미만)의 급락 리스크를 피하고, 2~5일 파동 탄력이 있는 우량주만 선별</div>
                    </div>
                </div>
                <div class="criteria-item">
                    <div class="ci-num num-purple">04</div>
                    <div class="ci-content">
                        <div class="ci-title">본절 스탑 + 절반 익절 (+3% 본절 / +6% 절반 매도, 손절 -3%)</div>
                        <div class="ci-desc">+3%를 찍으면 손절선을 본절(+0.3%)로 올려 '수익 난 종목이 손실로 끝나는' 상황을 막고, +6%에서 절반을 판 뒤 나머지는 고점 대비 -8%까지 따라갑니다. 산 다음 날 하루만 손절선이 -4%입니다</div>
                    </div>
                </div>
            </div>
        </div>

        <div class="rec-grid">
            {swing_cards_html}
        </div>
        {swing_sim_card_html}
    </div>

    <!-- 3) 당일 +15% 돌파 대장주 컨테이너 -->
    <div id="rec-breakout-container" class="rec-container" style="display: none;">
        <div class="rec-strategy-banner banner-red">
            <div>
                <b>🔥 돌파 대장주 실전 매매 가이드</b>: 당일 종가에 섣불리 추격매수하지 마시고, 향후 2~5영업일간 주가가 5일선/눌림목까지 숨고르기할 때 분할 매수로 공략하는 '기준봉' 관심종목입니다.
            </div>
        </div>

        <!-- 🔍 돌파 대장주 4대 선별 기준 설명 박스 -->
        <div class="criteria-card">
            <div class="criteria-head">
                <span>🔍 AI 당일 +15% 돌파 대장주 4대 엄격 선별 기준 (기준봉 포착 모델)</span>
                <span class="criteria-sub-tag tag-red">시장 주도 대장주 모델</span>
            </div>
            <div class="criteria-grid">
                <div class="criteria-item">
                    <div class="ci-num num-red">01</div>
                    <div class="ci-content">
                        <div class="ci-title">당일 상승률 +14% 이상 장대양봉 돌파</div>
                        <div class="ci-desc">전고점 및 강력한 매물대를 시원하게 뚫어버린 당일 시장 최강 모멘텀 주도주 포착</div>
                    </div>
                </div>
                <div class="criteria-item">
                    <div class="ci-num num-red">02</div>
                    <div class="ci-content">
                        <div class="ci-title">거래대금 200억~500억+ 폭발 (메이저 수급)</div>
                        <div class="ci-desc">시장 자금이 총집결하여 소형 잡주의 가짜 돌파가 아닌 '진짜 메이저 세력/기관 매집' 검증</div>
                    </div>
                </div>
                <div class="criteria-item">
                    <div class="ci-num num-red">03</div>
                    <div class="ci-content">
                        <div class="ci-title">마감 양봉 완성도 (윗꼬리 35% 이하)</div>
                        <div class="ci-desc">장마감까지 차익실현에 무너지지 않고 고가 권역을 견고하게 지켜낸 진짜 대장주만 선별</div>
                    </div>
                </div>
                <div class="criteria-item">
                    <div class="ci-num num-red">04</div>
                    <div class="ci-content">
                        <div class="ci-title">향후 2~5일 눌림목 공략 타겟 (기준봉 활용)</div>
                        <div class="ci-desc">당일 고점 추격매수 절대 금지! 며칠 뒤 5일선·눌림목 반등 시 큰 파동을 안겨줄 핵심 기준봉 후보</div>
                    </div>
                </div>
            </div>
        </div>

        <div class="rec-grid">
            {breakout_cards_html}
        </div>

        <!-- [아이디어 7] 과거 2~7일 내 기준봉 출현 후 오늘 5일선·중심선 눌림목 타점 도래 종목 -->
        <div class="rec-strategy-banner banner-purple" style="margin-top: 24px;">
            <div>
                <b>🎯 [실전 매수 타점 도래] 과거 기준봉(+12%~+15% 돌파) 출현 후 → 오늘 5일선·중심선 + 거래량 건조 눌림목 포착</b><br>
                <span style="font-size:0.8rem; color:#d1d5db;">최근 2~7영업일 내 대량거래 장대양봉(기준봉)을 세운 뒤, 기준봉 시가를 이탈하지 않고 거래량이 65% 이하로 줄어들며 5일선/기준봉 중심선 지지를 받는 실전 맥점 종목입니다.</span>
            </div>
        </div>
        <div class="rec-grid">
            {pullback_cards_html}
        </div>
    </div>

    <!-- 3-B) 키움 내 조건식 ('60일이상추가 1000억') AI 정밀 분석 컨테이너 -->
    <div id="rec-condition-container" class="rec-container" style="display: none;">
        <div class="rec-strategy-banner banner-cyan">
            <div>
                <b>🎯 내 조건식 ('60일이상추가 1000억') 실시간 AI 정밀 채점</b> ({cond_src_badge} · 갱신 <b>{cond_updated_at}</b>): 키움 HTS 조건검색 포착 종목을 종가베팅과 100% 동일한 AI 퀀트 알고리즘(수급·VWAP·윗꼬리·지지저항·DART 공시)으로 채점하여 {CLOSING_MIN_SCORE}점+ 타점만 선별합니다.
            </div>
        </div>

        <div class="criteria-card">
            <div class="criteria-head">
                <span>🔍 내 조건식 ('60일이상추가 1000억') ✕ AI 4대 검증 게이트</span>
                <span class="criteria-sub-tag tag-cyan">HTS + 클라우드 하이브리드</span>
            </div>
            <div class="criteria-grid">
                <div class="criteria-item">
                    <div class="ci-num num-cyan">01</div>
                    <div class="ci-content">
                        <div class="ci-title">시총 1,000억+ & 60일 지표 돌파 포착</div>
                        <div class="ci-desc">영웅문 HTS 조건식('60일이상추가 1000억')으로 추출된 종목을 수신하며, PC가 꺼져있을 땐 클라우드 자체 스캔 엔진이 자동 가동됩니다.</div>
                    </div>
                </div>
                <div class="criteria-item">
                    <div class="ci-num num-cyan">02</div>
                    <div class="ci-content">
                        <div class="ci-title">종가베팅과 100% 동일한 AI 채점 (0~99점)</div>
                        <div class="ci-desc">거래대금·시총회전율·윗꼬리 완성도·당일 VWAP·외인/기관 수급·뉴스 공시를 동일 공식으로 채점해 점수순 정렬합니다.</div>
                    </div>
                </div>
                <div class="criteria-item">
                    <div class="ci-num num-cyan">03</div>
                    <div class="ci-content">
                        <div class="ci-title">더블 컨펌(Double Confirm) 교차 검증</div>
                        <div class="ci-desc">AI 종가베팅이나 스윙 추천에도 동시 선정된 종목은 👑 더블컨펌 배지와 독립 +4점 가산점으로 최우선 타점을 표시합니다.</div>
                    </div>
                </div>
                <div class="criteria-item">
                    <div class="ci-num num-cyan">04</div>
                    <div class="ci-content">
                        <div class="ci-title">함정주 경고등 (윗꼬리·설거지·악재공시)</div>
                        <div class="ci-desc">조건식에 떴더라도 윗꼬리 38% 초과·VWAP 이탈·악재 공시가 감지되면 감점 및 ⚠️ 경고 태그를 띄워 추격 매수를 방어합니다.</div>
                    </div>
                </div>
            </div>
        </div>

        <div class="rec-grid">
            {condition_cards_html}
        </div>
    </div>

    <!-- 4-0) 📅 월간 일별 손익 캘린더 컨테이너 -->
    <div id="rec-pnl-cal-container" class="rec-container" style="display: none;">
        {daily_pnl_cal_html}
        {backtest_1y_card_html}
    </div>

    <!-- 4) 최근 1개월 종가베팅 성과 히스토리 컨테이너 (1달 경과 시 자동 삭제) -->
    <div id="rec-history-container" class="rec-container" style="display: none;">
        <div class="rec-strategy-banner banner-blue">
            <div>
                <b>📜 최근 30일(1개월) 종가베팅 실전 성과 히스토리</b>: 당일 15:10 추천 종목의 익일 시초가 갭상승 결과가 자동 검증·누적되며, 1달(30일)이 경과한 데이터는 자동으로 영구 삭제됩니다.
            </div>
        </div>
        {closing_pf_mdd_html}
        {history_tab_html}
    </div>

    <!-- 5) 최근 1개월 스윙 성과 히스토리 컨테이너 -->
    <div id="rec-swing-history-container" class="rec-container" style="display: none;">
        <div class="rec-strategy-banner banner-purple">
            <div>
                <b>📊 최근 30일(1개월) 2~5일 스윙 실전 성과 히스토리</b>: 20일선 눌림목 반등 추천 종목을 실제 봇 청산 규칙(+3% 본절 잠금 / +6% 절반 익절 / 남은 절반 +9% · 비용 0.3%)으로 계산한 실현 수익률과 손절가(-3%, 매수 다음 날 -4%) 이탈 여부를 추적합니다. 웹 추천 기록 기준이며 실제 계좌 매매와 다를 수 있습니다.
            </div>
        </div>
        {swing_pf_mdd_html}
        {swing_history_tab_html}
    </div>

    <!-- 6) 업그레이드된 비니stock 200% 활용 천재적 실전 매매 아이디어 10선 탭 컨테이너 -->
    <div id="rec-playbook-container" class="rec-container" style="display: none;">
        <div class="rec-strategy-banner" style="background: linear-gradient(135deg, rgba(16, 185, 129, 0.12), rgba(59, 130, 246, 0.12)); border: 1px solid rgba(16, 185, 129, 0.35); color: #ecfdf5;">
            <div style="font-size: 0.95rem; font-weight: 800; color: #34d399; margin-bottom: 4px;">
                📘 비니stock을 200% 활용하는 천재적 실전 매매 아이디어 10선 (실전 플레이북)
            </div>
            <div style="font-size: 0.83rem; color: #d1d5db;">
                장중·장마감 매매 시 이 탭을 열어두고 <b>[체크 포인트 → 실전 타점 공식]</b>을 하나씩 대조하며 기계적으로 대응하세요. 아래 카테고리 버튼을 누르면 원하는 전략만 골라볼 수 있습니다.
            </div>
        </div>

        <!-- 📖 퀀트 & 매매 용어 미니 사전 (접이식) -->
        <details style="margin-bottom: 14px; background: rgba(15, 23, 42, 0.72); border: 1px solid rgba(96, 165, 250, 0.3); border-radius: 10px; padding: 10px 14px;">
            <summary style="cursor: pointer; font-weight: 800; font-size: 0.88rem; color: #93c5fd; list-style: none; display: flex; justify-content: space-between; align-items: center;">
                <span>📖 퀀트 &amp; 실전 매매 용어 미니 사전 (TP·SL·VWAP·RVOL·MFE·Sharpe·부트스트랩 등 22선)</span>
                <span style="font-size: 0.76rem; color: #94a3b8; font-weight: 600;">▼ 클릭해서 펼치기</span>
            </summary>
            <div style="margin-top: 10px; display: grid; grid-template-columns: repeat(auto-fit, minmax(280px, 1fr)); gap: 8px; font-size: 0.8rem; color: #cbd5e1; line-height: 1.45;">
                <div style="background: rgba(255,255,255,0.03); padding: 8px 10px; border-radius: 7px;"><b style="color:#34d399;">TP / SL (익절가 / 손절가)</b>: TP(Take Profit)는 목표 수익 확정가, SL(Stop Loss)은 손실 제한 기계적 손절선입니다.</div>
                <div style="background: rgba(255,255,255,0.03); padding: 8px 10px; border-radius: 7px;"><b style="color:#34d399;">PF (수익 지수 · Profit Factor)</b>: 총 번 돈 ÷ 총 잃은 돈. 1.0 이상이면 흑자이며 숫자가 클수록 우수합니다 (예: PF 1.5 = 100원 잃을 때 150원 벌음).</div>
                <div style="background: rgba(255,255,255,0.03); padding: 8px 10px; border-radius: 7px;"><b style="color:#fbbf24;">MDD (최대 낙폭 · Max Drawdown)</b>: 계좌가 최고점에서 최저점까지 가장 크게 빠졌던 하락 폭. 숫자가 작을수록 안전합니다.</div>
                <div style="background: rgba(255,255,255,0.03); padding: 8px 10px; border-radius: 7px;"><b style="color:#34d399;">본절 잠금 &amp; 트레일링 스탑</b>: 수익이 나면 손절선을 매수가(+0.3%)로 올려 무패로 만들고, 고점 대비 일정 % 하락 시 수익을 확정합니다.</div>
                <div style="background: rgba(255,255,255,0.03); padding: 8px 10px; border-radius: 7px;"><b style="color:#60a5fa;">VWAP (거래량 가중 평균가)</b>: 당일 시장 참여자들의 평균 매수단가. 종가가 VWAP 위에 있어야 익일 본전 매물이 적습니다.</div>
                <div style="background: rgba(255,255,255,0.03); padding: 8px 10px; border-radius: 7px;"><b style="color:#60a5fa;">RVOL (상대거래량)</b>: 평소(20일 평균) 대비 오늘 거래량이 몇 배 터졌는지 표시(3배↑ = 메이저 자금 유입 신호).</div>
                <div style="background: rgba(255,255,255,0.03); padding: 8px 10px; border-radius: 7px;"><b style="color:#60a5fa;">시총회전율</b>: 당일 거래대금 ÷ 시가총액(%). 대형주(5조+)는 2% 이상, 중소형주는 5~25%가 탄력 있는 수급 구간입니다.</div>
                <div style="background: rgba(255,255,255,0.03); padding: 8px 10px; border-radius: 7px;"><b style="color:#60a5fa;">이격도 (20일 이격)</b>: 현재가가 20일 이동평균선에서 얼마나 멀리 떨어져 있는지(%). 너무 높으면(+18%↑) 단기 과열·되돌림 주의.</div>
                <div style="background: rgba(255,255,255,0.03); padding: 8px 10px; border-radius: 7px;"><b style="color:#fbbf24;">MFE / MAE (최고수익 / 최대물림)</b>: MFE는 보유 중 찍은 최고 수익률(익절 기회), MAE는 보유 중 가장 크게 빠진 폭(손절 참고치)입니다.</div>
                <div style="background: rgba(255,255,255,0.03); padding: 8px 10px; border-radius: 7px;"><b style="color:#c084fc;">리스크 패리티 (스윙 0.70)</b>: 손절폭이 넓은 스윙(-3%)은 종가(-2%) 대비 비중을 70%로 줄여 1회 최대 손실 금액을 똑같이 맞춥니다.</div>
                <div style="background: rgba(255,255,255,0.03); padding: 8px 10px; border-radius: 7px;"><b style="color:#c084fc;">하프 켈리 &amp; 칼만 필터</b>: 최근 실전 승률과 손익비를 학습해 계좌 파산 없이 복리를 극대화하는 투자 비중(%)을 자동 계산합니다.</div>
                <div style="background: rgba(255,255,255,0.03); padding: 8px 10px; border-radius: 7px;"><b style="color:#f472b6;">S1 / S2 (캘린더 표기)</b>: S1은 15:20 종가베팅(오버나잇), S2는 2~5일 추세 스윙 전략을 의미합니다.</div>
                <div style="background: rgba(255,255,255,0.03); padding: 8px 10px; border-radius: 7px;"><b style="color:#f472b6;">AI 시장 안전점수 (0~100점)</b>: 점수가 높을수록 강세·안전장(60↑), 30점 미만은 패닉장으로 자동매수를 전면 차단합니다. 봇 로그·텔레그램의 'AI 리스크 점수'는 반대 방향(= 100 − 안전점수)이라 리스크 92점 = 안전 8점입니다.</div>
                <div style="background: rgba(255,255,255,0.03); padding: 8px 10px; border-radius: 7px;"><b style="color:#34d399;">Sharpe (샤프 지수)</b>: 흔들림 대비 수익 효율. 같은 20%를 벌어도 꾸준히 오른 쪽이 높습니다. 1↑ 좋음, 2↑ 아주 좋음. 비중을 키워도 Sharpe가 그대로면 실력이 아니라 판돈만 커진 것입니다.</div>
                <div style="background: rgba(255,255,255,0.03); padding: 8px 10px; border-radius: 7px;"><b style="color:#34d399;">Calmar (칼마 비율)</b>: 수익 ÷ MDD. 최대로 빠졌던 폭 대비 얼마나 벌었는지 (예: 수익 30%, MDD 10% → 3).</div>
                <div style="background: rgba(255,255,255,0.03); padding: 8px 10px; border-radius: 7px;"><b style="color:#34d399;">승률</b>: 이긴 거래의 비율 (10번 중 6번 이익 = 60%). 승률이 낮아도 PF가 높으면 흑자일 수 있습니다.</div>
                <div style="background: rgba(255,255,255,0.03); padding: 8px 10px; border-radius: 7px;"><b style="color:#60a5fa;">노출 · 배수 (총 투입 비중)</b>: 계좌 중 실제로 주식에 들어간 비율. 배수 2 = 종목당 비중을 2배로. 수익과 MDD가 거의 같이 커집니다.</div>
                <div style="background: rgba(255,255,255,0.03); padding: 8px 10px; border-radius: 7px;"><b style="color:#60a5fa;">종목점수 비중 가중</b>: AI 종목점수에 따라 살 금액을 깎는 장치(85~89점 80%, 90~94점 90%). 종가는 점수와 수익이 무관해 2026-12-11부터 꺼서 전부 100%, 스윙은 유지. 시장 리스크 점수로 정하는 총 투입률과는 별개입니다.</div>
                <div style="background: rgba(255,255,255,0.03); padding: 8px 10px; border-radius: 7px;"><b style="color:#fbbf24;">p값 · 순위상관</b>: 순위상관(-1~+1)은 점수가 높을수록 수익도 높은 경향이 있는지, p값은 그 결과가 우연일 확률. p가 0.05보다 작아야 진짜 관계로 봅니다.</div>
                <div style="background: rgba(255,255,255,0.03); padding: 8px 10px; border-radius: 7px;"><b style="color:#fbbf24;">신뢰구간 95%</b>: 진짜 평균이 들어 있을 가능성이 높은 범위. 아래쪽 끝도 플러스면 믿을 만한 수익입니다 (예: 스윙 97점↑ +1.5~6.2%).</div>
                <div style="background: rgba(255,255,255,0.03); padding: 8px 10px; border-radius: 7px;"><b style="color:#fbbf24;">부트스트랩 · 워크포워드</b>: 부트스트랩: 지난 날들을 무작위로 섞어 가상 경로를 수천 번 만들어 운이 나빴을 때를 봄. 워크포워드: 앞 기간(2023~24)으로 규칙을 정하고 안 본 뒤 기간(2025~26)으로 시험.</div>
                <div style="background: rgba(255,255,255,0.03); padding: 8px 10px; border-radius: 7px;"><b style="color:#c084fc;">신용 · 미수 · 반대매매</b>: 빌린 돈으로 사는 방법. 미수는 증거금 40%로 최대 2.5배, 이틀 뒤(D+2)까지 못 갚으면 다음날 아침 하한가로 강제 매도(반대매매). 이 봇은 사용하지 않습니다.</div>
            </div>
        </details>

        <!-- 활용법 내부 서브 카테고리 탭 -->
        <div style="display: flex; gap: 8px; flex-wrap: wrap; margin-bottom: 18px; padding: 10px 14px; background: rgba(255,255,255,0.03); border: 1px solid var(--border); border-radius: 10px;">
            <span style="font-size: 0.8rem; font-weight: 700; color: var(--text-sub); display: flex; align-items: center; margin-right: 4px;">📂 전략별 보기:</span>
            <button class="mfilter-btn pb-filter-btn active" onclick="filterPlaybook('all', this)">🌟 전체 10대 공식</button>
            <button class="mfilter-btn pb-filter-btn" onclick="filterPlaybook('timing', this)">⚡ 종가베팅·NXT 시차 (3)</button>
            <button class="mfilter-btn pb-filter-btn" onclick="filterPlaybook('chart', this)">📊 수급·차트 맥점 (3)</button>
            <button class="mfilter-btn pb-filter-btn" onclick="filterPlaybook('event', this)">📢 공시·이벤트 알파 (2)</button>
            <button class="mfilter-btn pb-filter-btn" onclick="filterPlaybook('risk', this)">💰 자금관리·청산 공식 (2)</button>
        </div>

        <div class="rec-grid" style="grid-template-columns: repeat(auto-fit, minmax(min(100%, 340px), 1fr));">
            <!-- 01 -->
            <div class="rec-card pb-card" data-pb-cat="risk" style="border-top: 3px solid #3b82f6;">
                <div class="rec-card-top">
                    <div class="rec-stock-title" style="font-size: 1.02rem; font-weight: 800; color: #60a5fa;">01. [시드 계산기 × 리스크 게이지] 변동성 역가중 베팅</div>
                    <span class="rec-score-badge" style="background:rgba(59,130,246,0.18); color:#93c5fd; border-color:rgba(59,130,246,0.4);">💰 자금관리</span>
                </div>
                <div class="rec-desc-box" style="margin-bottom: 0;">
                    <div style="color:#fbbf24; font-weight:700; font-size:0.8rem; margin-bottom:4px;">👀 대시보드 어디를 보나?</div>
                    <div style="color:var(--text-main); font-size:0.82rem; margin-bottom:8px;">최상단 <b>[🛡️ AI 실시간 시장 리스크 스코어]</b>와 <b>[💰 하프 켈리 실전 시드머니 계산기]</b>의 오늘 권장 총 투입 비중(%)</div>
                    <div style="color:#34d399; font-weight:700; font-size:0.8rem; margin-bottom:4px;">⚡ 실전 매매 공식 (Action Rule)</div>
                    <div style="color:var(--text-main); font-size:0.82rem; margin-bottom:8px;">• <b>4단계 시황 연동 컷오프</b> (봇 기준 AI 리스크 점수 = 100 − 화면의 시장 안전점수): <code>리스크 ≤40</code>(안전 60↑ · 강세 완화: 종가85↑/스윙82↑) · <code>41~60</code>(안전 40~59 · 표준: 종가85↑/스윙85↑) · <code>61~70</code>(안전 30~39 · 약세 역추세 예외: 종가 <b>95점↑ 1종목·30% 소액</b> / 스윙 차단) · <code>&gt;70</code>(안전 30 미만 · 패닉장 <b>전면 차단 0%</b>).<br>• 스윙 종목은 손절폭(-3%)을 감안해 종가(-2%) 대비 <b><code>0.70</code> 리스크 패리티 비중</b>으로 자동 배분됩니다.</div>
                    <div style="color:#a78bfa; font-weight:700; font-size:0.78rem;">💡 왜 통하는가?: 하락장에서 계좌가 녹는 유일한 이유는 상승장과 똑같은 비중으로 베팅하기 때문입니다.</div>
                </div>
            </div>

            <!-- 02 -->
            <div class="rec-card pb-card" data-pb-cat="timing" style="border-top: 3px solid #f59e0b;">
                <div class="rec-card-top">
                    <div class="rec-stock-title" style="font-size: 1.02rem; font-weight: 800; color: #fbbf24;">02. [VWAP + 고점 시각] 14:00 이후 고점 경신주 공략</div>
                    <span class="rec-score-badge" style="background:rgba(245,158,11,0.18); color:#fde68a; border-color:rgba(245,158,11,0.4);">⚡ 종가베팅</span>
                </div>
                <div class="rec-desc-box" style="margin-bottom: 0;">
                    <div style="color:#fbbf24; font-weight:700; font-size:0.8rem; margin-bottom:4px;">👀 대시보드 어디를 보나?</div>
                    <div style="color:var(--text-main); font-size:0.82rem; margin-bottom:8px;">종목 카드 내부의 <b>[📈 VWAP +X.X% · 고점 HH:MM]</b> 녹색 배지</div>
                    <div style="color:#34d399; font-weight:700; font-size:0.8rem; margin-bottom:4px;">⚡ 실전 매매 공식 (Action Rule)</div>
                    <div style="color:var(--text-main); font-size:0.82rem; margin-bottom:8px;">• 종가베팅 후보 중 <b>고점 형성 시각이 <code>14:00 ~ 15:20</code> 사이</b>이면서 <b>VWAP 대비 <code>+0.5% ~ +3.0%</code> 위</b>에서 마감하는 종목을 최우선 매수하세요.<br>• 오전 10시 이전에 고점을 찍고 오후 내내 흘러내린 '설거지 종목'은 시스템이 1차로 자동 탈락시킵니다.</div>
                    <div style="color:#a78bfa; font-weight:700; font-size:0.78rem;">💡 왜 통하는가?: 종가가 당일 평균 매수단가(VWAP) 위에 있어야 당일 매수자 전원이 수익권이 되어 익일 시초가 본전 매물이 안 나옵니다.</div>
                </div>
            </div>

            <!-- 03 -->
            <div class="rec-card pb-card" data-pb-cat="chart" style="border-top: 3px solid #10b981;">
                <div class="rec-card-top">
                    <div class="rec-stock-title" style="font-size: 1.02rem; font-weight: 800; color: #34d399;">03. [RVOL × 시총회전율] 'RVOL 3배 + 회전율 5~25%' 공식</div>
                    <span class="rec-score-badge" style="background:rgba(16,185,129,0.18); color:#34d399; border-color:rgba(16,185,129,0.4);">📊 수급·차트</span>
                </div>
                <div class="rec-desc-box" style="margin-bottom: 0;">
                    <div style="color:#fbbf24; font-weight:700; font-size:0.8rem; margin-bottom:4px;">👀 대시보드 어디를 보나?</div>
                    <div style="color:var(--text-main); font-size:0.82rem; margin-bottom:8px;">종목 카드 내부의 <b>[🔥 상대거래량 RVOL X.X배]</b> 및 <b>[💫 시총회전율 X.X%]</b> 배지</div>
                    <div style="color:#34d399; font-weight:700; font-size:0.8rem; margin-bottom:4px;">⚡ 실전 매매 공식 (Action Rule)</div>
                    <div style="color:var(--text-main); font-size:0.82rem; margin-bottom:8px;">• 중소형주는 <b><code>RVOL 2.5~5.0배 · 회전율 5~25%</code></b>가 황금 구간이며, 시총 5조~10조+ 대형주는 <b><code>회전율 2.0% 이상</code></b>이면 충분한 메이저 수급으로 인정됩니다.<br>• 2+2 슬롯 운용 시 <b>동일 섹터 동시 진입 및 미잠금 보유종목 섹터 중복은 자동 차단</b>되어 분산 리스크를 지킵니다.</div>
                    <div style="color:#a78bfa; font-weight:700; font-size:0.78rem;">💡 왜 통하는가?: 평소 거래량의 3배 이상이 터졌다는 것은 단순 개인 매수가 아닌 메이저 기관/세력의 신규 자금 유입 증거입니다.</div>
                </div>
            </div>

            <!-- 04 -->
            <div class="rec-card pb-card" data-pb-cat="timing" style="border-top: 3px solid #f59e0b;">
                <div class="rec-card-top">
                    <div class="rec-stock-title" style="font-size: 1.02rem; font-weight: 800; color: #fbbf24;">04. [주도 섹터 동조화] 1위 섹터 대장주 그림자 전략</div>
                    <span class="rec-score-badge" style="background:rgba(245,158,11,0.18); color:#fde68a; border-color:rgba(245,158,11,0.4);">⚡ 종가베팅</span>
                </div>
                <div class="rec-desc-box" style="margin-bottom: 0;">
                    <div style="color:#fbbf24; font-weight:700; font-size:0.8rem; margin-bottom:4px;">👀 대시보드 어디를 보나?</div>
                    <div style="color:var(--text-main); font-size:0.82rem; margin-bottom:8px;">추천 탭 바로 위의 <b>[🔥 오늘의 최강 주도 섹터 TOP 3 (Sector Sympathy)]</b> 배너</div>
                    <div style="color:#34d399; font-weight:700; font-size:0.8rem; margin-bottom:4px;">⚡ 실전 매매 공식 (Action Rule)</div>
                    <div style="color:var(--text-main); font-size:0.82rem; margin-bottom:8px;">• 나홀로 오른 개별주보다 <b>🥇 1위 주도 섹터(폭발 종목 3개 이상)에 속한 종목</b>을 우선 공략하세요.<br>• 익일 아침 09:00 시초가 매도 시에도 해당 섹터의 <b><code>👑 대표 대장주</code></b> 호가가 꺾이는 순간을 전량 익절 타이밍으로 삼으세요.</div>
                    <div style="color:#a78bfa; font-weight:700; font-size:0.78rem;">💡 왜 통하는가?: 섹터 전체에 수천억 원이 쏠린 날은 다음 날 아침에도 기관/외인의 패시브 바스켓 매수가 동반 유입됩니다.</div>
                </div>
            </div>

            <!-- 05 -->
            <div class="rec-card pb-card" data-pb-cat="chart" style="border-top: 3px solid #10b981;">
                <div class="rec-card-top">
                    <div class="rec-stock-title" style="font-size: 1.02rem; font-weight: 800; color: #34d399;">05. [과거 기준봉 눌림목] 거래량 65% 이하 건조 맥점 노리기</div>
                    <span class="rec-score-badge" style="background:rgba(16,185,129,0.18); color:#34d399; border-color:rgba(16,185,129,0.4);">📊 수급·차트</span>
                </div>
                <div class="rec-desc-box" style="margin-bottom: 0;">
                    <div style="color:#fbbf24; font-weight:700; font-size:0.8rem; margin-bottom:4px;">👀 대시보드 어디를 보나?</div>
                    <div style="color:var(--text-main); font-size:0.82rem; margin-bottom:8px;"><code>[🔥 당일 +15% 돌파 대장주]</code> 탭 하단의 <b>[🎯 과거 기준봉 → 오늘 5일선·중심선 눌림목 포착]</b> 섹션</div>
                    <div style="color:#34d399; font-weight:700; font-size:0.8rem; margin-bottom:4px;">⚡ 실전 매매 공식 (Action Rule)</div>
                    <div style="color:var(--text-main); font-size:0.82rem; margin-bottom:8px;">• 급등 당일 추격매수는 금물! 2~7일 뒤 <b>거래량이 기준봉의 35~65% 이하로 바짝 마르면서(숨고르기) 5일선이나 기준봉 중심선에 닿은 종목</b>을 분할 매수하세요.<br>• 손절선은 카드에 적힌 <b><code>기준봉 시가</code></b>로 짧게 잡고 +5%~+10% 반등 파동을 노립니다.</div>
                    <div style="color:#a78bfa; font-weight:700; font-size:0.78rem;">💡 왜 통하는가?: 기준봉에 들어온 수백억 세력 자금은 거래량 없이 빠질 수 없으므로 중심선 부근에서 반드시 기술적 반등이 나옵니다.</div>
                </div>
            </div>

            <!-- 06 -->
            <div class="rec-card pb-card" data-pb-cat="timing" style="border-top: 3px solid #f59e0b;">
                <div class="rec-card-top">
                    <div class="rec-stock-title" style="font-size: 1.02rem; font-weight: 800; color: #fbbf24;">06. [종가베팅 v3.6 시초가 청산] 08시 NXT +3.0%↑ 선익절 + 09:00:15 전량 청산</div>
                    <span class="rec-score-badge" style="background:rgba(245,158,11,0.18); color:#fde68a; border-color:rgba(245,158,11,0.4);">⚡ NXT 시차</span>
                </div>
                <div class="rec-desc-box" style="margin-bottom: 0;">
                    <div style="color:#fbbf24; font-weight:700; font-size:0.8rem; margin-bottom:4px;">👀 대시보드 어디를 보나?</div>
                    <div style="color:var(--text-main); font-size:0.82rem; margin-bottom:8px;">종목 카드의 <b>[🌙 NXT 프리마켓/야간마켓]</b> 배지 및 하단 <b>[🌅 07:40 / 08:40 매도 가이드]</b></div>
                    <div style="color:#34d399; font-weight:700; font-size:0.8rem; margin-bottom:4px;">⚡ 실전 매매 공식 (Action Rule)</div>
                    <div style="color:var(--text-main); font-size:0.82rem; margin-bottom:8px;">• 익일 프리마켓(<code>08:00~08:49</code>)에서 <b><code>+3.0%</code> 이상 급등 시 NXT 지정가로 전량 선익절</b>을 시도하고, 미체결 또는 +3.0% 미만 잔량은 <b>정규장 개장 직후(<code>09:00:15</code>) KRX 시초가 시장가로 전량 청산</b>합니다.<br>• 휩소(장 초반 급락 흔들기)에 노출되지 않고 오버나잇 갭 수익만 깔끔하게 확정하는 v3.6 공식 규칙입니다.</div>
                    <div style="color:#a78bfa; font-weight:700; font-size:0.78rem;">💡 왜 통하는가?: 09:00 정규장 동시호가에 쏟아지는 차익 매물보다 30분 먼저 고가에 수익을 확정할 수 있습니다.</div>
                </div>
            </div>

            <!-- 07 -->
            <div class="rec-card pb-card" data-pb-cat="event" style="border-top: 3px solid #a855f7;">
                <div class="rec-card-top">
                    <div class="rec-stock-title" style="font-size: 1.02rem; font-weight: 800; color: #c084fc;">07. [DART 선반영 판별기] '주가 미반영 알짜 서프라이즈' 공략</div>
                    <span class="rec-score-badge" style="background:rgba(168,85,247,0.18); color:#e9d5ff; border-color:rgba(168,85,247,0.4);">📢 공시 알파</span>
                </div>
                <div class="rec-desc-box" style="margin-bottom: 0;">
                    <div style="color:#fbbf24; font-weight:700; font-size:0.8rem; margin-bottom:4px;">👀 대시보드 어디를 보나?</div>
                    <div style="color:var(--text-main); font-size:0.82rem; margin-bottom:8px;">하단 <code>[📈 실적 발표]</code> 공시 카드 내 <b>[💡 선반영 판별: 🟢 주가 미반영 알짜 호재]</b> 문구</div>
                    <div style="color:#34d399; font-weight:700; font-size:0.8rem; margin-bottom:4px;">⚡ 실전 매매 공식 (Action Rule)</div>
                    <div style="color:var(--text-main); font-size:0.82rem; margin-bottom:8px;">• 컨센서스 대비 +10% 이상 어닝 서프라이즈이면서 <b>최근 10일 주가 등락률이 <code>+7% 이하</code>(🟢 미반영 알짜 호재)</b>인 종목만 공략하세요.<br>• 반대로 <code>⚠️ 단기 급등 선반영 주의(10일 +18% 이상)</code>가 뜬 공시는 재료소멸(Sell the News) 음봉 위험이 크므로 추격매수를 피하세요.</div>
                    <div style="color:#a78bfa; font-weight:700; font-size:0.78rem;">💡 왜 통하는가?: 주가가 오르지 않은 상태에서의 깜짝 실적은 익일 증권사 리포트 상향과 기관 신규 편입(PEAD 효과)을 부릅니다.</div>
                </div>
            </div>

            <!-- 08 -->
            <div class="rec-card pb-card" data-pb-cat="event" style="border-top: 3px solid #a855f7;">
                <div class="rec-card-top">
                    <div class="rec-stock-title" style="font-size: 1.02rem; font-weight: 800; color: #c084fc;">08. [자사주 일일 매수압력] '매수압력 3%+ 초강력 지지주' 바닥 줍기</div>
                    <span class="rec-score-badge" style="background:rgba(168,85,247,0.18); color:#e9d5ff; border-color:rgba(168,85,247,0.4);">📢 공시 알파</span>
                </div>
                <div class="rec-desc-box" style="margin-bottom: 0;">
                    <div style="color:#fbbf24; font-weight:700; font-size:0.8rem; margin-bottom:4px;">👀 대시보드 어디를 보나?</div>
                    <div style="color:var(--text-main); font-size:0.82rem; margin-bottom:8px;">하단 <code>[🔥 자사주·소각]</code> 공시 카드 내 <b>[⚡ 수급 파괴력: 시총 대비 X% | 일일 매수압력 X%]</b></div>
                    <div style="color:#34d399; font-weight:700; font-size:0.8rem; margin-bottom:4px;">⚡ 실전 매매 공식 (Action Rule)</div>
                    <div style="color:var(--text-main); font-size:0.82rem; margin-bottom:8px;">• 자사주 취득 공시 중 <b><code>일일 매수압력 3.0% 이상</code></b> 종목은 지수 조정 시 강력한 하방 지지가 작동합니다.<br>• <b>자사주 영구 소각(1년 백테스트 검증)</b>: 공시 익일 갭 추격은 재료 소멸 위험(특히 7%+ 초특급)이 크므로 금지하고, <b>시총 5%+ 대형소각주의 <code>눌림목(-3%↑) 후 5일선 양봉 반등</code> 또는 <code>공시 고점 박스권 돌파</code></b> 타점만 선별 공략하세요.</div>
                    <div style="color:#a78bfa; font-weight:700; font-size:0.78rem;">💡 왜 통하는가?: 회사가 매일 장내 거래량의 상당 비율을 기계적으로 사들이므로 강력한 하방 풋옵션(Put Option)이 작동합니다.</div>
                </div>
            </div>

            <!-- 09 -->
            <div class="rec-card pb-card" data-pb-cat="chart" style="border-top: 3px solid #10b981;">
                <div class="rec-card-top">
                    <div class="rec-stock-title" style="font-size: 1.02rem; font-weight: 800; color: #34d399;">09. [30일 오답노트 메타인지] 시장 주도 섹터 순환매(Rotation) 동기화</div>
                    <span class="rec-score-badge" style="background:rgba(16,185,129,0.18); color:#34d399; border-color:rgba(16,185,129,0.4);">📊 메타인지</span>
                </div>
                <div class="rec-desc-box" style="margin-bottom: 0;">
                    <div style="color:#fbbf24; font-weight:700; font-size:0.8rem; margin-bottom:4px;">👀 대시보드 어디를 보나?</div>
                    <div style="color:var(--text-main); font-size:0.82rem; margin-bottom:8px;"><code>[📜 최근 1개월 종가베팅 성과]</code> 탭 상단의 <b>[🧠 AI 30일 오답노트 메타 인사이트 & 자가보정]</b> 배너</div>
                    <div style="color:#34d399; font-weight:700; font-size:0.8rem; margin-bottom:4px;">⚡ 실전 매매 공식 (Action Rule)</div>
                    <div style="color:var(--text-main); font-size:0.82rem; margin-bottom:8px;">• 최근 30일 실제 시초가 승률이 65% 이상인 <b>검증된 고승률 섹터</b>에 속한 종목은 시스템이 자동으로 <code>+4점 자가보정 가산점</code>을 부여합니다.<br>• 이 배너의 1위 섹터가 바뀌는 순간이 시장의 테마 순환매 변곡점이므로 내 스윙 계좌의 섹터 비중도 즉시 일치시키세요.</div>
                    <div style="color:#a78bfa; font-weight:700; font-size:0.78rem;">💡 왜 통하는가?: 내 감(직관)이 아니라 최근 한 달간 실제 시초가 갭을 가장 잘 띄운 섹터 통계에 올라타는 것이 가장 객관적입니다.</div>
                </div>
            </div>

            <!-- 10 -->
            <div class="rec-card pb-card" data-pb-cat="risk" style="border-top: 3px solid #3b82f6;">
                <div class="rec-card-top">
                    <div class="rec-stock-title" style="font-size: 1.02rem; font-weight: 800; color: #60a5fa;">10. [스윙 40/60 무제한 트레일링] +3.0% 조기본절 · +6% 1차익절 공식</div>
                    <span class="rec-score-badge" style="background:rgba(59,130,246,0.18); color:#93c5fd; border-color:rgba(59,130,246,0.4);">💰 청산공식</span>
                </div>
                <div class="rec-desc-box" style="margin-bottom: 0;">
                    <div style="color:#fbbf24; font-weight:700; font-size:0.8rem; margin-bottom:4px;">👀 대시보드 어디를 보나?</div>
                    <div style="color:var(--text-main); font-size:0.82rem; margin-bottom:8px;"><code>[🌊 2~5일 스윙 추천]</code> 탭 하단의 <b>[🎯 스윙 What-If 목표 수익 시뮬레이터]</b> 표</div>
                    <div style="color:#34d399; font-weight:700; font-size:0.8rem; margin-bottom:4px;">⚡ 실전 매매 공식 (Action Rule)</div>
                    <div style="color:var(--text-main); font-size:0.82rem; margin-bottom:8px;">• 기본 손절선은 <code>-3.0%</code>(최대 5영업일 보유)이며, 장중 <b><code>+3.0%</code> 터치 시 손절선을 즉시 본절(<code>+0.3%</code>)로 자동 잠금</b>합니다.<br>• <b>1차 목표(<code>+6.0%</code>) 도달 시 <code>40%</code> 수익 확정</b> 후 잔량 <code>60%</code>는 <b>고점 대비 <code>-2.0%</code> 트레일링</b>(2차 <code>+9.0%</code> 돌파 시 <code>-1.2%</code> 초밀착)으로 대시세 파동을 끝까지 추종합니다.</div>
                    <div style="color:#a78bfa; font-weight:700; font-size:0.78rem;">💡 왜 통하는가?: 1차 수익 확정 + 본절 스탑 잠금은 트레이더의 심리적 불안을 제거하여 큰 추세 수익을 끝까지 지키게 해줍니다.</div>
                </div>
            </div>
        </div>
    </div>

    <!-- 2-7. 오늘의 시장 흐름 (머니플로우 전광판) 탭 컨테이너 -->
    <div id="rec-flow-container" class="rec-container" style="display: none;">
        {market_flow_html}
    </div>

    <!-- 2-7B. 오늘의 테마 버블 탭 컨테이너 -->
    <div id="rec-theme-container" class="rec-container" style="display: none;">
        {theme_bubble_html}
    </div>

    <!-- 2-8. 주요일정 & 모멘텀 레이더 탭 컨테이너 -->
    <div id="rec-calendar-container" class="rec-container" style="display: none;">
        {calendar_dashboard_html}
    </div>

    <!-- 2-9. 개발자 전용 아키텍처 구성도 (암호화 잠금) 탭 컨테이너 -->
    <div id="rec-arch-container" class="rec-container" style="display: none;">
        {arch_tab_html}
    </div>

    <!-- 3. 실전 4대 종가베팅/매도 가이드 (기본 접힘 아코디언 · 날짜 배지 파싱 앵커 보존) -->
    <details class="category-group guide-accordion">
        <summary class="cat-header">
            <div class="cat-header-left">
                <span class="cat-title">⏱️ 실전 4대 트레이딩 라이프사이클 가이드</span>
                <span class="cat-sub">07:40 NXT · 08:40 정규장 · 15:10 종가 · 19:40 야간 대응 전략</span>
            </div>
            <div class="cat-header-right">
                <span style="font-size: 0.78rem; font-weight: 700; color: #38bdf8; background: rgba(56, 189, 248, 0.12); padding: 3px 10px; border-radius: 10px; border: 1px solid rgba(56, 189, 248, 0.3);">📅 {guide_date_badge}</span>
                <span class="cat-toggle-pill"><span class="cat-toggle-open">펼쳐보기</span><span class="cat-toggle-close">접기</span> <span class="cat-chevron">▾</span></span>
            </div>
        </summary>
        <div class="guide-accordion-body">
            <div style="font-size: 0.82rem; color: #9ca3af; margin-bottom: 12px;">
                💡 <b>{guide_date_label}</b> 기준 장전 매도(07:40/08:40)부터 장마감 종가베팅(15:10/19:40)까지 4대 시간대별 실시간 대응 전략입니다.
            </div>
            <div class="tabs">
                <button class="tab-btn{t0_act}" onclick="showGuide('g0740', this)">🌅 07:40 NXT 매도</button>
                <button class="tab-btn{t1_act}" onclick="showGuide('g0840', this)">🌅 08:40 정규장 매도</button>
                <button class="tab-btn{t2_act}" onclick="showGuide('g1510', this)">🎯 15:10 정규장 종가베팅</button>
                <button class="tab-btn{t3_act}" onclick="showGuide('g1940', this)">🎯 19:40 NXT 최종 종가베팅</button>
            </div>
            <div id="guide-box" class="guide-content"></div>
        </div>
    </details>

    <!-- 3. 핵심 공시 레이더 (실적 · 자사주/소각 · IR 카테고리 분리) -->
    <div id="rec-disclosure-container" class="rec-container" style="display: none;">
    <div class="section-title">
        <span>📢 핵심 공시 레이더 (실적 · 자사주/소각 · IR)</span>
    </div>
    <div style="font-size: 0.8rem; color: #9ca3af; margin-top: -8px; margin-bottom: 16px;">
        💡 <b>⭐ 배지 및 🔥 소각</b>은 알고리즘이 '어닝서프라이즈(+10% 초과)', '흑자전환', '100억 이상 대규모 자사주 취득', '주식 소각' 등 강력한 주주환원 모멘텀을 자동 포착한 공시입니다.
    </div>

    <!-- 카테고리 필터 탭 -->
    <div class="disclosure-nav">
        <button class="disc-tab active" onclick="filterDisclosures('all', this)">
            🌐 전체 공시 <span class="tab-count">{total_disc_count}</span>
        </button>
        <button class="disc-tab" onclick="filterDisclosures('earnings', this)">
            📈 실적 발표 <span class="tab-count count-green">{earnings_count}</span>
        </button>
        <button class="disc-tab" onclick="filterDisclosures('buyback', this)">
            🔥 자사주·소각 <span class="tab-count count-gold">{buyback_count}</span>
        </button>
        <button class="disc-tab" onclick="filterDisclosures('ir', this)">
            🎤 IR 일정 <span class="tab-count count-purple">{ir_count}</span>
        </button>
    </div>

    <!-- 1) 실적 발표 섹션 (기본 접힘) -->
    <details id="section-earnings" class="category-group">
        <summary class="category-header header-green">
            <div class="cat-title">📈 <span>잠정실적 & 어닝 서프라이즈 레이더</span></div>
            <div style="display:flex; align-items:center;"><div class="cat-badge">컨센서스 대비 ±10% 판정 · {earnings_count}건</div><span class="cat-toggle"></span></div>
        </summary>
        <div class="disclosure-grid">
            {earnings_html or "<div class='empty-card'>최근 24시간 내 등록된 잠정실적 공시가 없습니다.</div>"}
        </div>
    </details>

    <!-- 2) 자사주 취득 & 소각 섹션 (기본 접힘) -->
    <details id="section-buyback" class="category-group">
        <summary class="category-header header-gold">
            <div class="cat-title">🔥 <span>대규모 자사주 취득 & 주식 소각 레이더</span></div>
            <div style="display:flex; align-items:center;"><div class="cat-badge">주주환원 · 100억+ 또는 소각 · {buyback_count}건</div><span class="cat-toggle"></span></div>
        </summary>
        <div class="disclosure-grid">
            {buyback_html or "<div class='empty-card'>최근 24시간 내 등록된 대규모 자사주 취득(100억+) 또는 주식 소각 공시가 없습니다.</div>"}
        </div>
    </details>

    <!-- 3) IR 일정 섹션 (기본 접힘) -->
    <details id="section-ir" class="category-group">
        <summary class="category-header header-purple">
            <div class="cat-title">🎤 <span>실적발표 및 기업설명회(IR) 일정 레이더</span></div>
            <div style="display:flex; align-items:center;"><div class="cat-badge">개최 일시 · 대상 · 방식 · {ir_count}건</div><span class="cat-toggle"></span></div>
        </summary>
        <div class="disclosure-grid">
            {ir_html or "<div class='empty-card'>최근 24시간 내 등록된 IR 일정 공시가 없습니다.</div>"}
        </div>
    </details>
    </div>

    <footer>
        비니stock 자동화 시스템 • 100% 무료 GitHub Pages 호스팅 • 매일 자동 업데이트
    </footer>

    <script>
        const guides = {{
            g0740: `{g0740_js}`,
            g0840: `{g0840_js}`,
            g1510: `{g1510_js}`,
            g1940: `{g1940_js}`
        }};

        function showGuide(key, btn) {{
            document.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active'));
            if(btn) btn.classList.add('active');
            const cleanText = guides[key].replace(/<[^>]*>?/gm, '');
            document.getElementById('guide-box').innerText = cleanText;
        }}

        function filterDisclosures(type, btn) {{
            document.querySelectorAll('.disc-tab').forEach(b => b.classList.remove('active'));
            if(btn) btn.classList.add('active');

            const secEarnings = document.getElementById('section-earnings');
            const secBuyback = document.getElementById('section-buyback');
            const secIr = document.getElementById('section-ir');

            if (type === 'all') {{
                secEarnings.style.display = 'block';
                secBuyback.style.display = 'block';
                secIr.style.display = 'block';
            }} else if (type === 'earnings') {{
                secEarnings.style.display = 'block';
                secEarnings.open = true;
                secBuyback.style.display = 'none';
                secIr.style.display = 'none';
            }} else if (type === 'buyback') {{
                secEarnings.style.display = 'none';
                secBuyback.style.display = 'block';
                secBuyback.open = true;
                secIr.style.display = 'none';
            }} else if (type === 'ir') {{
                secEarnings.style.display = 'none';
                secBuyback.style.display = 'none';
                secIr.style.display = 'block';
                secIr.open = true;
            }}
        }}

        // 현재 시간대 맞춤 기본 활성 가이드 탭 로드
        showGuide('{def_guide_key}', document.querySelectorAll('.tab-btn')[{def_guide_idx}]);

        function switchRecTrack(track, btn, scrollToMain) {{
            document.getElementById('rec-disclosure-container').style.display = track === 'disclosure' ? 'block' : 'none';
            document.body.classList.toggle('disclosure-open', track === 'disclosure');
            document.getElementById('rec-pink-container').style.display = track === 'pink' ? 'block' : 'none';
            document.body.classList.toggle('pk-open', track === 'pink');
            if (scrollToMain && (track === 'pink' || isPinkLink())) {{
                history.replaceState(null, '', location.pathname + location.search + (track === 'pink' ? '#tab-pink' : ''));
            }}
            if (track === 'pink' && window.refreshPinkTop) window.refreshPinkTop();
            document.querySelectorAll('.rec-tab').forEach(b => b.classList.remove('active'));
            document.querySelectorAll('.top-nav-pill').forEach(b => {{
                b.classList.toggle('active', b.getAttribute('data-track') === track);
            }});
            if (btn && btn.classList && btn.classList.contains('rec-tab')) {{
                btn.classList.add('active');
            }} else {{
                const matchRec = document.querySelector(`.rec-nav .rec-tab[onclick*="'${{track}}'"]`);
                if (matchRec) matchRec.classList.add('active');
            }}
            document.getElementById('rec-closing-container').style.display = (track === 'closing') ? 'block' : 'none';
            document.getElementById('rec-swing-container').style.display = (track === 'swing') ? 'block' : 'none';
            document.getElementById('rec-breakout-container').style.display = (track === 'breakout') ? 'block' : 'none';
            const condEl = document.getElementById('rec-condition-container');
            if (condEl) condEl.style.display = (track === 'condition') ? 'block' : 'none';
            const pnlEl = document.getElementById('rec-pnl-cal-container');
            if (pnlEl) pnlEl.style.display = (track === 'pnl_cal') ? 'block' : 'none';
            document.getElementById('rec-history-container').style.display = (track === 'history') ? 'block' : 'none';
            document.getElementById('rec-swing-history-container').style.display = (track === 'swing_history') ? 'block' : 'none';
            const pbEl = document.getElementById('rec-playbook-container');
            if (pbEl) pbEl.style.display = (track === 'playbook') ? 'block' : 'none';
            const flowEl = document.getElementById('rec-flow-container');
            if (flowEl) flowEl.style.display = (track === 'flow') ? 'block' : 'none';
            const themeEl = document.getElementById('rec-theme-container');
            if (themeEl) themeEl.style.display = (track === 'theme') ? 'block' : 'none';
            const calEl = document.getElementById('rec-calendar-container');
            if (calEl) calEl.style.display = (track === 'calendar') ? 'block' : 'none';
            const archEl = document.getElementById('rec-arch-container');
            if (archEl) archEl.style.display = (track === 'arch') ? 'block' : 'none';
            if (scrollToMain) {{
                const anc = document.getElementById('rec-main-anchor');
                if (anc) anc.scrollIntoView({{ behavior: 'smooth', block: 'start' }});
            }}
        }}

        function switchPnlMonth(ym, btn) {{
            document.querySelectorAll('.dpnl-mbtn').forEach(b => b.classList.remove('active'));
            if (btn) btn.classList.add('active');
            document.querySelectorAll('.dpnl-month-panel').forEach(p => {{
                p.style.display = (p.id === 'dpnl-m-' + ym) ? 'block' : 'none';
            }});
        }}

        function showPnlDayDetail(dateStr, detailText) {{
            const el = document.getElementById('dpnl-day-detail');
            if (el) el.innerHTML = '<b>📅 ' + dateStr + ' 실전 체결 상세:</b> ' + detailText;
        }}

        function filterFlowSectors(type, btn) {{
            document.querySelectorAll('.tmf-filter-btn').forEach(b => b.classList.remove('active'));
            if (btn) btn.classList.add('active');
            document.querySelectorAll('.tmf-card').forEach(card => {{
                const dir = card.getAttribute('data-direction');
                const stars = card.getAttribute('data-stars') || '';
                if (type === 'all') {{
                    card.style.display = 'flex';
                }} else if (type === 'UP') {{
                    card.style.display = (dir === 'UP') ? 'flex' : 'none';
                }} else if (type === 'DOWN') {{
                    card.style.display = (dir === 'DOWN') ? 'flex' : 'none';
                }} else if (type === 'STAR') {{
                    card.style.display = (stars.indexOf('⭐️⭐️') !== -1) ? 'flex' : 'none';
                }}
            }});
        }}

        function isPinkLink() {{
            return ['#tab-pink','#tab-pink-top10'].includes(window.location.hash);
        }}
        function openPinkLink() {{
            if (!isPinkLink()) return;
            if (window.location.hash === '#tab-pink-top10') document.getElementById('pink-top-panel').open = true;
            switchRecTrack('pink', null, false);
            document.getElementById('rec-pink-container').scrollIntoView({{block: 'start'}});
        }}
        window.addEventListener('hashchange', openPinkLink);
        if (isPinkLink()) {{
            document.addEventListener('DOMContentLoaded', openPinkLink, {{once:true}});
            // 새로고침 위치 복원 및 웹폰트 적용 후에도 조회 시각을 보인다. 사용자가 이동했다면 그대로 둔다.
            let moved = false;
            for (const type of ['pointerdown', 'wheel', 'keydown', 'touchstart']) {{
                window.addEventListener(type, () => {{ moved = true; }}, {{once:true, passive:true}});
            }}
            window.addEventListener('pageshow', async () => {{
                if (document.fonts) await document.fonts.ready;
                requestAnimationFrame(() => {{
                    if (!moved && isPinkLink() && document.body.classList.contains('pk-open')) {{
                        document.getElementById('rec-pink-container').scrollIntoView({{block:'start'}});
                    }}
                }});
            }}, {{once:true}});
        }} else if (window.location.hash === '#tab-flow') {{
            const flowTab = document.querySelector('.rec-tab.tab-rose');
            if (flowTab) switchRecTrack('flow', flowTab);
        }} else if (window.location.hash === '#tab-condition') {{
            const condTab = document.querySelector('.rec-tab.tab-cyan');
            if (condTab) switchRecTrack('condition', condTab);
        }} else if (window.location.hash === '#tab-calendar') {{
            const calTab = document.querySelector('.rec-tab.tab-teal');
            if (calTab) switchRecTrack('calendar', calTab);
        }}

        function filterPlaybook(cat, btn) {{
            document.querySelectorAll('.pb-filter-btn').forEach(b => b.classList.remove('active'));
            if (btn) btn.classList.add('active');
            document.querySelectorAll('.pb-card').forEach(card => {{
                const c = card.getAttribute('data-pb-cat');
                card.style.display = (cat === 'all' || c === cat) ? 'flex' : 'none';
            }});
        }}

        // 시가총액 필터
        function filterByMarcap(type, btn) {{
            document.querySelectorAll('.mfilter-btn').forEach(b => b.classList.remove('active'));
            if (btn) btn.classList.add('active');
            document.querySelectorAll('.rec-card:not(.pb-card)').forEach(card => {{
                const marcap = parseFloat(card.getAttribute('data-marcap') || '0');
                const eok = marcap / 1e8;
                if (type === 'all') {{
                    card.style.display = 'flex';
                }} else if (type === 'large') {{
                    card.style.display = (eok >= 10000) ? 'flex' : 'none';
                }} else if (type === 'mid') {{
                    card.style.display = (eok >= 3000 && eok < 10000) ? 'flex' : 'none';
                }} else if (type === 'small') {{
                    card.style.display = (eok < 3000) ? 'flex' : 'none';
                }}
            }});
        }}

        // 실시간 새로고침 (캐시 무시 강제 요청)
        function refreshDashboardNow() {{
            const btns = document.querySelectorAll('.refresh-btn, .risk-quick-refresh-btn');
            btns.forEach(b => {{
                b.innerHTML = '🔄 <span class="spin">동기화 중...</span>';
                b.disabled = true;
            }});
            const url = window.location.pathname + '?nocache=' + Date.now();
            fetch(url, {{ cache: 'no-store' }})
                .then(() => {{
                    window.location.href = url;
                }})
                .catch(() => {{
                    window.location.reload();
                }});
        }}

        // 클라우드 모달 열기/닫기 (PC 전용 관리자 비밀번호 잠금 보호)
        // 보안: 공개 페이지에 PNL_CAL_PASSWORD 해시 노출 금지 (무솔트 SHA-256 오프라인 대입 위험) — 실행 권한은 GitHub 토큰으로 보호
        const _CLOUD_LOCK_HASH = "";
        async function openCloudModal() {{
            if (window.innerWidth <= 640) return;
            if (_CLOUD_LOCK_HASH && sessionStorage.getItem('binistock_cloud_unlocked') !== _CLOUD_LOCK_HASH) {{
                const pw = prompt('🔒 관리자 전용 기능입니다. 비밀번호를 입력하세요:');
                if (!pw) return;
                const buf = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(pw.trim()));
                const hex = Array.from(new Uint8Array(buf)).map(b => b.toString(16).padStart(2, '0')).join('');
                if (hex !== _CLOUD_LOCK_HASH) {{
                    alert('❌ 비밀번호가 일치하지 않습니다.');
                    return;
                }}
                sessionStorage.setItem('binistock_cloud_unlocked', _CLOUD_LOCK_HASH);
            }}
            const m = document.getElementById('cloud-modal');
            if (m) m.style.display = 'flex';
            const saved = localStorage.getItem('binistock_gh_token');
            const inp = document.getElementById('gh-token-input');
            if (saved && inp) {{
                inp.value = saved;
                const status = document.getElementById('token-status');
                if (status) {{
                    status.style.color = '#34d399';
                    status.innerHTML = '✅ 이 기기에 토큰이 저장되어 있습니다. 바로 <b>[🚀 즉시 실행]</b>만 누르세요!';
                }}
            }}
        }}

        function closeCloudModal() {{
            const m = document.getElementById('cloud-modal');
            if (m) m.style.display = 'none';
        }}

        // GitHub Actions Workflow Dispatch 실행 (모바일 / 외부 PC용)
        function saveAndTriggerWorkflow() {{
            const inp = document.getElementById('gh-token-input');
            const status = document.getElementById('token-status');
            const token = inp ? inp.value.trim() : '';
            if (!token) {{
                if (status) {{
                    status.style.color = '#f87171';
                    status.innerText = '❌ GitHub 토큰을 입력해 주세요. (또는 방법 1을 이용하세요)';
                }}
                return;
            }}
            localStorage.setItem('binistock_gh_token', token);
            if (status) {{
                status.style.color = '#60a5fa';
                status.innerHTML = '⏳ 깃허브 클라우드 서버에 실시간 재분석 요청을 전송 중...';
            }}

            fetch('https://api.github.com/repos/parkseungbin1/binistock/actions/workflows/deploy-web.yml/dispatches', {{
                method: 'POST',
                headers: {{
                    'Accept': 'application/vnd.github.v3+json',
                    'Authorization': 'token ' + token,
                    'Content-Type': 'application/json'
                }},
                body: JSON.stringify({{ ref: 'main' }})
            }})
            .then(res => {{
                if (res.status === 204 || res.ok) {{
                    if (status) {{
                        status.style.color = '#34d399';
                        status.innerHTML = '🚀 <b>성공!</b> 클라우드에서 실시간 재분석이 시작되었습니다. (약 1분 후 최신 데이터가 자동 반영됩니다)';
                    }}
                    setTimeout(() => {{ refreshDashboardNow(); }}, 60000);
                }} else {{
                    return res.json().then(data => {{
                        throw new Error(data.message || '인증 실패 (권한 부족 또는 잘못된 토큰)');
                    }});
                }}
            }})
            .catch(err => {{
                if (status) {{
                    status.style.color = '#f87171';
                    status.innerText = '❌ 실행 실패: ' + err.message + ' (방법 1 링크를 직접 이용해 보세요)';
                }}
            }});
        }}

        // 테마 (다크/라이트) 관리
        function initTheme() {{
            const saved = localStorage.getItem('binistock_theme');
            if (saved === 'light') {{
                document.documentElement.setAttribute('data-theme', 'light');
                const tText = document.getElementById('theme-btn-text');
                if (tText) tText.innerText = '다크모드';
            }}
        }}
        function toggleTheme() {{
            const current = document.documentElement.getAttribute('data-theme');
            const target = (current === 'light') ? 'dark' : 'light';
            if (target === 'light') {{
                document.documentElement.setAttribute('data-theme', 'light');
                localStorage.setItem('binistock_theme', 'light');
                const tText = document.getElementById('theme-btn-text');
                if (tText) tText.innerText = '다크모드';
            }} else {{
                document.documentElement.removeAttribute('data-theme');
                localStorage.setItem('binistock_theme', 'dark');
                const tText = document.getElementById('theme-btn-text');
                if (tText) tText.innerText = '라이트모드';
            }}
        }}
        initTheme();

        // [아이디어 9] 리스크 스코어 × 하프 켈리(Half-Kelly) 시드머니 & 전 종목 매수수량 실시간 계산기
        const AI_RECOMMENDED_PCT = {recommended_invest_pct};
        function initKellySeed() {{
            const savedSeed = localStorage.getItem('binistock_seed_manwon');
            const inp = document.getElementById('seed-money-input');
            if (savedSeed && inp) {{
                inp.value = savedSeed;
            }}
            updateKellyCalculator();
        }}
        function updateKellyCalculator() {{
            const inp = document.getElementById('seed-money-input');
            let seedManwon = inp ? parseFloat(inp.value) : 1000;
            if (isNaN(seedManwon) || seedManwon <= 0) seedManwon = 1000;
            localStorage.setItem('binistock_seed_manwon', seedManwon);

            const totalWon = seedManwon * 10000;
            const investWon = Math.round(totalWon * (AI_RECOMMENDED_PCT / 100.0));
            const cashWon = totalWon - investWon;
            const perStockWon = Math.round(investWon / 3.0);
            const maxLossWon = Math.round(perStockWon * 0.02);

            const fmtMan = (w) => Math.round(w / 10000).toLocaleString() + '만원 (' + w.toLocaleString() + '원)';
            const elTotal = document.getElementById('kelly-total-invest');
            const elCash = document.getElementById('kelly-cash-reserve');
            const elPer = document.getElementById('kelly-per-stock');
            const elLoss = document.getElementById('kelly-max-loss');

            if (elTotal) elTotal.innerText = fmtMan(investWon);
            if (elCash) elCash.innerText = fmtMan(cashWon);
            if (elPer) elPer.innerText = Math.round(perStockWon / 10000).toLocaleString() + '만원';
            if (elLoss) elLoss.innerText = '-' + maxLossWon.toLocaleString() + '원';

            // 모든 추천 종목 카드의 권장 주문 수량 업데이트
            document.querySelectorAll('.rec-kelly-order-box').forEach(box => {{
                const price = parseFloat(box.getAttribute('data-price') || '0');
                if (price > 0) {{
                    if (perStockWon <= 0) {{
                        box.innerHTML = `🛡️ <b>시드 연동 권장 주문</b>: <b>0주 (신규 매수 차단 · 현금 100% 보존)</b>`;
                    }} else {{
                        const shares = Math.max(1, Math.floor(perStockWon / price));
                        const actualAmt = shares * price;
                        const expProfit = Math.round(actualAmt * 0.03);
                        const expLoss = Math.round(actualAmt * 0.02);
                        box.innerHTML = `💰 <b>시드 연동 권장 주문</b>: <b>${{shares.toLocaleString()}}주</b> (${{actualAmt.toLocaleString()}}원) | +3% 익절 <b>+${{expProfit.toLocaleString()}}원</b> / -2% 손절 <b>-${{expLoss.toLocaleString()}}원</b>`;
                    }}
                }}
            }});

            // 스윙 What-If 시뮬레이터 표의 시드 연동 열 업데이트
            document.querySelectorAll('.sim-kelly-cell').forEach(cell => {{
                const price = parseFloat(cell.getAttribute('data-price') || '0');
                if (price > 0) {{
                    if (perStockWon <= 0) {{
                        cell.innerHTML = `<span style="color:#9ca3af; font-weight:700;">0주 (차단)</span>`;
                    }} else {{
                        const shares = Math.max(1, Math.floor(perStockWon / price));
                        const actualAmt = shares * price;
                        const p5 = Math.round(actualAmt * 0.05);
                        const l2 = Math.round(actualAmt * 0.02);
                        cell.innerHTML = `<span style="color:#fbbf24; font-weight:700;">${{shares.toLocaleString()}}주</span> <span style="font-size:0.75rem; color:#9ca3af;">(+5%시 <b style="color:#34d399;">+${{p5.toLocaleString()}}원</b> / 손절 <b style="color:#f87171;">-${{l2.toLocaleString()}}원</b>)</span>`;
                    }}
                }}
            }});
        }}
        initKellySeed();

        // 오프라인(서비스워커 저장 화면)이면 노란 띠 표시. HEAD 요청은 서비스워커가 가로채지 않아 실제 연결 여부를 봄
        (function() {{
            var b = document.getElementById('offline-banner');
            if (!b) return;
            var offText = b.textContent;
            var wasOff = false;
            function showOff() {{ wasOff = true; b.textContent = offText; b.style.display = 'block'; b.onclick = null; }}
            function showBack() {{ b.textContent = '🔄 다시 연결됨 — 눌러서 최신 화면으로 새로고침'; b.style.display = 'block'; b.onclick = function() {{ location.reload(); }}; }}
            function probe() {{
                if (navigator.onLine === false) {{ showOff(); return; }}
                fetch('./manifest.json?probe=' + Date.now(), {{ method: 'HEAD', cache: 'no-store' }})
                    .then(function() {{ if (wasOff) showBack(); else b.style.display = 'none'; }})
                    .catch(showOff);
            }}
            window.addEventListener('offline', showOff);
            window.addEventListener('online', probe);
            probe();
        }})();

        // PWA Service Worker 등록
        if ('serviceWorker' in navigator) {{
            window.addEventListener('load', () => {{
                navigator.serviceWorker.register('./sw.js').catch(() => {{}});
            }});
        }}
    </script>
    <!-- 📱 모바일(≤640px) 전용 하단 고정 5개 탭 (PC에서는 display:none) -->
    <nav class="mobile-bottom-nav" aria-label="모바일 하단 메뉴">
        <button type="button" class="top-nav-pill mob-tab-btn active" data-track="closing" onclick="switchRecTrack('closing', this, true)"><span class="mob-ico">⚡</span><span>종가</span></button>
        <button type="button" class="top-nav-pill mob-tab-btn" data-track="swing" onclick="switchRecTrack('swing', this, true)"><span class="mob-ico">🌊</span><span>스윙</span></button>
        <button type="button" class="top-nav-pill mob-tab-btn" data-track="pink" onclick="switchRecTrack('pink', this, true)"><span class="mob-ico">🌸</span><span>분홍봉</span></button>
        <button type="button" class="top-nav-pill mob-tab-btn" data-track="condition" onclick="switchRecTrack('condition', this, true)"><span class="mob-ico">🎯</span><span>조건식</span></button>
        <button type="button" class="top-nav-pill mob-tab-btn" data-track="calendar" onclick="switchRecTrack('calendar', this, true)"><span class="mob-ico">🗓️</span><span>일정</span></button>
    </nav>
    <script>{live_js}</script>
</body>
</html>
"""
    # 저장 디렉토리 (dist/)
    import shutil
    out_dir = Path(__file__).parent / "dist"
    out_dir.mkdir(exist_ok=True)
    out_file = out_dir / "index.html"
    # 용량 절약(M3): 압축 안 되는 암호문(손익·아키텍처)은 별도 파일로 빼고, 잠금 해제 때만 받음
    import hashlib as _hl_split
    import re as _re_split
    for _var, _fname in (('__DPNL_ENC__', 'dpnl.enc'), ('__ARCH_ENC__', 'arch.enc')):
        _m = _re_split.search(r'window\.' + _var + r' = "([A-Za-z0-9+/=]+)";', html)
        if _m:
            (out_dir / _fname).write_text(_m.group(1), encoding="ascii")
            _ver = _hl_split.sha256(_m.group(1).encode("ascii")).hexdigest()[:10]
            html = html[:_m.start(1)] + f"@./{_fname}?v={_ver}" + html[_m.end(1):]
    out_file.write_text(html, encoding="utf-8")
    (out_dir / 'version.json').write_text(json.dumps({ 'build': build_stamp }), encoding='utf-8')

    # PWA 에셋 dist에 복사
    manifest_src = Path(__file__).parent / "manifest.json"
    if manifest_src.exists():
        shutil.copy(manifest_src, out_dir / "manifest.json")
    sw_src = Path(__file__).parent / "sw.js"
    if sw_src.exists():
        shutil.copy(sw_src, out_dir / "sw.js")
    icons_src = Path(__file__).parent / "icons"   # 앱 아이콘 (외부 icons8 링크 대신 저장소 보관, 2026-12-12)
    if icons_src.exists():
        shutil.copytree(icons_src, out_dir / "icons", dirs_exist_ok=True)

    print(f"✓ 웹 대시보드 생성 완료: {out_file} ({out_file.stat().st_size} bytes)")
    return out_file


if __name__ == "__main__":
    generate_html()
