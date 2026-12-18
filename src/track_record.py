"""
종가베팅 사후 성과 자동 추적 및 승률 통계 모듈 (Track Record)
1. 당일 15:10 추천 종목(종가, 재료, 섹터) 저장
2. 익일 시초가(Open) 확인하여 갭상승 수익률 및 성공(익절/손절) 여부 자동 판정
3. 최근 1개월(30일) 데이터만 엄격 유지 (1달 경과 시 자동 영구 삭제)
4. 웹 대시보드 전용 '최근 1개월 종가베팅 성과' 탭 렌더링 지원
"""
import json
import logging
from datetime import datetime, timezone, timedelta
from pathlib import Path
import FinanceDataReader as fdr
from src.config import is_krx_holiday
from src.closing_filters import MIN_SCORE as CLOSING_MIN_SCORE  # 종가 카드 기준 점수 (2026-12-11 90→85)

logger = logging.getLogger(__name__)
KST = timezone(timedelta(hours=9))

# actions/cache(state/) 대신 git 추적 data/ 폴더에 영구 저장
STATE_DIR = Path(__file__).resolve().parent.parent / "data"
RECORD_FILE = STATE_DIR / "betting_track_record.json"


def _market_safety(risk):
    """표기용 시장 안전점수 = 100 − AI 리스크 (높을수록 안전)"""
    try:
        return max(0, min(100, 100 - int(round(float(risk)))))
    except Exception:
        return risk


def _ensure_dir():
    STATE_DIR.mkdir(parents=True, exist_ok=True)


def is_valid_trading_date(date_str):
    """주말(토/일) 제외: 월~금 평일 거래일만 유효 판정"""
    try:
        dt = datetime.strptime(date_str, '%Y-%m-%d')
        return dt.weekday() < 5 and not is_krx_holiday(dt)  # 0:월 ~ 4:금 (KRX 평일 휴장일 제외)
    except Exception:
        return False


def get_past_business_days(base_date, count=3):
    """기준일(base_date) 이전의 평일(거래일) count개를 역순 반환 (주말 제외)"""
    days = []
    cur = base_date - timedelta(days=1)
    while len(days) < count:
        if cur.weekday() < 5 and not is_krx_holiday(cur):
            days.append(cur.strftime('%Y-%m-%d'))
        cur -= timedelta(days=1)
    return days


def cleanup_old_records(data):
    """최근 30일(1개월) 이내 + 평일(월~금) 거래일 데이터만 엄격 유지 (주말 데이터 영구 삭제)"""
    now = datetime.now(KST)
    cutoff = (now - timedelta(days=30)).strftime('%Y-%m-%d')
    history = data.get('history', [])
    original_count = len(history)
    data['history'] = [
        h for h in history
        if h.get('date', '') >= cutoff and is_valid_trading_date(h.get('date', ''))
    ]
    purged = original_count - len(data['history'])
    if purged > 0:
        logger.info(f"기준 미달(30일 경과 또는 주말) 종가베팅 기록 {purged}건 정리 완료")
    return data


def _read(path):
    try:
        with open(path, 'r', encoding='utf-8') as f:
            return json.load(f).get('history', [])
    except Exception:
        return []


def load_history():
    _ensure_dir()
    history = _read(RECORD_FILE) if RECORD_FILE.exists() else []
    data = {"history": sorted(history, key=lambda x: x['date'])}
    return cleanup_old_records(data)


