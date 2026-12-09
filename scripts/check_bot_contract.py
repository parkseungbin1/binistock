"""
매매봇(kiwoom-auto-trader/src/dashboard_client.py) HTML 파싱 계약 검사 (배포 직전 실행)
- 봇이 대시보드에서 읽는 필드(날짜·AI 리스크·권장 투입 비중·카드별 종목코드/점수/가격/data-* 속성)가
  생성된 dist/index.html에서 봇과 동일한 정규식으로 읽히는지 확인하고, 하나라도 깨지면 exit 1로 배포를 중단합니다.
- 봇 파서 정규식을 수정하면 이 파일도 함께 수정해야 합니다.
"""
import re
import sys
from pathlib import Path

# ── 봇 dashboard_client.py 와 동일한 정규식 (계약) ──
RE_DATE = r'(\d{4}-\d{2}-\d{2})\s*\([가-힣]\)\s*최신'
RE_RISK = r'class="risk-score-num"[^>]*>\s*(\d+)\s*</span>'
RE_KELLY = r'오늘 권장 총 투입 비중\s*\(([0-9.]+)%\)'
RE_CODE = r'class="rec-code">\s*([0-9A-Z]{6})\s*</span>'
RE_SCORE = r'class="rec-score-badge">\s*⭐?\s*AI\s*(?:적중도|점수)?\s*([0-9.]+)\s*점'
RE_PRICE = r'class="rec-price">\s*([0-9,]+)\s*원'
REQUIRED_DATA_ATTRS = ('data-code', 'data-score', 'data-atr', 'data-sector', 'data-turnover', 'data-amount')
THEMES = ('theme-closing', 'theme-swing', 'theme-condition')


def check(html: str) -> list[str]:
    errors = []
    if not re.search(RE_DATE, html):
        errors.append('대시보드 날짜("YYYY-MM-DD (요일) 최신") 미검출 → 봇이 오늘 종목으로 인식 못함')
    if not re.search(RE_RISK, html):
        errors.append('AI 리스크(risk-score-num) 미검출 → 봇 신규 매수 전면 차단(fail-closed)')
    if not re.search(RE_KELLY, html):
        errors.append('"오늘 권장 총 투입 비중 (N%)" 미검출 → 봇 기본 25% 사용')
    for theme in THEMES:
        for idx, raw_block in enumerate(html.split(f'class="rec-card {theme}')[1:], start=1):
            block = raw_block.split('class="rec-card ')[0]
            if 'rec-code' not in block:
                continue
            tag = f'{theme} #{idx}'
            head = block[:block.find('>')] if '>' in block else block
            m_code = re.search(RE_CODE, block)
            if not m_code:
                errors.append(f'{tag}: 종목코드(rec-code) 미검출')
                continue
            tag = f'{tag} {m_code.group(1)}'
            if not re.search(RE_SCORE, block):
                errors.append(f'{tag}: AI 점수(rec-score-badge) 미검출 → 봇 기본 80점 처리')
            m_price = re.search(RE_PRICE, block)
            if not m_price or int(m_price.group(1).replace(',', '') or 0) <= 0:
                errors.append(f'{tag}: 매수가(rec-price) 미검출/0원 → 봇 카드 제외')
            missing = [a for a in REQUIRED_DATA_ATTRS if f'{a}="' not in head]
            if missing:
                errors.append(f'{tag}: 카드 속성 누락 {missing} → 봇 ATR·섹터·회전율 기본값 처리')
    return errors


def main() -> int:
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent.parent / 'dist' / 'index.html'
    if not path.exists():
        print(f'❌ [봇 파싱 계약] 파일 없음: {path}')
        return 1
    errors = check(path.read_text(encoding='utf-8'))
    if errors:
        print(f'❌ [봇 파싱 계약 위반] {len(errors)}건 — 배포를 중단합니다 (매매봇 dashboard_client.py 파싱 규칙과 불일치)')
        for e in errors:
            print(f'  - {e}')
        return 1
    print('✅ [봇 파싱 계약] 날짜·AI 리스크·투입 비중·카드 필드 모두 정상')
    return 0


if __name__ == '__main__':
    if hasattr(sys.stdout, 'reconfigure'):
        try:
            sys.stdout.reconfigure(encoding='utf-8')
        except Exception:
            pass
    sys.exit(main())
