"""
HTS 조건검색식('60일이상추가 1000억') 섀도우 성과 추적 모듈
- 실전 자동매매 로직에는 일절 관여하지 않고, 매일 15:00~23:59 기준 포착 종목을 기록 후
  익일 거래일 시초가/고가/저가/경로의존 수익률을 자동 평가하여 AI 종가베팅과 정량 비교합니다.
"""
import json
import logging
from datetime import datetime, timezone, timedelta
from pathlib import Path
from src.config import is_krx_holiday

logger = logging.getLogger(__name__)
KST = timezone(timedelta(hours=9))
DATA_FILE = Path(__file__).resolve().parent.parent / 'data' / 'condition_track_record.json'


def load_condition_history() -> dict:
    if not DATA_FILE.exists():
        return {'history': []}
    try:
        with open(DATA_FILE, 'r', encoding='utf-8') as f:
            data = json.load(f)
            if isinstance(data, dict) and isinstance(data.get('history'), list):
                return data
    except Exception as e:
        logger.warning(f"조건식 트랙레코드 로드 실패: {e}")
    return {'history': []}


def save_condition_history(data: dict) -> None:
    DATA_FILE.parent.mkdir(parents=True, exist_ok=True)
    # 원자적 쓰기(.tmp 후 교체)로 동시 접근/중단 시 JSON 손상 방지
    tmp_file = DATA_FILE.with_suffix('.json.tmp')
    with open(tmp_file, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    tmp_file.replace(DATA_FILE)


def record_condition_picks(
    condition_picks: list,
    closing_picks: list = None,
    risk_score: int = None,
    cond_name: str = '60일이상추가 1000억',
) -> bool:
    """
    당일 장마감(15:00~23:59 KST) 시점에 포착된 HTS 조건검색식 종목을 섀도우 기록합니다.
    - 평일 15:00~23:59 외 시간대(아침/장중)에는 기록을 덮어쓰지 않아 데이터 오염을 방지합니다.
    """
    if not condition_picks:
        return False

    now = datetime.now(KST)
    if now.weekday() >= 5 or is_krx_holiday(now) or now.hour < 15:
        return False

    today_str = now.strftime('%Y-%m-%d')
    closing_code_set = {str(p.get('code', '')).strip() for p in (closing_picks or []) if p.get('code')}

    picks_to_save = []
    seen = set()
    for p in condition_picks:
        code = str(p.get('code', '')).strip()
        price = int(p.get('price', 0) or 0)
        if not code or price <= 0 or code in seen:
            continue
        seen.add(code)
        picks_to_save.append({
            'code': code,
            'name': str(p.get('name', code)),
            'market': str(p.get('market', 'KRX')),
            'sector': str(p.get('sector', '기타')),
            'close_price': price,
            'change_pct': round(float(p.get('change_pct', 0.0) or 0.0), 2),
            'amount_eok': int(p.get('amount_eok', 0) or 0),
            'marcap_str': str(p.get('marcap_str', '')),
            'score': int(p.get('score', 0) or 0),
            'is_double_confirmed': code in closing_code_set,
        })

    if not picks_to_save:
        return False

    data = load_condition_history()
    history = data.setdefault('history', [])

    entry = {
        'date': today_str,
        'cond_name': cond_name,
        'risk_score': int(risk_score) if risk_score is not None else None,
        'picks': picks_to_save,
        'evaluated': False,
    }

    for i, h in enumerate(history):
        if h.get('date') == today_str:
            if h.get('evaluated'):
                return False
            # 15:30 매수 마감 이후 빌드(15:35/19:40/푸시 배포)는 봇 매수 시점(15:18 동기화) 기록 보존
            if now.hour * 100 + now.minute >= 1530:
                return False
            history[i] = entry
            break
    else:
        history.append(entry)

    # 최근 60영업일 보존
    data['history'] = sorted(history, key=lambda x: x.get('date', ''))[-60:]
    save_condition_history(data)
    logger.info(f"✓ HTS 조건식 섀도우 기록 저장 완료: {today_str} ({len(picks_to_save)}종목)")
    return True


def evaluate_condition_performance() -> bool:
    """
    미검증된 조건식 기록 중 가장 오래된 일자를 익일 실측 시초가/고가/저가로 평가합니다.
    (AI 종가베팅 track_record.py와 동일한 경로 의존성 + 거래비용 0.23% 기준 적용)
    """
    try:
        import FinanceDataReader as fdr
    except Exception as e:
        logger.warning(f"FinanceDataReader 로드 실패 (조건식 평가): {e}")
        return False

    data = load_condition_history()
    history = data.get('history', [])
    if not history:
        return False

    now = datetime.now(KST)
    today_str = now.strftime('%Y-%m-%d')
    pending = [
        h for h in sorted(history, key=lambda x: x.get('date', ''))
        if not h.get('evaluated', False) and h.get('date', '') < today_str
    ]
    if not pending:
        return False

    dirty = False
    evaluated_any = False

    for cand in pending:
        picks = cand.get('picks', [])
        if not picks:
            cand['evaluated'] = True
            cand['success_count'] = 0
            cand['total_count'] = 0
            dirty = True
            continue

        eval_cnt = 0
        succ_cnt = 0
        for p in picks:
            code = str(p.get('code', '')).strip()
            close_p = int(p.get('close_price', 0) or 0)
            if not code or close_p <= 0:
                continue
            try:
                df = fdr.DataReader(code)
                if df.empty or len(df) < 2:
                    continue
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
                if cand['date'] in df.index:
                    c_raw = df.loc[cand['date'], 'Close']
                    close_p = int(c_raw.iloc[-1] if hasattr(c_raw, 'iloc') else c_raw)
                    p['close_price'] = close_p

                gap_pct = ((open_p - close_p) / close_p) * 100.0
                high_pct = ((high_p - close_p) / close_p) * 100.0
                low_pct = ((low_p - close_p) / close_p) * 100.0
                is_success = (gap_pct >= 1.5) or (high_pct >= 3.0)

                cost_pct = 0.23
                if gap_pct <= -2.0:
                    plan_ret = round(gap_pct - cost_pct, 2)
                elif low_pct <= -2.0 and high_pct < 2.5:
                    plan_ret = round(-2.0 - cost_pct, 2)
                elif low_pct <= -2.0 and high_pct >= 2.5:
                    _a = 2.5
                    _b = 5.0 if high_pct >= 5.0 else gap_pct
                    opt_ret = 0.4 * _a + 0.6 * _b
                    plan_ret = round(0.5 * (-2.0) + 0.5 * opt_ret - cost_pct, 2)
                else:
                    _a = 2.5 if high_pct >= 2.5 else gap_pct
                    _b = 5.0 if high_pct >= 5.0 else gap_pct
                    plan_ret = round(0.4 * _a + 0.6 * _b - cost_pct, 2)

                p['open_price'] = int(open_p)
                p['next_high_price'] = int(high_p)
                p['next_low_price'] = int(low_p)
                p['gap_pct'] = round(gap_pct, 2)
                p['high_pct'] = round(high_pct, 2)
                p['low_pct'] = round(low_pct, 2)
                p['is_success'] = is_success
                p['plan_return_pct'] = plan_ret
                eval_cnt += 1
                if is_success:
                    succ_cnt += 1
            except Exception as e:
                logger.warning(f"조건식 성과 평가 예외 ({p.get('name', code)}): {e}")

        if eval_cnt > 0:
            cand['evaluated'] = True
            cand['success_count'] = succ_cnt
            cand['total_count'] = eval_cnt
            dirty = True
            evaluated_any = True
            logger.info(f"✓ HTS 조건식 익일 성과 평가 완료: {cand['date']} ({succ_cnt}/{eval_cnt} 성공)")
            break

        try:
            age_days = (now.date() - datetime.strptime(cand['date'], '%Y-%m-%d').date()).days
            if age_days >= 7:
                cand['evaluated'] = True
                cand['success_count'] = 0
                cand['total_count'] = 0
                dirty = True
        except Exception:
            pass

    if dirty:
        save_condition_history(data)
    return evaluated_any


def get_condition_vs_ai_summary() -> dict:
    """조건식 단독 / 더블컨펌 / 전체 평가 건수·승률·평균수익률 요약 반환"""
    data = load_condition_history()
    all_picks = []
    double_picks = []
    for h in data.get('history', []):
        if not h.get('evaluated'):
            continue
        for p in h.get('picks', []):
            if 'is_success' not in p:
                continue
            all_picks.append(p)
            if p.get('is_double_confirmed'):
                double_picks.append(p)

    def _agg(items):
        if not items:
            return {'count': 0, 'win_rate': 0.0, 'avg_return_pct': 0.0}
        wins = sum(1 for x in items if x.get('is_success'))
        avg_r = sum(float(x.get('plan_return_pct', 0.0) or 0.0) for x in items) / len(items)
        return {
            'count': len(items),
            'win_rate': round((wins / len(items)) * 100.0, 1),
            'avg_return_pct': round(avg_r, 2),
        }

    return {
        'condition_all': _agg(all_picks),
        'double_confirmed': _agg(double_picks),
    }