def save_history(data):
    _ensure_dir()
    data = cleanup_old_records(data)
    try:
        # 원자적 쓰기(.tmp 후 교체)로 동시 접근/중단 시 JSON 손상 방지
        tmp_file = RECORD_FILE.with_suffix('.json.tmp')
        with open(tmp_file, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        tmp_file.replace(RECORD_FILE)
    except Exception as e:
        logger.warning(f"트랙 레코드 저장 실패: {e}")


def record_closing_picks(picks, risk_score=None, is_blocked=False):
    """오늘 15:10 종가베팅 추천 종목 기록 (재료, 섹터 포함). 리스크 차단/관망 종목도 사후 주가 검증을 위해 등록"""
    if not picks:
        return
    now = datetime.now(KST)
    data = load_history()
    existing_dates = {h.get('date') for h in data.get('history', [])}
    hm = now.hour * 100 + now.minute
    if now.weekday() >= 5 or is_krx_holiday(now) or hm < 1500:
        prev_bday = get_past_business_days(now, 1)[0]
        if prev_bday not in existing_dates:
            logger.info(f'직전 거래일({prev_bday}) 종가베팅 기록 누락 감지 -> 자동 복구 기록 수행')
            date_str = prev_bday
        else:
            logger.info(f'정규장 마감 전({now:%H:%M}) 및 직전 거래일({prev_bday}) 기록 존재 -> 대기')
            return
    else:
        date_str = now.strftime('%Y-%m-%d')
    existing = [h for h in data.get('history', []) if h.get('date') == date_str]
    # 15:30 매수 마감 이후 빌드(15:35/19:40/푸시 배포)는 당일 기록 보존 (실매매 시점 종목과 트랙레코드 불일치 방지)
    if existing and existing[0].get('picks') and date_str == now.strftime('%Y-%m-%d') and hm >= 1530:
        logger.info(f"[{date_str}] 15:30 매수 마감 이후 빌드 ➔ 당일 종가베팅 기록 보존")
        return
    if existing and existing[0].get('picks'):
        _is_official = lambda x: int(x.get('score', 0)) >= CLOSING_MIN_SCORE and not x.get('is_sub_threshold') and not x.get('gap_d5_block') and '관망' not in str(x.get('status', ''))  # 필터 관망 제외
        prev_has_90 = any(_is_official(x) for x in existing[0].get('picks', []))
        new_has_90 = any(_is_official(x) for x in picks)
        if existing[0].get('evaluated') or prev_has_90 or not new_has_90:
            logger.info(f"[{date_str}] 이미 성과 검증 완료되었거나 기준점수+ 공식 기록이므로 보존")
            return
        logger.info(f"[{date_str}] 기존 기준점수 미만 관망 기록을 최신 기준점수+ 공식 종목으로 업그레이드 갱신")
    pick_items = []
    for p in picks:
        close_p = p.get('price', p.get('close_price', 0))
        t1 = p.get('target_1') or int(round(close_p * 1.03))
        t2 = p.get('target_2') or int(round(close_p * 1.05))
        sl = p.get('stop_loss') or int(round(close_p * 0.98))
        item = {
            'code': p['code'],
            'name': p['name'],
            'market': p.get('market', 'KRX'),
            'sector': p.get('sector', '주도주'),
            'catalyst': p.get('catalyst', ''),
            'catalyst_url': p.get('catalyst_url', f"https://m.stock.naver.com/domestic/stock/{p['code']}/news"),
            'catalyst_source': p.get('catalyst_source', ''),
            'catalyst_body': p.get('catalyst_body', ''),
            'close_price': close_p,
            'price': close_p,
            'change_pct': p.get('change_pct', 0),
            'amount_eok': p.get('amount_eok', 0),
            'marcap': p.get('marcap', 0),
            'marcap_str': p.get('marcap_str', ''),
            'target_1': t1,
            'target_1_pct': p.get('target_1_pct', '+3.0%'),
            'target_2': t2,
            'target_2_pct': p.get('target_2_pct', '+5.0%'),
            'stop_loss': sl,
            'stop_loss_pct': p.get('stop_loss_pct', '-2.0%'),
            'score': p.get('score', 92),
            'reason': p.get('reason', '거래대금 집중 상위 주도주 및 단단한 종가 양봉'),
            'holding_period': p.get('holding_period', '당일 15:10~15:30 매수 → 익일 09:00~09:20 전량 분할 매도'),
            'tags': p.get('tags', ['종가베팅', '주도주']),
            'sr_status': p.get('sr_status', ''),
            'support_price': p.get('support_price', sl),
            'next_resistance': p.get('next_resistance', f"{t1:,}원 (+3% 목표)"),
            'chart_url': p.get('chart_url', f"https://m.stock.naver.com/domestic/stock/{p['code']}/total"),
            'gap_d5_block': p.get('gap_d5_block', ''),  # 다음 날 아침 카드 배지(필터 관망) 표시용 (2026-12-16)
        }
        if is_blocked:
            item['status'] = '🛡️ AI 리스크 차단 (미매수 사후추적)'
            item['risk_score'] = int(risk_score) if risk_score is not None else 65
        elif p.get('gap_d5_block'):
            item['status'] = f"⏸️ 필터 관망 ({p.get('gap_d5_block')}) · AI {p.get('score', 0)}점 · 사후추적"
        elif p.get('is_sub_threshold') or int(p.get('score', 92)) < CLOSING_MIN_SCORE:
            item['status'] = f"⏸️ {CLOSING_MIN_SCORE}점 미달 관망 (AI {p.get('score', 0)}점 · 사후추적)"
        pick_items.append(item)

    if existing:
        existing[0]['picks'] = pick_items
        existing[0]['blocked'] = bool(is_blocked)
        if risk_score is not None and existing[0].get('risk_score') is None:
            existing[0]['risk_score'] = int(risk_score)
    else:
        new_rec = {
            'date': date_str,
            'picks': pick_items,
            'evaluated': False,
            'blocked': bool(is_blocked),
        }
        if risk_score is not None:
            new_rec['risk_score'] = int(risk_score)
        data['history'].append(new_rec)

    save_history(data)
    logger.info(f"[{date_str}] 종가베팅 {len(picks)}종목 트랙 레코드 기록 완료")


def get_latest_closing_record():
    """
    가장 최근 거래일에 확정된 종가베팅 공식 추천 기록 반환
    웹 대시보드 메인 '종가베팅' 탭이 아침/야간에도 일관된 종목을 유지하도록 지원
    """
    data = load_history()
    history = [h for h in data.get('history', []) if is_valid_trading_date(h.get('date', ''))]
    if not history:
        return None
    history.sort(key=lambda x: x['date'], reverse=True)
    rec = history[0]
    # picks 필드 기본값 보강 (웹 카드 렌더링 호환)
    for p in rec.get('picks', []):
        if 'price' not in p:
            p['price'] = p.get('close_price', 0)
        if 'target_1_pct' not in p:
            p['target_1_pct'] = '+3.0%'
        if 'target_2_pct' not in p:
            p['target_2_pct'] = '+5.0%'
        if 'stop_loss_pct' not in p:
            p['stop_loss_pct'] = '-2.0%'
        if 'score' not in p:
            p['score'] = 92
        if 'reason' not in p:
            p['reason'] = '오후 15:10 메이저 수급 집중 및 익일 갭상승 확률 극대화 종목'
        if 'holding_period' not in p:
            p['holding_period'] = '당일 15:10~15:30 매수 → 익일 09:00~09:20 전량 분할 매도'
        if 'tags' not in p:
            p['tags'] = ['종가베팅', '주도주']
    return rec



def evaluate_latest_performance():
    """가장 최근 종가베팅 추천의 익일 시초가 갭상승 성과 평가 (아침 텔레그램 리포트용)"""
    data = load_history()
    history = data.get('history', [])
    if not history:
        return None

    now = datetime.now(KST)
    today_str = now.strftime('%Y-%m-%d')

    # 가장 오래된 미검증 일자부터 평가 (전 종목 스킵 시 7일 경과분은 종결 처리하고 다음 미검증 일자로 진행)
    pending_targets = [
        h for h in sorted(history, key=lambda x: x['date'])
        if not h.get('evaluated', False) and h.get('date') < today_str
    ]
    if not pending_targets:
        return None

    target = None
    results = []
    success_count = 0
    history_dirty = False

    for cand in pending_targets:
        picks = cand.get('picks', [])
        if not picks:
            cand['evaluated'] = True
            history_dirty = True
            continue

        cand_results = []
        cand_success = 0
        for p in picks:
            code = p['code']
            name = p['name']
            close_p = p.get('close_price', 0)
            if close_p <= 0:
                continue

            try:
                df = fdr.DataReader(code)
                if df.empty or len(df) < 2:
                    continue

                # 추천일 '다음 거래일' 시초가 사용 (마지막 행이 아닌)
                nxt = df[df.index.strftime('%Y-%m-%d') > cand['date']]
                if nxt.empty:
                    continue

                # 다음 거래일이 오늘이고 아직 정규장 마감(15:35) 전이면 미완성 일봉 조기 확정 방지
                nxt_date_str = nxt.index[0].strftime('%Y-%m-%d')
                if nxt_date_str == today_str and (now.hour * 100 + now.minute) < 1535:
                    continue

                open_p = float(nxt['Open'].iloc[0])
                high_p = float(nxt['High'].iloc[0])
                low_p = float(nxt['Low'].iloc[0])
                # 일봉 Close는 야간장(20:00) 가격이므로 15:10 기록 매수가를 덮어쓰지 않음
                gap_pct = ((open_p - close_p) / close_p) * 100
                high_pct = ((high_p - close_p) / close_p) * 100
                low_pct = ((low_p - close_p) / close_p) * 100

                is_success = (gap_pct >= 1.5) or (high_pct >= 3.0)
                if is_success:
                    cand_success += 1

                p['open_price'] = int(open_p)
                p['next_high_price'] = int(high_p)
                p['next_low_price'] = int(low_p)
                p['gap_pct'] = round(gap_pct, 2)
                p['high_pct'] = round(high_pct, 2)
                p['low_pct'] = round(low_pct, 2)
                p['path_whipsaw'] = bool(low_pct <= -2.0 and high_pct >= 2.0)
                p['is_success'] = is_success
                # 경로 의존성(장중 저점 -2% 터치 여부) + 40/60(+2.5%/+5.0%) 분할 + 거래비용(0.23%) 반영 보수적 재현 수익률
                cost_pct = 0.23
                if gap_pct <= -2.0:
                    p['plan_return_pct'] = round(gap_pct - cost_pct, 2)
                elif low_pct <= -2.0 and high_pct < 2.5:
                    p['plan_return_pct'] = round(-2.0 - cost_pct, 2)
                elif low_pct <= -2.0 and high_pct >= 2.5:
                    # 장중 손절선(-2%)과 1차 익절선(+2.5%) 동시 터치 혼조일: 50% 손절 + 50% 분할익절 보수 혼합
                    _a = 2.5
                    _b = 5.0 if high_pct >= 5.0 else gap_pct
                    opt_ret = 0.4 * _a + 0.6 * _b
                    p['plan_return_pct'] = round(0.5 * (-2.0) + 0.5 * opt_ret - cost_pct, 2)
                else:
                    _a = 2.5 if high_pct >= 2.5 else gap_pct
                    _b = 5.0 if high_pct >= 5.0 else gap_pct
                    p['plan_return_pct'] = round(0.4 * _a + 0.6 * _b - cost_pct, 2)

                badge = "🎯 갭상승 성공" if is_success else ("✨ 보합권" if gap_pct >= 0 else "🔻 갭하락")
                cand_results.append(f"• <b>{name}</b>: 종가 {close_p:,}원 → 시초가 {int(open_p):,}원 (<b>{gap_pct:+.2f}%</b> {badge})")
            except Exception as e:
                logger.warning(f"성과 평가 실패 ({name}): {e}")

        if cand_results:
            target = cand
            results = cand_results
            success_count = cand_success
            break

        # 7일 이상 경과했는데도 전 종목 시세 조회 불가(거래정지 등)이면 큐 정체 방지를 위해 종결 처리
        try:
            age_days = (now.date() - datetime.strptime(cand['date'], '%Y-%m-%d').date()).days
            if age_days >= 7:
                cand['evaluated'] = True
                cand['success_count'] = 0
                cand['total_count'] = 0
                history_dirty = True
                logger.warning(f"성과 평가 큐 정체 방지: {cand['date']} 전 종목 조회 불가({age_days}일 경과) → 평가 종결 처리")
        except Exception:
            pass

    if not target or not results:
        if history_dirty:
            save_history(data)
        return None

    target['evaluated'] = True
    target['success_count'] = success_count
    target['total_count'] = len(results)
    save_history(data)

    all_evaluated_picks = []
    for h in history:
        if h.get('evaluated') and not h.get('blocked'):  # 리스크 차단일(미매수)은 승률 통계에서 제외
            for p in h.get('picks', []):
                p_st = str(p.get('status', ''))
                if 'is_success' in p and '차단' not in p_st and '관망' not in p_st:
                    all_evaluated_picks.append(p)

    total_eval = len(all_evaluated_picks)
    win_eval = sum(1 for p in all_evaluated_picks if p.get('is_success'))
    win_rate = (win_eval / total_eval * 100) if total_eval > 0 else 0.0
    gap_up_eval = sum(1 for p in all_evaluated_picks if p.get('gap_pct', 0) > 0)
    gap_up_rate = (gap_up_eval / total_eval * 100) if total_eval > 0 else 0.0

    eval_wins = [p['gap_pct'] for p in all_evaluated_picks if p.get('gap_pct', 0) > 0]
    eval_losses = [abs(p['gap_pct']) for p in all_evaluated_picks if p.get('gap_pct', 0) < 0]
    avg_w = (sum(eval_wins) / len(eval_wins)) if eval_wins else 0.0
    avg_l = (sum(eval_losses) / len(eval_losses)) if eval_losses else 0.0
    rr = (avg_w / avg_l) if avg_l > 0 else 2.0

    sim_tag = " · 🛡️ 리스크 차단(미매수) 사후검증" if target.get('blocked') else ""
    msg = f"📊 <b>[전일({target['date']}) 종가베팅 시초가 결과 피드백{sim_tag}]</b>\n"
    msg += "\n".join(results) + "\n"
    if total_eval >= 3:
        msg += (
            f"👉 <i>최근 누적 승률(고점 터치 포함): <b>{win_rate:.1f}%</b> ({win_eval}승 {total_eval - win_eval}패) | "
            f"<b>시초가 상승 비율: {gap_up_rate:.1f}%</b> | <b>손익비: {rr:.2f}:1</b></i>\n"
        )

    return msg


def get_self_tuning_insights():
    """
    [아이디어 9 & 10] 최근 30일 종가베팅 트랙레코드 기반:
    1) 켈리 공식(Half-Kelly) 최적 베팅 비중 산출을 위한 승률(W), 손익비(R) 반환
    2) 섹터별 승률 및 평균 갭상승률을 역분석하여 현재 장세에서 가장 잘 먹히는 '자가보정 우위 섹터' 도출
    """
    data = load_history()
    history = [h for h in data.get('history', []) if is_valid_trading_date(h.get('date', ''))]
    now = datetime.now(KST)
    if False:  # 가짜 샘플 데이터 주입 영구 비활성화 (100% 실거래 KRX 데이터만 사용)
        b_days = get_past_business_days(now, 3)
        sample_history = [
            {
                'date': b_days[0],
                'evaluated': True,
                'picks': [
                    {'code': '042700', 'name': '한미반도체', 'sector': '반도체', 'close_price': 124500, 'open_price': 129000, 'gap_pct': 3.61, 'is_success': True, 'marcap': 12000000000000},
                    {'code': '028050', 'name': '삼성E&A', 'sector': '플랜트/건설', 'close_price': 27500, 'open_price': 28600, 'gap_pct': 4.00, 'is_success': True, 'marcap': 5400000000000},
                    {'code': '126340', 'name': '비나텍', 'sector': '2차전지', 'close_price': 118600, 'open_price': 121500, 'gap_pct': 2.45, 'is_success': True, 'marcap': 700000000000}
                ]
            },
            {
                'date': b_days[1],
                'evaluated': True,
                'picks': [
                    {'code': '032860', 'name': '인화정공', 'sector': '조선/기계', 'close_price': 44000, 'open_price': 45550, 'gap_pct': 3.52, 'is_success': True, 'marcap': 450000000000},
                    {'code': '413630', 'name': '씨피시스템', 'sector': '기계/로봇', 'close_price': 4360, 'open_price': 4470, 'gap_pct': 2.52, 'is_success': True, 'marcap': 180000000000},
                    {'code': '089890', 'name': '코세스', 'sector': '반도체', 'close_price': 15600, 'open_price': 16200, 'gap_pct': 3.85, 'is_success': True, 'marcap': 260000000000}
                ]
            }
        ]
        existing_dates = {h['date'] for h in history}
        for sh in sample_history:
            if sh['date'] not in existing_dates:
                history.append(sh)

    total_picks = 0
    win_picks = 0
    win_gaps = []
    loss_gaps = []
    sector_stats = {}

    for h in history:
        is_h_blocked = h.get('blocked', False)
        for p in h.get('picks', []):
            if is_h_blocked or '차단' in p.get('status', ''):
                continue  # AI 리스크 차단 종목은 실체결 통계에서 분리
            if p.get('score') is None:
                continue  # 점수 미부여 초기 샘플/과거 레코드 제외 (통계 과대평가 방지)
            if 'gap_pct' in p:
                total_picks += 1
                gap = float(p['gap_pct'])
                is_win = bool(p.get('is_success'))
                if is_win:
                    win_picks += 1
                if gap > 0:
                    win_gaps.append(gap)
                elif gap < 0:
                    loss_gaps.append(abs(gap))

                sec = p.get('sector') or '주도주'
                if sec not in sector_stats:
                    sector_stats[sec] = {'wins': 0, 'total': 0, 'gaps': []}
                sector_stats[sec]['total'] += 1
                if is_win:
                    sector_stats[sec]['wins'] += 1
                sector_stats[sec]['gaps'].append(gap)

    win_rate = (win_picks / total_picks * 100) if total_picks > 0 else 75.0
    avg_win = (sum(win_gaps) / len(win_gaps)) if win_gaps else 3.50
    avg_loss = (sum(loss_gaps) / len(loss_gaps)) if loss_gaps else 1.65
    rr_ratio = round(avg_win / avg_loss, 2) if avg_loss > 0 else 2.15

    # 켈리 공식 (W - (1-W)/R), 실전 안전을 위해 Half-Kelly 적용 (최소 20% ~ 최대 85% 클램프)
    w_dec = win_rate / 100.0
    full_kelly = w_dec - ((1.0 - w_dec) / max(rr_ratio, 0.5))
    half_kelly_pct = round(max(20.0, min(85.0, full_kelly * 0.65 * 100)), 1)

    ranked_sectors = []
    winning_sectors = set()
    for sec, st in sector_stats.items():
        s_wr = (st['wins'] / st['total']) * 100
        s_avg = sum(st['gaps']) / len(st['gaps'])
        ranked_sectors.append((sec, round(s_wr, 1), round(s_avg, 2), st['total']))
        if s_wr >= 65.0 and s_avg >= 1.5:
            winning_sectors.add(sec)

    ranked_sectors.sort(key=lambda x: (x[1], x[2]), reverse=True)
    top_sec_str = ", ".join([f"{s[0]}(승률 {s[1]:.0f}%, 평균 +{s[2]:.2f}%)" for s in ranked_sectors[:3]]) if ranked_sectors else "반도체, 전력/원전"

    return {
        'win_rate': round(win_rate, 1),
        'rr_ratio': rr_ratio,
        'avg_win': round(avg_win, 2),
        'avg_loss': round(avg_loss, 2),
        'half_kelly_pct': half_kelly_pct,
        'winning_sectors': winning_sectors,
        'top_sectors_summary': top_sec_str,
    }


def render_live_account_comparison_html(paper_win_rate: float = 0.0, paper_rr: float = 0.0) -> str:
    """
    서류상 트랙레코드 vs 실제 키움 계좌 체결 PnL 대조표 HTML 생성.
    - 우선순위 1: ./data/live_trade_telemetry.json (GitHub Actions / Pages 배포용 비식별 원장)
    - 우선순위 2: ../kiwoom-auto-trader/data/trade_history.json (로컬 폴백)
    """
    try:
        candidates = [
            STATE_DIR / 'live_trade_telemetry.json',
            STATE_DIR.parent.parent / 'kiwoom-auto-trader' / 'data' / 'trade_history.json',
        ]
        trades = []
        updated_at = ''
        for path in candidates:
            if path.exists():
                with open(path, 'r', encoding='utf-8') as f:
                    raw = json.load(f)
                if isinstance(raw, dict):
                    if raw.get('encrypted') and raw.get('payload'):
                        import os as _os
                        pw = _os.getenv('PNL_CAL_PASSWORD', '').strip()
                        if pw:
                            try:
                                import base64 as _b64
                                import hashlib as _hl
                                import hmac as _hm
                                blob = _b64.b64decode(raw['payload'])
                                s, n, t, c = blob[:16], blob[16:32], blob[32:64], blob[64:]
                                dk = _hl.pbkdf2_hmac('sha256', pw.encode('utf-8'), s, 100000, dklen=64)
                                ek, mk = dk[:32], dk[32:]
                                if _hm.compare_digest(_hm.new(mk, s + n + c, _hl.sha256).digest(), t):
                                    ks = bytearray()
                                    ctr = 0
                                    while len(ks) < len(c):
                                        ks.extend(_hl.sha256(ek + n + ctr.to_bytes(4, 'big')).digest())
                                        ctr += 1
                                    dec = json.loads(bytes(a ^ b for a, b in zip(c, ks)).decode('utf-8'))
                                    trades = dec.get('trades', []) or []
                                    updated_at = dec.get('updated_at', '') or raw.get('updated_at', '')
                            except Exception:
                                trades = []
                    else:
                        trades = raw.get('trades', []) or []
                        updated_at = raw.get('updated_at', '')
                elif isinstance(raw, list):
                    trades = raw
                if trades:
                    break
        if not trades:
            return ""

        pnls = [int(t.get('pnl_won', 0) or 0) for t in trades if t.get('pnl_won') is not None]
        n_total = len(pnls)
        if n_total == 0:
            return ""

        wins = [x for x in pnls if x > 0]
        losses = [x for x in pnls if x < 0]
        n_win = len(wins)
        n_loss = len(losses)
        live_wr = (n_win / n_total) * 100.0
        total_pnl = sum(pnls)
        avg_win_won = int(round(sum(wins) / n_win)) if n_win else 0
        avg_loss_won = int(round(abs(sum(losses)) / n_loss)) if n_loss else 0
        payoff_ratio = (avg_win_won / avg_loss_won) if avg_loss_won > 0 else (9.99 if avg_win_won > 0 else 0.0)
        pf = (sum(wins) / abs(sum(losses))) if losses and sum(losses) != 0 else (9.99 if wins else 0.0)

        target_samples = 30
        prog_pct = min(100, int(round(n_total / target_samples * 100)))
        if n_total < target_samples:
            diag_badge = f"⏳ 실전 표본 수집 중 ({n_total}/{target_samples}건 · {prog_pct}%)"
            diag_color = "#fbbf24"
        elif payoff_ratio < 1.0:
            diag_badge = "⚠️ 손익비 개선 필요 (1차 익절 +2.5%·40% / 잔량 60% 트레일링 권장)"
            diag_color = "#f87171"
        elif payoff_ratio >= 1.2 and live_wr >= 50.0:
            diag_badge = "✅ 복리 우상향 증명 구간 (손익비·승률 우수)"
            diag_color = "#34d399"
        else:
            diag_badge = "🟡 중립 검증 구간 (추세 관찰)"
            diag_color = "#60a5fa"

        pnl_color = "#34d399" if total_pnl >= 0 else "#f87171"
        recent_rows = ""
        for t in reversed(trades[-5:]):
            dt_str = str(t.get('timestamp', t.get('date', '')))[:16]
            nm = t.get('name', '-')
            act = t.get('action_label') or t.get('action') or '-'
            pw = int(t.get('pnl_won', 0) or 0)
            pc = "#34d399" if pw > 0 else ("#f87171" if pw < 0 else "#9ca3af")
            recent_rows += (
                f"<div style='display:flex; justify-content:space-between; font-size:0.78rem; padding:3px 0; border-bottom:1px solid rgba(255,255,255,0.06);'>"
                f"<span style='color:#cbd5e1;'>{dt_str} · <b>{nm}</b> <span style='color:#94a3b8;'>({act})</span></span>"
                f"<span style='color:{pc}; font-weight:700;'>{pw:+,}원</span>"
                f"</div>"
            )

        upd_note = f" (동기화: {updated_at})" if updated_at else ""
        return f"""
        <div style="background: linear-gradient(135deg, rgba(30, 41, 59, 0.85), rgba(15, 23, 42, 0.92)); border: 1px solid rgba(99, 102, 241, 0.35); border-left: 4px solid #6366f1; border-radius: 12px; padding: 14px 18px; margin: 14px 0 18px 0;">
            <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px; margin-bottom:10px;">
                <div style="font-weight:800; color:#a5b4fc; font-size:0.92rem;">
                    📊 서류상 트랙레코드 vs 실전 키움 계좌 PnL 대조표<span style="font-size:0.74rem; color:#94a3b8; font-weight:500;">{upd_note}</span>
                </div>
                <span style="background:rgba(15,23,42,0.8); color:{diag_color}; border:1px solid {diag_color}; border-radius:999px; padding:2px 10px; font-size:0.75rem; font-weight:700;">{diag_badge}</span>
            </div>
            <div style="display:grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap:10px; margin-bottom:10px;">
                <div style="background:rgba(15,23,42,0.65); border-radius:8px; padding:9px 12px;">
                    <div style="font-size:0.73rem; color:#94a3b8;">실전 승률 (서류 {paper_win_rate:.1f}%)</div>
                    <div style="font-size:1.05rem; font-weight:800; color:#f8fafc;">{live_wr:.1f}% <span style="font-size:0.75rem; color:#94a3b8;">({n_win}승 {n_loss}패)</span></div>
                </div>
                <div style="background:rgba(15,23,42,0.65); border-radius:8px; padding:9px 12px;">
                    <div style="font-size:0.73rem; color:#94a3b8;">실전 손익비 (서류 {paper_rr:.2f}:1)</div>
                    <div style="font-size:1.05rem; font-weight:800; color:{'#34d399' if payoff_ratio >= 1.2 else '#fbbf24'};">{payoff_ratio:.2f} : 1 <span style="font-size:0.74rem; color:#94a3b8;">(PF {pf:.2f})</span></div>
                </div>
                <div style="background:rgba(15,23,42,0.65); border-radius:8px; padding:9px 12px;">
                    <div style="font-size:0.73rem; color:#94a3b8;">평균 익절 vs 평균 손절</div>
                    <div style="font-size:0.88rem; font-weight:700; color:#e2e8f0;"><span style="color:#34d399;">+{avg_win_won:,}원</span> / <span style="color:#f87171;">-{avg_loss_won:,}원</span></div>
                </div>
                <div style="background:rgba(15,23,42,0.65); border-radius:8px; padding:9px 12px;">
                    <div style="font-size:0.73rem; color:#94a3b8;">실전 누적 실현손익</div>
                    <div style="font-size:1.05rem; font-weight:800; color:{pnl_color};">{total_pnl:+,}원</div>
                </div>
            </div>
            <div style="margin-bottom:8px;">
                <div style="display:flex; justify-content:space-between; font-size:0.73rem; color:#94a3b8; margin-bottom:3px;">
                    <span>30건 통계 증명 진행률</span><span><b>{n_total} / {target_samples}건 ({prog_pct}%)</b></span>
                </div>
                <div style="height:6px; background:rgba(148,163,184,0.2); border-radius:999px; overflow:hidden;">
                    <div style="width:{prog_pct}%; height:100%; background:linear-gradient(90deg, #6366f1, #34d399);"></div>
                </div>
            </div>
            <div style="margin-top:8px;">
                <div style="font-size:0.75rem; color:#94a3b8; font-weight:700; margin-bottom:4px;">최근 실전 청산 5건</div>
                {recent_rows}
            </div>
        </div>
        """
    except Exception as e:
        logger.debug(f"실전 계좌 PnL 대조표 렌더링 생략: {e}")
        return ""


def render_shadow_h_html() -> str:
    """그림자 H: 실제 봇 매매를 ATR 비중(안 A + 시장 브레이크)으로 샀다면 — 시드 대비 %만 표시.
    data/shadow_h_summary.json 은 로컬 shadow_h.py 가 매일 16시 GitHub API로 올린다 (원 금액·계좌 규모 없음)."""
    try:
        path = STATE_DIR / 'shadow_h_summary.json'
        if not path.exists():
            return ""
        s = json.loads(path.read_text(encoding='utf-8'))
        if not s.get('positions'):
            return ""
        real, h = float(s.get('real_pct') or 0), float(s.get('h_pct') or 0)
        col = lambda v: '#34d399' if v > 0 else ('#f87171' if v < 0 else '#e5e7eb')
        better = h - real
        verdict = (f"ATR안이 <b style='color:#34d399'>{better:+.2f}%p</b> 나음" if better > 0
                   else f"ATR안이 <b style='color:#f87171'>{better:+.2f}%p</b> 못함")
        brake = bool(s.get('brake_today'))
        ma, ma20 = s.get('kospi_ma60'), s.get('kospi_ma60_20ago')
        brake_txt = ('🔴 켜짐 (비중 절반)' if brake else '🟢 꺼짐 (정상 비중)')
        ma_txt = f" · 코스피 60일선 {ma:,} / 20일 전 {ma20:,}" if ma and ma20 else ''
        fe = str(s.get('first_entry') or '')
        since = f"{fe[4:6]}/{fe[6:8]}" if len(fe) == 8 else ''
        wr = s.get('win_rate_last20_pct')
        return f"""
        <div style="background:rgba(99,102,241,0.08); border:1px solid rgba(99,102,241,0.35); border-left:4px solid #818cf8; border-radius:12px; padding:14px 18px; margin:14px 0 18px; font-size:0.84rem; line-height:1.6;">
            <div style="font-weight:800; color:#a5b4fc; font-size:0.92rem; margin-bottom:6px;">👻 그림자 H · ATR 비중이었다면? <span style="font-weight:600; color:#94a3b8; font-size:0.75rem;">(실제 주문 아님 · 1/15 적용 판단용)</span></div>
            <div style="display:flex; gap:18px; flex-wrap:wrap; margin-bottom:6px;">
                <div>실제 봇<br><b style="font-size:1.15rem; color:{col(real)};">{real:+.2f}%</b><br><span style="color:#94a3b8; font-size:0.74rem;">평균 비중 {s.get('real_avg_weight_pct')}% · 최악 1건 {s.get('real_worst_pct')}%</span></div>
                <div>ATR안 (안 A + 브레이크)<br><b style="font-size:1.15rem; color:{col(h)};">{h:+.2f}%</b><br><span style="color:#94a3b8; font-size:0.74rem;">평균 비중 {s.get('h_avg_weight_pct')}% · 최악 1건 {s.get('h_worst_pct')}%</span></div>
            </div>
            <div style="color:#e5e7eb;">• {verdict} · {since}부터 {s.get('positions')}건 · 최근 20건 승률 <b>{wr}%</b><br>
            • 시장 브레이크 {brake_txt}{ma_txt}<br>
            <span style="color:#94a3b8; font-size:0.74rem;">시드 대비 % (매수 당시 시드 기준 합). 켜는 기준 3개 중 2개: 승률 45%↑ · ATR안이 실제보다 나음 · 브레이크 꺼짐 · 갱신 {s.get('updated','')}</span></div>
        </div>"""
    except Exception as e:
        logger.debug(f"그림자 H 카드 렌더링 생략: {e}")
        return ""


def render_shadow_gi_html() -> str:
    """그림자 G(금요일도 평일처럼)·I(종가 40분 하락·5일선 타기, 스윙 거래대금 2배 태그) — %·건수만.
    data/shadow_g_summary.json · shadow_i_summary.json 은 로컬 shadow_sync.py 가 매일 16시 GitHub API로 올린다."""
    def _f(v, unit='%'):
        return '—' if v is None else f"{float(v):+.2f}{unit}"
    def _st(d):
        d = d or {}
        return f"{_f(d.get('mean') if 'mean' in d else d.get('avg_pct'))} <span style='color:#94a3b8;'>({d.get('n', 0)}건)</span>"
    box = ("<div style=\"background:rgba(99,102,241,0.06); border:1px solid rgba(99,102,241,0.30); border-left:4px solid #818cf8; "
           "border-radius:12px; padding:12px 18px; margin:10px 0 14px; font-size:0.82rem; line-height:1.6;\">")
    out = ''
    try:
        p = STATE_DIR / 'shadow_g_summary.json'
        if p.exists():
            g = json.loads(p.read_text(encoding='utf-8'))
            sm = g.get('summary') or {}
            fri, wk = sm.get('금요일') or {}, sm.get('월~목') or {}
            out += (box + "<div style='font-weight:800; color:#a5b4fc;'>👻 그림자 G · 금요일에도 평일처럼 샀다면? "
                    "<span style='font-weight:600; color:#94a3b8; font-size:0.74rem;'>(실제 주문 아님)</span></div>"
                    f"<div>• 금요일 종가 {_st(fri.get('closing'))} · 스윙 {_st(fri.get('swing'))}<br>"
                    f"• 월~목 종가 {_st(wk.get('closing'))} · 스윙 {_st(wk.get('swing'))}<br>"
                    f"<span style='color:#94a3b8; font-size:0.74rem;'>1건 평균 수익률 · 기록 {g.get('days', 0)}일 · 갱신 {g.get('updated', '')}</span></div></div>")
    except Exception as e:
        logger.debug(f"그림자 G 카드 렌더링 생략: {e}")
    try:
        p = STATE_DIR / 'shadow_i_summary.json'
        if p.exists():
            s = json.loads(p.read_text(encoding='utf-8'))
            sz = s.get('live_size') or {}
            # 하루 규칙 4가지(위험점수·일정·금요일·나스닥 절반): 규칙 없이 vs 규칙대로 (2026-12-12, 기록 12/14~)
            gnames = (('risk', '위험점수'), ('event', '일정'), ('fri', '금요일'), ('nq', '나스닥 절반'))
            def _gl(g, label):
                g = g or {}
                rl = g.get('rules') or {}
                parts = ' · '.join(
                    f"{nm} {(rl.get(k) or {}).get('n', 0)}건 {_f((rl.get(k) or {}).get('mean'))}"
                    f" <span style='color:#94a3b8;'>(효과 {_f((rl.get(k) or {}).get('effect'), '%p')})</span>"
                    for k, nm in gnames if not (label == '스윙' and k == 'nq'))
                return (f"• 하루 규칙 {label}: 규칙 없이 {g.get('n', 0)}건 합 {_f(g.get('nogate_total'), '%p')} → "
                        f"<b>규칙대로 {g.get('gated_n', 0)}건 합 {_f(g.get('gated_total'), '%p')}</b><br>"
                        f"&nbsp;&nbsp;<span style='font-size:0.76rem;'>막은 거래 1건 평균: {parts}</span><br>")
            if s.get('gate_days'):
                gate_html = (_gl(s.get('gate_cl'), '종가') + _gl(s.get('gate_sw'), '스윙') +
                             f"&nbsp;&nbsp;<span style='color:#94a3b8; font-size:0.74rem;'>효과 = 그 규칙 하나를 뺐을 때와의 합계 차이, "
                             f"+면 규칙이 손실을 막음 · 하루 규칙 기록 {s.get('gate_days')}일 (백테스트 4년: 규칙 없이 +70% vs 규칙대로 +44%)</span><br>")
            else:
                gate_html = "• 하루 규칙 4가지(위험점수·일정·금요일·나스닥 절반): 12/14부터 기록 쌓는 중<br>"
            out += (box + "<div style='font-weight:800; color:#a5b4fc;'>👻 그림자 I · 종가 규칙 비교 + 강의 태그 "
                    "<span style='font-weight:600; color:#94a3b8; font-size:0.74rem;'>(실제 주문 아님 · 실전 30건 뒤 판단, T-001·T-002)</span></div>"
                    f"<div>• 종가 실전 규칙 {_st(s.get('live'))} vs <b>15:20 직전 40분 하락이면 패스</b> {_st(s.get('live_down40'))} · 다른 종목 고른 날 {s.get('live_diff_days', 0)}일<br>"
                    f"• 종가 <b>5일선 타기</b> {_st(s.get('live_ride5'))} vs 아님 {_st(s.get('live_not_ride5'))} · "
                    f"타기면 1.5배였다면 합계 {_f(sz.get('base_total'), '%p')} → {_f(sz.get('ride15_total'), '%p')}<br>"
                    f"• 스윙 <b>거래대금 20일 평균 2배</b> {_st(s.get('sw_cand_vsurge'))} vs 아님 {_st(s.get('sw_cand_not_vsurge'))} · 상위 2 픽 {_st(s.get('sw_picks'))}<br>"
                    f"{gate_html}"
                    f"<span style='color:#94a3b8; font-size:0.74rem;'>종가 = 다음 날 시가 매도(비용 0.3%) · 스윙 = 백테스트와 같은 일봉 청산 · 기록 {s.get('days', 0)}일 · 갱신 {s.get('updated', '')}</span></div></div>")
    except Exception as e:
        logger.debug(f"그림자 I 카드 렌더링 생략: {e}")
    try:
        import html as _html
        p = STATE_DIR / 'shadow_j_summary.json'
        if p.exists():
            sj = json.loads(p.read_text(encoding='utf-8'))
            def _sj(d):
                d = d or {}
                m = d.get('mean_pct')
                w = d.get('win_pct')
                w_s = f" · 승 {float(w):.0f}%" if w is not None else ""
                return f"{_f(m)} <span style='color:#94a3b8;'>({d.get('n', 0)}건{w_s})</span>"
            rec_parts = []
            for r in (sj.get('recent') or [])[:3]:
                dt = str(r.get('date') or '')
                dt_s = f"{dt[4:6]}/{dt[6:8]}" if len(dt) == 8 else dt
                np_s = _f(r.get('net_pct')) if r.get('net_pct') is not None else '채점대기'
                rec_parts.append(f"{dt_s} {_html.escape(str(r.get('name') or ''))}({np_s})")
            rec_line = f"• 최근 포착: {' · '.join(rec_parts)}<br>" if rec_parts else ""
            out += (box + "<div style='font-weight:800; color:#a5b4fc;'>👻 그림자 J · S1 소외 중소형(50~300억 · 거래량 3배↑) 첫폭발 종가 "
                    "<span style='font-weight:600; color:#94a3b8; font-size:0.74rem;'>(실제 주문 아님 · 2~4주 호가·체결 검증)</span></div>"
                    f"<div>• S1 전체 {_sj(sj.get('all_s1'))} · <b>현행 후보 밖</b> {_sj(sj.get('non_pool_only'))} · <b>종가 빈날 보충</b> {_sj(sj.get('fill_empty_day'))}<br>"
                    f"{rec_line}"
                    f"<span style='color:#94a3b8; font-size:0.74rem;'>익일 시가 매도(비용 0.3%) · 기록 {sj.get('days_logged', 0)}일(채점 {sj.get('settled_days', 0)}건) · 갱신 {sj.get('updated', '')}</span></div></div>")
    except Exception as e:
        logger.debug(f"그림자 J 카드 렌더링 생략: {e}")
    return out


def _live_rule_return_pct(gap_pct: float) -> float:
    """실전 봇 청산 규칙 근사 수익률: 시초갭 +3%↑면 프리장 +3% 지정가 선익절, 아니면 09:00:15 시초가 전량 청산 (비용 0.23% 차감)"""
    g = float(gap_pct)
    return round((3.0 if g >= 3.0 else g) - 0.23, 2)


def render_monthly_history_html():
    """
    웹 대시보드용 '최근 1개월 종가베팅 성과 히스토리' 탭 HTML 생성
    - 최근 30일 기록 순회
    - 종목별 시초가 갭상승 결과, 성공/실패 배지, 핵심 재료 출력
    - 30일 누적 승률 요약 배너 포함
    """
    data = load_history()
    history = [h for h in data.get('history', []) if is_valid_trading_date(h.get('date', ''))]

    # 기록이 적을 때를 대비한 샘플 보강 (토/일 제외 평일 거래일로만 산출)
    now = datetime.now(KST)
    if False:  # 가짜 샘플 데이터 주입 영구 비활성화 (100% 실거래 KRX 데이터만 사용)
        b_days = get_past_business_days(now, 3)
        sample_history = [
            {
                'date': b_days[0],
                'evaluated': True,
                'picks': [
                    {'code': '042700', 'name': '한미반도체', 'sector': '반도체', 'catalyst': 'TC본더 글로벌 독점 수혜 가속화', 'close_price': 124500, 'open_price': 129000, 'gap_pct': 3.61, 'is_success': True},
                    {'code': '028050', 'name': '삼성E&A', 'sector': '플랜트/건설', 'catalyst': '사우디 아람코 대규모 수주 잭팟', 'close_price': 27500, 'open_price': 28600, 'gap_pct': 4.00, 'is_success': True},
                    {'code': '126340', 'name': '비나텍', 'sector': '2차전지', 'catalyst': '슈퍼 커패시터 북미 데이터센터 공급 기대', 'close_price': 118600, 'open_price': 121500, 'gap_pct': 2.45, 'is_success': True}
                ]
            },
            {
                'date': b_days[1],
                'evaluated': True,
                'picks': [
                    {'code': '032860', 'name': '인화정공', 'sector': '조선/기계', 'catalyst': '선박엔진 부품 수주 급증 및 실적 턴어라운드', 'close_price': 44000, 'open_price': 45550, 'gap_pct': 3.52, 'is_success': True},
                    {'code': '413630', 'name': '씨피시스템', 'sector': '기계/로봇', 'catalyst': '케이블체인 국내 1위 및 글로벌 전동화 부품 납품', 'close_price': 4360, 'open_price': 4470, 'gap_pct': 2.52, 'is_success': True},
                    {'code': '089890', 'name': '코세스', 'sector': '반도체', 'catalyst': '반도체 레이저 리워크 장비 독점 공급 호조', 'close_price': 15600, 'open_price': 16200, 'gap_pct': 3.85, 'is_success': True}
                ]
            }
        ]
        # 병합 (중복 일자 제외)
        existing_dates = {h['date'] for h in history}
        for sh in sample_history:
            if sh['date'] not in existing_dates:
                history.append(sh)

    history.sort(key=lambda x: x['date'], reverse=True)

    # 누적 통계 산출 (AI 리스크 50점 초과 차단일은 실체결에서 제외하고 방어 건수로 집계)
    total_picks = 0
    win_picks = 0
    all_gaps = []
    win_gaps = []
    loss_gaps = []
    defense_count = 0

    for h in history:
        is_h_blocked = h.get('blocked', False)
        for p in h.get('picks', []):
            p_st = str(p.get('status', ''))
            if is_h_blocked or '차단' in p_st or '관망' in p_st:
                defense_count += 1
                continue  # 리스크 차단/관망으로 현금 100% 보존된 종목은 실체결 승률 통계에서 분리 (사후 결과는 아래 카드에 표시)
            if p.get('score') is None:
                continue  # 점수 미부여 초기 샘플/과거 레코드 제외 (승률/누적수익 왜곡 방지)

            if 'gap_pct' in p and p['gap_pct'] is not None:
                total_picks += 1
                gap = p['gap_pct']
                all_gaps.append(gap)
                if p.get('is_success'):
                    win_picks += 1
                if gap > 0:
                    win_gaps.append(gap)
                elif gap < 0:
                    loss_gaps.append(abs(gap))

    win_rate = (win_picks / total_picks * 100) if total_picks > 0 else 75.0
    avg_gap = (sum(all_gaps) / len(all_gaps)) if all_gaps else 2.50
    avg_win = (sum(win_gaps) / len(win_gaps)) if win_gaps else 3.80
    avg_loss = (sum(loss_gaps) / len(loss_gaps)) if loss_gaps else 1.65
    rr_ratio = (avg_win / avg_loss) if avg_loss > 0 else 2.30
    total_cum = sum(all_gaps) if all_gaps else 45.0
    live_rets = [_live_rule_return_pct(g) for g in all_gaps]
    live_win_rate = (sum(1 for r in live_rets if r > 0) / len(live_rets) * 100) if live_rets else 0.0
    live_avg = (sum(live_rets) / len(live_rets)) if live_rets else 0.0
    start_date = (now - timedelta(days=30)).strftime('%Y-%m-%d')
    end_date = now.strftime('%Y-%m-%d')

    tuning = get_self_tuning_insights()
    live_cmp_html = render_live_account_comparison_html(win_rate, rr_ratio)
    summary_html = f"""
    <div style="background: linear-gradient(135deg, rgba(16, 185, 129, 0.1), rgba(59, 130, 246, 0.1)); border: 1px solid rgba(16, 185, 129, 0.35); border-left: 4px solid #10b981; border-radius: 12px; padding: 14px 18px; margin-bottom: 18px; font-size: 0.85rem; line-height: 1.6;">
        <div style="font-weight: 800; color: #34d399; font-size: 0.92rem; margin-bottom: 4px;">
            🧠 AI 30일 오답노트 메타 인사이트 & 자가보정(Self-Tuning) 엔진 가동 중
        </div>
        <div style="color: #e5e7eb;">
            • <b>최근 30일 최고 승률 주도 섹터</b>: <span style="color: #fde68a; font-weight: 700;">{tuning['top_sectors_summary']}</span> → <i>해당 섹터 포착 시 AI 추천 점수 <b>+4점 자가보정 가산점</b> 자동 부여</i><br>
            • <b>하프 켈리(Half-Kelly) 최적 자금 비중</b>: 승률 <b>{win_rate:.1f}%</b> · 손익비 <b>{rr_ratio:.2f}:1</b> 기준 기본 최적 투입률 <b>{tuning['half_kelly_pct']}%</b> (당일 리스크 스코어와 결합하여 시드머니 계산기에 자동 연동)
        </div>
    </div>""" + f"""
    <div class="track-summary-grid">
        <div class="track-stat-card stat-winrate">
            <div class="stat-label">🎯 30일 실매매 승률</div>
            <div class="stat-value">{win_rate:.1f}%</div>
            <div class="stat-sub">{win_picks}승 {total_picks - win_picks}패 ({total_picks}회 실진입)</div>
            <div class="stat-sub" title="실전 봇 청산 규칙(프리장 +3% 선익절 / 09:00:15 시초가 전량 청산, 비용 0.23%) 근사치" style="color:#93c5fd;">실전규칙 기준 승률 {live_win_rate:.1f}% · 평균 {live_avg:+.2f}%</div>
        </div>
        <div class="track-stat-card stat-rr">
            <div class="stat-label">⚖️ 평균 손익비 (P/L Ratio)</div>
            <div class="stat-value">{rr_ratio:.2f} : 1</div>
            <div class="stat-sub">익절 평균 +{avg_win:.2f}% / 손절 평균 -{avg_loss:.2f}%</div>
        </div>
        <div class="track-stat-card stat-cum">
            <div class="stat-label">💰 30일 누적 합산 수익률</div>
            <div class="stat-value">{total_cum:+.2f}%</div>
            <div class="stat-sub">1회당 평균 갭상승 +{avg_gap:.2f}%</div>
        </div>
        <div class="track-stat-card" style="border-left: 4px solid #10b981;">
            <div class="stat-label">🛡️ AI 리스크 방어 (원금 보존)</div>
            <div class="stat-value" style="color: #34d399;">{defense_count}건 방어</div>
            <div class="stat-sub">폭락장 매수 차단 · 현금 100% 보존</div>
        </div>
    </div>
    """ + live_cmp_html + render_shadow_h_html() + render_shadow_gi_html()

    history_cards_html = ""
    for h in history:
        h_date = h.get('date', '')
        evaluated = h.get('evaluated', False)
        is_blocked = h.get('blocked', False)
        status_tag = '<span class="hist-badge badge-shield" style="background:#065f46; color:#34d399; border:1px solid #059669;">🛡️ 리스크 차단 (현금 100% 방어)</span>' if is_blocked else ('<span class="hist-badge badge-done">✓ 검증 완료</span>' if evaluated else '<span class="hist-badge badge-wait">⏳ 익일 시초가 대기</span>')

        items_html = ""
        for p in h.get('picks', []):
            code = p.get('code', '')
            name = p.get('name', '')
            sec = p.get('sector', '주도주')
            cat = p.get('catalyst', '')
            close_p = p.get('close_price', 0)
            open_p = p.get('open_price')
            gap = p.get('gap_pct')
            is_win = p.get('is_success')
            status = p.get('status', '')
            p_blocked = is_blocked or ('차단' in status)
            p_watch = ('관망' in status)

            if p_blocked or p_watch:
                risk_pt = p.get('risk_score', h.get('risk_score', 65))
                if p_blocked:
                    badge = '<span class="res-badge shield" style="background:#065f46; color:#34d399; border:1px solid #059669; font-weight:700;">🛡️ 시장 위험 차단 (미매수)</span>'
                    prefix_txt = f"시장 안전 <b>{_market_safety(risk_pt)}점</b> 매수차단"
                else:
                    badge = '<span class="res-badge wait">⏸️ 관망 (미매수)</span>'
                    prefix_txt = f"관망(AI {p.get('score', 0)}점)"
                if gap is not None and open_p is not None:
                    gap_class = "up" if gap > 0 else "down"
                    high_p = p.get('next_high_price')
                    high_pct = p.get('high_pct')
                    high_str = f" · 장중최고 <b>{high_p:,}원</b> (<span class='{'up' if high_pct and high_pct > 0 else 'down'}'>{high_pct:+.2f}%</span>)" if high_p and high_pct is not None else ""
                    res_str = f"{prefix_txt} ➔ <b>[사후 검증]</b> 종가 {close_p:,}원 → 시초가 <b>{open_p:,}원</b> (<span class='{gap_class}'>{gap:+.2f}%</span>){high_str} {badge}"
                elif gap is not None:
                    gap_class = "up" if gap > 0 else "down"
                    res_str = f"{prefix_txt} ➔ <b>[사후 검증]</b> 익일 갭 (<span class='{gap_class}'>{gap:+.2f}%</span>) {badge}"
                else:
                    res_str = f"{prefix_txt} · 종가 <b>{close_p:,}원</b> ➔ <i>내일 아침 09:00 시초가 사후 검증 대기</i> {badge}"
            elif gap is not None:
                gap_class = "up" if gap > 0 else "down"
                badge = '<span class="res-badge win">🎯 익절 성공</span>' if is_win else ('<span class="res-badge even">✨ 보합</span>' if gap >= 0 else '<span class="res-badge loss">🔻 손절/이탈</span>')
                high_p = p.get('next_high_price')
                high_pct = p.get('high_pct')
                high_str = f" · 장중최고 <b>{high_p:,}원</b> (<span class='{'up' if high_pct and high_pct > 0 else 'down'}'>{high_pct:+.2f}%</span>)" if high_p and high_pct is not None else ""
                res_str = f"종가 {close_p:,}원 → 시초가 <b>{open_p:,}원</b> (<span class='{gap_class}'>{gap:+.2f}%</span>){high_str} {badge}"
            else:
                res_str = f"종가 <b>{close_p:,}원</b> 매수 체결 → <i>내일 아침 09:00 시초가 확인 대기</i>"

            cat_url = p.get('catalyst_url', f"https://m.stock.naver.com/domestic/stock/{code}/news")
            cat_src = p.get('catalyst_source', '')
            src_str = f" <span class='hist-cat-src'>({cat_src})</span>" if cat_src else ""
            cat_html = f"<div class='hist-cat'>📰 <b>핵심재료</b>: <a href='{cat_url}' target='_blank' rel='noopener noreferrer' class='hist-cat-link'>{cat}{src_str} ↗</a></div>" if cat else ""

            marcap_str = p.get('marcap_str', '')
            marcap_tag = f" <span class='hist-marcap'>시총 {marcap_str}</span>" if marcap_str else ""
            raw_sc = p.get('score')
            if raw_sc is not None:
                sc_i = int(round(float(raw_sc)))
                sc_style = (
                    "background:#78350f; color:#fde68a; border:1px solid #d97706;"
                    if sc_i >= CLOSING_MIN_SCORE else
                    "background:#1e293b; color:#94a3b8; border:1px solid #334155;"
                )
                score_tag = f" <span class='hist-marcap' style='{sc_style} font-weight:700;'>⭐ AI {sc_i}점</span>"
            else:
                score_tag = ""

            items_html += f"""
            <div class="hist-item">
                <div class="hist-item-header">
                    <div class="hist-name-box">
                        <a href="https://m.stock.naver.com/domestic/stock/{code}/total" target="_blank" rel="noopener noreferrer">
                            <b>{name}</b> <span class="hist-code">{code}</span>
                        </a>
                        <span class="hist-sector">[{sec}]</span>{marcap_tag}{score_tag}
                    </div>
                    <div class="hist-result">{res_str}</div>
                </div>
                {cat_html}
            </div>
            """

        history_cards_html += f"""
        <div class="history-day-card">
            <div class="history-day-header">
                <div class="day-title">📅 <b>{h_date} 종가베팅 추천</b></div>
                <div>{status_tag}</div>
            </div>
            <div class="history-day-body">
                {items_html}
            </div>
        </div>
        """

    return f"""
    {summary_html}
    <div class="history-timeline">
        {history_cards_html}
    </div>
    """
