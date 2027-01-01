# BiniStock 통합 시스템 아키텍처 기준서 (`ARCHITECTURE.md`)

> 에이전트 및 개발자가 코드 수정 전 반드시 참조하는 단일 아키텍처 기준 문서입니다.

## 1. 기술 스택 및 폴더 구조
- **클라우드 웹 대시보드 & 알림 (`./Stock-News-and-Schedule`)**: Python 3.11, `requests`, `beautifulsoup4`, `curl_cffi`, `FinanceDataReader`, `pandas`, `python-telegram-bot`, GitHub Actions(`ubuntu-latest`), GitHub Pages(정적 PWA), `cron-job.org` (권장 업그레이드: Cloudflare Workers Cron)
  - `scripts/smart_dispatcher.py`: 평일 9대 KST 정시 작업 분기 + `generate_web.py` 동시 빌드
  - `generate_web.py`: 정적 PWA (`dist/index.html`) 빌드 + PBKDF2-HMAC-SHA256 암호화(일별손익, 개발자 아키텍처 탭)
  - `src/`: `recommender.py`(5-Track), `risk_score.py`(10-Factor v2.0), `kalman_kelly.py`, `event_manager.py`, `disclosure.py`, `crawler.py`, `market_flow.py`, `track_record.py`, `swing_track_record.py`, `condition_track_record.py`, `architecture_view.py`
  - `data/*.json`: 트랙레코드, 시황/이벤트/공시/수급 캐시, 양방향 조건식/암호화 텔레메트리
- **로컬 실전 자동매매봇 (`./kiwoom-auto-trader`)**: Python 3.11, PyQt GUI (`main_gui.py`, `src/gui/app_window.py`), Kiwoom REST API(12 TRs) & WebSocket(`:10000`), Windows Named Mutex (`Global\BiniStock_KiwoomAutoTrader_Mutex`)
  - `config.py`: 4단계 리스크 컷오프(`get_effective_min_scores`), 슬롯(종가 1 + 스윙 2 = 3), 시드 감응형 진입(1천만 원 기준), 익절/손절/트레일링 단일 진실 설정
  - `src/kiwoom_api.py`: OAuth2 토큰 자동갱신(`401`/`8005`), 계좌 TR 19종 `1.15s` 유량제어, 주문 TR `allow_retry=False` (시장가 `[KRX]`, 지정가 `[SOR, NXT]`), 상시 WS(`04/0B/0D`) + 단발 조건식 WS(`CNSRLST`/`CNSRREQ`)
  - `src/dashboard_client.py`: 라이브 HTML(`?_nocache`) 파싱 + 로컬 `dist/` 폴백 + 15:27 로컬 `recommender.py`(125s) 폴백 + 누락 HTS 종목 45s 초고속 채점(`__COND_JSON__`) + 방식 C 예산 배분
  - `src/position_manager.py`: `07:35~20:05` 10단계 시간대 상태머신, `RLock` 직렬화, 원자적 JSON(`.tmp → replace`)
  - `src/ledger_store.py`는 보유 장부와 매매 기록을 검증하고 개별 임시 파일에 기록한 뒤 `fsync`와 원자 교체를 수행한다. `data/ledger_backups/{positions,trade_history}/`에 최근 14개 저장일의 마지막 정상본과 직전본 `previous.json`을 보관한다. 매매에 과거 잔고가 유입되지 않도록 백업을 자동 적용하지 않는다.

## 2. 핵심 연동 계약 (Breaking Change 금지)
- **`generate_web.py` ➔ `DashboardClient` 파싱 앵커**:
  - `.risk-score-num` (숨김 AI 리스크 0~100), `오늘 권장 총 투입 비중 ({pct}%)`
  - `#rec-closing-container` (`theme-closing`), `#rec-swing-container` (`theme-swing`, `#rec-breakout-container` 전까지 슬라이싱), `#rec-condition-container` (`theme-condition`)
  - `.rec-code`, `.rec-score-badge`, `.rec-sector-badge`, `.rec-price` / `data-price`, `.rec-marcap-badge`, `.cat-headline`, `data-supply-grade`
- **암호화 규격 (`PNL_CAL_PASSWORD`)**:
  - `PBKDF2-HMAC-SHA256` (100,000 iters, 64B dk = 32B encKey + 32B macKey) + `SHA256-CTR` + `HMAC-SHA256(salt + nonce + ct)`
  - Base64 포맷: `salt(16B) || nonce(16B) || tag(32B) || ct`
  - 적용 대상: `live_trade_telemetry.json`, `window.__DPNL_ENC__` (일별손익 탭), `window.__ARCH_ENC__` (개발자 아키텍처 탭)

## 3. 실전 안전장치 요약
- **시간대 가드**: `20:05~07:59` 장외 빈 응답 포지션 보호 / `08:00~08:49` NXT `+3.0%` 지정가 선익절 & 고점 동결 / `08:50~09:00:14` 하드블록 / `09:00:15` 종가 전량청산 / `09:00:15~09:04:59` 5분 휩소 유예(비상손절 `-3.5%/-4.5%` 즉시 우회) / `09:05~15:30` 15초 연속 손절 확인 / `15:15~15:32` 동시호가 포지션 보호 / `16:00~19:59` `pending_ah_tp1_qty` + 60s 쿨다운 / `19:48~19:53` 야간 리스크 방어 청산.
- **공통 필터**: 모든 트랙(T1~T5·스윙 보충·로컬 채점)에 위험공시 26종(`toxic_disclosure`), 비보통주(끝자리 `'0'` 아님, ETF/스팩/리츠), 윗꼬리·이격 과열 필터 일관 적용.

## 4. PC와 모바일 대시보드
- `generate_web.py`가 기존 HTML을 완성한 다음 `src/dashboard_view.py`에서 화면용 CSS, 자바스크립트와 과거 비교 자료를 덧붙인다. 봇이 읽는 카드 속성과 원래 입력 및 잠금 처리는 그대로 둔다.
- `src/dashboard_view.js`는 같은 화면 요소를 PC 메뉴와 모바일 탭에 맞게 재배치한다. 동시 포착은 정기판에서 종목코드로 대조한다. 분홍봉은 날짜가 같은 정기 신호만 연결하며 미리보기는 제외한다. 과거 더블컨펌은 당시 내 조건식에 저장된 표시를 쓴다. 화면에서 가점이나 주문을 만들지 않는다.
- `?view=classic`으로 기존 화면을 열 수 있다. 지원하지 않는 브라우저도 기존 화면을 사용한다. 정기판이 교체될 때 현재 탭을 복원하며 비교창이 열려 있으면 교체를 미룬다.

## 5. 10분 조회와 정기판
- 집 PC의 BiniStockLiveDashboard가 공개 시황과 후보만 별도 브랜치 binistock-live의 live/latest.json에 올린다. main의 장부·추천 자료와 HTML 파싱 기준을 바꾸지 않는다.
- src/live_view.js는 07~20시 및 화면 복귀 시 파일을 확인한다. 정기 배포의 version.json이 바뀐 경우 선택 탭과 스크롤을 저장하고 새 페이지를 연다. 잠금 탭·입력 중에는 페이지 교체를 미룬다. 공시 레이더는 공시 탭에서만 보인다.
- 정기판은 장중 후보 계산이 끝나면 src/dart_public.py로 당일 OpenDART 영업흑자 판정과 전년 잠정실적 발표일을 dist/dart_checks.json에 보낸다. 정기판의 단일회사 판정을 우선하고 아직 조회하지 않은 후보만 같은 보고서 순서·연결 우선·누적 우선으로 묶어 읽는다. API 키와 원문 응답은 배포하지 않는다.
- 집 PC는 당일 6시간 이내 판정만 가져온다. src/dart_store.py는 전용 경로가 설정된 프로세스에서만 작동한다. 조회 장애와 일정 누락은 확인 완료로 표시하지 않는다. 10분판은 기존 추천 엔진과 지수 산식을 사용하고, 계좌 없는 가상 순위는 봇의 후보 선정 함수로 계산한다.

## 6. 분홍봉 수동 매도 확인
- 정기 빌드의 `src/pink_view.py`가 `src/pink_exit.py`로 최근 정기 신호와 공개 정규장 일봉을 준비한다. 거래일 15:00~15:34에는 시세 요청 없이 `state/pink_exit.json` 캐시만 사용한다. 일봉은 장후가 섞이지 않는 야후 한국 주식 일봉으로 제한하며 날짜·종가·고가 외의 시세는 보관하지 않는다. 미리보기와 매수 전 일봉 이탈은 판정에서 제외한다.
- `src/pink_exit.js`는 매수 다음 거래일을 1일째로 계산하고 종가 기준 5일선 이탈, 기존 방식의 첫날 이격 주의 종목의 목표 하향 여부와 5일 기한을 표시한다. 첫날 장전 고가가 없는 경우의 +3% 조정은 사용자가 장전 미도달을 확인한 뒤에 표시한다. 매수 단가와 확인 표시는 신호 날짜와 코드별로 해당 브라우저에만 저장한다. 계좌·주문·점수·전송 기능과 분리한다.
- `src/pink_manual.js`의 `exitRanks`는 정기 자료의 날짜·종목코드로 7조건과 V5 각각 1~2위를 연결한다. `sellDays`는 신호일의 매수가를 고정하고 각 거래일 전까지 확인한 종가만 사용한다. 기본은 +4%이며 둘째 날부터 전일 종가가 매수가 미만이면 공통·7조건만 +2%, V5만 +3%다. 장전 +10% 방식은 정규장 +4%에서 09:30 직전 가격이 매수가 미만일 때 +3%로 낮출지 직접 확인한다. 오전 한정 방식은 전일 약세를 기준으로 정규장 목표를 낮춘다. 기존 방식도 선택할 수 있다. 장전 거래 가능 여부와 실제 체결은 사용자가 확인하며 매도나 재매수를 자동 처리하지 않는다.

## 7. 분홍봉 찾기의 두 순위와 명단별 포착
- `src/pink_view.py`는 마감 후 미리보기를 뺀 정기 신호만 순위 비교에 쓴다. 이전 자료 보완용 `data/pink_rank_history.json`은 날짜·시각·코드·신호가가 같은 2026.12.28~29 정기 신호 6건의 공개 지표와 5거래일 전 정규장 종가만 담는다. 당시 1분봉·5분봉의 15시 30분 종가를 대조했으며 복원 여부를 표시한다.
- `src/pink_manual.js`가 동일 조회의 전체 분홍봉 후보에서 과거 7조건을 적용하고, V5는 발송된 순서를 유지한다. 두 상위 2개 명단의 교집합은 공통으로 강조한다. 새 정기판의 회전율·5일 등락률·배열·경보는 기존 신호 파일로 전달한다. 수동 1위와 봇 주문·조건식 가점은 변경하지 않는다.
- 컨펌 수는 서로 다른 포착 명단 수다. 두 분홍봉 순위는 합쳐 한 곳이며, 과거 조건식의 `is_double_confirmed`는 기록할 당시 AI 종가에도 있었다는 뜻이다. 별도 종가 점수가 없더라도 해당 명단을 한 번만 세고 점수는 추정하지 않는다.
- 오늘의 매수 후보도 같은 순위와 명단 대조를 사용한다. 7조건·V5 상위와 수동 1위를 종목 코드로 합쳐 보여주며 자동 매수 여부·순서는 별개다. 지난 정기 조회와 마감 후 미리보기를 나누고, 날짜가 맞지 않는 신호는 오늘 후보와 합산하지 않는다.
- 정기 신호의 `pinkBarHistory`는 순위와 분리된 양봉밀림 경고다. 기존 12월 28·29일 정기 자료는 `data/pink_rank_history.json`의 날짜·시각·종목코드·가격이 일치할 때만 보완한다. `src/pink_view.py`는 공개 집계만 전달하고 `src/pink_manual.js`는 신호일과 이전 일봉의 날짜, 횟수를 확인한다.
- 2년간 분홍봉급 양봉 종가 대비 다음 5거래일 저가가 10% 이상 내린 사례가 두 번 이상이면 홈과 순위 비교에서 횟수를 표시한다. 경고 상세에는 1년·2년 횟수, 사례별 저가일과 저가·고가 등락률을 표시한다. 미리보기는 제외하고 일부 이력은 확인한 최소 횟수, 미수신은 갱신 대기로 구분한다.
