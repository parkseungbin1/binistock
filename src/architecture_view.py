"""
BiniStock 개발자 전용 아키텍처 구성도 뷰 & PBKDF2-HMAC-SHA256 암호화 래퍼
- 외부 CDN 의존성 0% (GitHub Pages 정적 배포 및 오프라인 완벽 호환)
- PNL_CAL_PASSWORD 기반 클라이언트 복호화 (미설정 시 Fail-Closed 잠금)
"""
import base64
import hashlib
import hmac
import os


def build_architecture_document_html() -> str:
    """독립 iframe srcdoc용 순수 CSS/JS 5탭(④ 버전 비교·다음 단계 포함) 인터랙티브 아키텍처 문서 생성"""
    return r"""<!DOCTYPE html>
<html lang="ko">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>BiniStock 개발자 아키텍처 구성도</title>
<style>
  :root {
    --bg: #0b1120;
    --card: #111827;
    --content: #0f172a;
    --border: #1e293b;
    --fg: #f1f5f9;
    --muted: #94a3b8;
    --primary: #38bdf8;
    --primary-fg: #082f49;
    --success: #34d399;
    --warning: #fbbf24;
    --error: #f87171;
    --c1: #60a5fa;
    --c2: #22d3ee;
    --c3: #a78bfa;
    --c5: #f472b6;
  }
  body.light {
    --bg: #f8fafc;
    --card: #ffffff;
    --content: #f1f5f9;
    --border: #cbd5e1;
    --fg: #0f172a;
    --muted: #475569;
    --primary: #0284c7;
    --primary-fg: #ffffff;
    --success: #059669;
    --warning: #d97706;
    --error: #dc2626;
    --c1: #2563eb;
    --c2: #0891b2;
    --c3: #7c3aed;
    --c5: #db2777;
  }
  * { box-sizing: border-box; }
  body {
    margin: 0;
    padding: 16px;
    background: var(--bg);
    color: var(--fg);
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Noto Sans KR", sans-serif;
    font-size: 13px;
    line-height: 1.5;
  }
  .wrap { max-width: 1480px; margin: 0 auto; display: flex; flex-direction: column; gap: 16px; }
  .header {
    display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between;
    gap: 12px; padding-bottom: 14px; border-bottom: 1px solid var(--border);
  }
  .badges { display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: 6px; }
  .badge {
    display: inline-block; padding: 2px 9px; border-radius: 999px; font-size: 11px; font-weight: 700;
    border: 1px solid var(--border); background: var(--card); color: var(--muted);
  }
  .badge-primary { background: var(--primary); color: var(--primary-fg); border-color: var(--primary); }
  .badge-ok { color: var(--success); }
  h1 { margin: 0; font-size: 20px; font-weight: 800; }
  .sub { margin: 4px 0 0; font-size: 12px; color: var(--muted); }
  .tabs { display: flex; flex-wrap: wrap; gap: 6px; align-items: center; }
  .tab-btn {
    cursor: pointer; padding: 8px 13px; border-radius: 8px; font-size: 12px; font-weight: 700;
    border: 1px solid var(--border); background: var(--card); color: var(--fg); transition: 0.15s;
  }
  .tab-btn:hover { border-color: var(--primary); }
  .ver-table { width:100%; border-collapse:collapse; font-size:13px; }
  .ver-table th, .ver-table td { border:1px solid var(--border); padding:7px 9px; vertical-align:top; text-align:left; }
  .ver-table th { background:var(--bg); font-weight:800; }
  .ver-table td.old { color:var(--muted); }
  .ver-table td.new { color:var(--fg); font-weight:600; }
  .ver-table tr.grp td { background:var(--bg); font-weight:800; color:var(--primary); }
  .ver-tag { display:inline-block; font-size:11px; padding:1px 7px; border-radius:999px; border:1px solid var(--border); margin-left:4px; }
  .next-item { border:1px solid var(--border); border-radius:10px; padding:10px 12px; background:var(--card); }
  .next-item .when { font-size:11px; color:var(--warning); font-weight:700; }
  .tab-btn.active { background: var(--primary); color: var(--primary-fg); border-color: var(--primary); }
  .grid-main { display: grid; grid-template-columns: minmax(0, 1fr) 310px; gap: 16px; align-items: start; }
  @media (max-width: 1100px) { .grid-main { grid-template-columns: 1fr; } }
  .card { background: var(--card); border: 1px solid var(--border); border-radius: 12px; overflow: hidden; }
  .card-head {
    display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 8px;
    padding: 10px 14px; background: var(--content); border-bottom: 1px solid var(--border);
  }
  .card-title { margin: 0; font-size: 14px; font-weight: 800; }
  .card-sub { margin: 2px 0 0; font-size: 12px; color: var(--muted); }
  .zoom-bar { display: flex; gap: 6px; align-items: center; }
  .zbtn {
    cursor: pointer; padding: 4px 8px; border-radius: 6px; font-size: 12px;
    border: 1px solid var(--border); background: var(--bg); color: var(--fg);
  }
  .zbtn:hover { border-color: var(--primary); }
  .canvas-scroll { padding: 12px; overflow-x: auto; }
  .svg-wrap { transform-origin: top left; transition: transform 0.15s ease; }
  .hidden { display: none !important; }
  .inspector { position: sticky; top: 12px; padding: 14px; display: flex; flex-direction: column; gap: 10px; }
  .insp-top { display: flex; justify-content: space-between; align-items: center; padding-bottom: 8px; border-bottom: 1px solid var(--border); }
  .insp-box { background: var(--bg); border: 1px solid var(--border); border-radius: 8px; padding: 9px 10px; }
  .insp-label { font-size: 11px; font-weight: 700; color: var(--muted); margin-bottom: 4px; }
  .insp-val { font-size: 12px; color: var(--fg); word-break: break-word; }
  .mono { font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; }
  .insp-list { margin: 0; padding-left: 16px; font-size: 12px; color: var(--fg); }
  .insp-list li { margin-bottom: 4px; }
  .arch-node { cursor: pointer; transition: filter 0.15s ease; }
  .arch-node:hover { filter: brightness(1.09); }
  .arch-node.selected rect.node-bg { stroke-width: 2.6px; }
  .flow-line { stroke-dasharray: 6 4; animation: dashFlow 22s linear infinite; }
  @keyframes dashFlow { to { stroke-dashoffset: -200; } }
  svg text { user-select: none; }
  .cards-4 { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 12px; }
  .cards-2 { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 14px; }
  .cards-5 { display: grid; grid-template-columns: repeat(5, minmax(0, 1fr)); gap: 10px; padding: 12px; }
  @media (max-width: 1100px) { .cards-4, .cards-5 { grid-template-columns: repeat(2, minmax(0, 1fr)); } .cards-2 { grid-template-columns: 1fr; } }
  @media (max-width: 640px) { .cards-4, .cards-5 { grid-template-columns: 1fr; } }
  .mini-card { background: var(--card); border: 1px solid var(--border); border-radius: 10px; padding: 12px; }
  .state-card { background: var(--bg); border: 1px solid var(--border); border-radius: 8px; padding: 10px; }
  .tbl-wrap { overflow-x: auto; }
  table { width: 100%; border-collapse: collapse; font-size: 12px; text-align: left; }
  th { background: var(--bg); color: var(--muted); font-weight: 700; padding: 8px 10px; border-bottom: 1px solid var(--border); white-space: nowrap; }
  td { padding: 7px 10px; border-bottom: 1px solid var(--border); vertical-align: top; }
  .search-inp {
    padding: 5px 10px; border-radius: 7px; border: 1px solid var(--border);
    background: var(--bg); color: var(--fg); font-size: 12px; width: 210px;
  }
</style>
</head>
<body>
<div class="wrap">
  <div class="header">
    <div>
      <div class="badges">
        <span class="badge badge-primary">DEV ONLY · CODE-VERIFIED</span>
        <span class="badge mono">Stock-News-and-Schedule ↔ kiwoom-auto-trader</span>
        <span class="badge badge-ok mono">15 Kiwoom TRs · 19 JSON · 5-Track · 10-Stage SM</span>
        <span class="badge badge-primary mono">v2026-12-11 · 종가·스윙 필터</span>
      </div>
      <h1>BiniStock 통합 시스템 아키텍처 구성도</h1>
      <p class="sub">각 다이어그램의 노드를 클릭하면 우측 인스펙터에서 실제 TR 코드·파일 경로·락·안전장치 스펙을 확인할 수 있습니다.</p>
    </div>
    <div class="tabs">
      <button id="tab-overview" class="tab-btn active" onclick="switchTab('overview')">⓪ 전체 구성도</button>
      <button id="tab-infra" class="tab-btn" onclick="switchTab('infra')">① 인프라 구성도</button>
      <button id="tab-data" class="tab-btn" onclick="switchTab('data')">② 데이터 구성도</button>
      <button id="tab-app" class="tab-btn" onclick="switchTab('app')">③ 어플리케이션 구성도</button>
      <button id="tab-version" class="tab-btn" onclick="switchTab('version')">④ 버전 비교 · 다음 단계</button>
      <button class="zbtn" onclick="document.body.classList.toggle('light')" title="다크/라이트 전환">🌓 테마</button>
    </div>
  </div>

  <div class="grid-main">
    <div class="card">
      <div class="card-head">
        <div>
          <h2 id="diagram-title" class="card-title">⓪ 전체 시스템 구성도 (High-Level Overview)</h2>
          <p id="diagram-subtitle" class="card-sub">클라우드 자동 분석·배포부터 로컬 실전 매매·자가학습 피드백까지 한눈에 파악하는 핵심 구조</p>
        </div>
        <div class="zoom-bar">
          <span style="font-size:12px;color:var(--muted);">줌:</span>
          <button class="zbtn" onclick="setZoom(0.85)">85%</button>
          <button class="zbtn" onclick="setZoom(1)">100%</button>
          <button class="zbtn" onclick="setZoom(1.15)">115%</button>
        </div>
      </div>
      <div class="canvas-scroll">
        <div id="svg-zoom-wrap" class="svg-wrap">
          <!-- 0. OVERVIEW -->
          <div id="view-overview" style="min-width:920px;">
            <svg viewBox="0 0 1120 530" style="width:100%;height:auto;" xmlns="http://www.w3.org/2000/svg">
              <defs>
                <marker id="o-p" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="8" markerHeight="8" orient="auto-start-reverse"><path d="M0 1 L10 5 L0 9z" fill="var(--primary)"/></marker>
                <marker id="o-w" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="8" markerHeight="8" orient="auto-start-reverse"><path d="M0 1 L10 5 L0 9z" fill="var(--warning)"/></marker>
                <marker id="o-s" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="8" markerHeight="8" orient="auto-start-reverse"><path d="M0 1 L10 5 L0 9z" fill="var(--success)"/></marker>
                <marker id="o-e" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="8" markerHeight="8" orient="auto-start-reverse"><path d="M0 1 L10 5 L0 9z" fill="var(--error)"/></marker>
              </defs>
              <rect x="14" y="14" width="1092" height="216" rx="14" fill="var(--bg)" stroke="var(--c1)" stroke-width="1.5" stroke-dasharray="6 4"/>
              <text x="32" y="40" font-size="14" font-weight="700" fill="var(--c1)">CLOUD 영역 (24/7 무중단 · 비용 0원 · Stock-News-and-Schedule)</text>
              <rect x="14" y="264" width="1092" height="252" rx="14" fill="var(--bg)" stroke="var(--c3)" stroke-width="1.5" stroke-dasharray="6 4"/>
              <text x="32" y="290" font-size="14" font-weight="700" fill="var(--c3)">LOCAL &amp; BROKERAGE 영역 (실전 자동매매 · 키움증권 · kiwoom-auto-trader)</text>

              <g class="arch-node" data-id="ov-trigger" onclick="selectNode('ov-trigger')">
                <rect class="node-bg" x="34" y="64" width="198" height="138" rx="11" fill="var(--card)" stroke="var(--warning)" stroke-width="1.8"/>
                <text x="48" y="92" font-size="14" font-weight="700" fill="var(--fg)">① 정시 스케줄러</text>
                <text x="48" y="116" font-size="12" fill="var(--muted)">cron-job.org</text>
                <text x="48" y="135" font-size="12" fill="var(--c5)">(또는 Cloudflare)</text>
                <text x="48" y="159" font-size="12" fill="var(--warning)">평일 9대 KST 정각</text>
                <text x="48" y="179" font-size="12" fill="var(--muted)">07:00 ~ 19:40 호출</text>
              </g>
              <g class="arch-node" data-id="ov-engine" onclick="selectNode('ov-engine')">
                <rect class="node-bg" x="280" y="64" width="268" height="138" rx="11" fill="var(--card)" stroke="var(--c1)" stroke-width="1.8"/>
                <text x="294" y="92" font-size="14" font-weight="700" fill="var(--fg)">② AI 퀀트 분석 (GH Actions)</text>
                <text x="294" y="116" font-size="12" fill="var(--muted)">• 시세·DART공시·거시 수집</text>
                <text x="294" y="136" font-size="12" fill="var(--muted)">• 리스크 v2.0 + 5-Track 채점</text>
                <text x="294" y="156" font-size="12" fill="var(--muted)">• 투입 비중 고정 60% (칼만은 참고값)</text>
                <text x="294" y="179" font-size="12" fill="var(--c1)">• 트랙레코드 Git 자동 영속화</text>
              </g>
              <g class="arch-node" data-id="ov-pages" onclick="selectNode('ov-pages')">
                <rect class="node-bg" x="596" y="64" width="224" height="138" rx="11" fill="var(--card)" stroke="var(--success)" stroke-width="1.8"/>
                <text x="610" y="92" font-size="14" font-weight="700" fill="var(--fg)">③ 웹 대시보드 (PWA)</text>
                <text x="610" y="116" font-size="12" fill="var(--muted)">GitHub Pages 정적 배포</text>
                <text x="610" y="136" font-size="12" fill="var(--muted)">• 추천 종목 · 시황 · 수익률</text>
                <text x="610" y="156" font-size="12" fill="var(--muted)">• 암호화 PnL · 아키텍처 탭</text>
                <text x="610" y="179" font-size="12" fill="var(--success)">실전 매매봇 시그널 원천</text>
              </g>
              <g class="arch-node" data-id="ov-user" onclick="selectNode('ov-user')">
                <rect class="node-bg" x="866" y="64" width="216" height="138" rx="11" fill="var(--card)" stroke="var(--primary)" stroke-width="1.8"/>
                <text x="880" y="92" font-size="14" font-weight="700" fill="var(--fg)">④ 사용자 · 텔레그램</text>
                <text x="880" y="116" font-size="12" fill="var(--muted)">• 9대 정시 시황/공시 리포트</text>
                <text x="880" y="136" font-size="12" fill="var(--muted)">• 실전 체결·익절·손절 푸시</text>
                <text x="880" y="156" font-size="12" fill="var(--muted)">• 모바일 PWA 조회</text>
                <text x="880" y="179" font-size="12" fill="var(--primary)">PC 꺼져도 클라우드 무중단</text>
              </g>
              <g class="arch-node" data-id="ov-bot" onclick="selectNode('ov-bot')">
                <rect class="node-bg" x="34" y="316" width="334" height="172" rx="11" fill="var(--card)" stroke="var(--c3)" stroke-width="1.8"/>
                <text x="48" y="344" font-size="14" font-weight="700" fill="var(--fg)">⑤ 로컬 실전 자동매매봇 (Windows GUI)</text>
                <text x="48" y="368" font-size="12" fill="var(--muted)">• 대시보드 파싱 + HTS 조건검색식(+4점) 병합</text>
                <text x="48" y="388" font-size="12" fill="var(--muted)">• 4단계 리스크 컷오프 · 방식 C 예산 배분</text>
                <text x="48" y="408" font-size="12" fill="var(--muted)">• 15:25~15:29 종가 진입 (5억↑만 자동 2분할)</text>
                <text x="48" y="428" font-size="12" fill="var(--muted)">• 08:00 NXT 선익절 · 09:00:15 청산(손실 09:10) · 트레일링</text>
                <text x="48" y="454" font-size="12" fill="var(--warning)">• 장애 시 15:27 로컬 폴백 · 원자적 JSON</text>
              </g>
              <g class="arch-node" data-id="ov-kiwoom" onclick="selectNode('ov-kiwoom')">
                <rect class="node-bg" x="422" y="316" width="292" height="172" rx="11" fill="var(--card)" stroke="var(--error)" stroke-width="1.8"/>
                <text x="436" y="344" font-size="14" font-weight="700" fill="var(--fg)">⑥ 키움증권 실전 계좌 (KRX · NXT)</text>
                <text x="436" y="368" font-size="12" fill="var(--muted)">• REST 14 TR (계좌 1.15s 유량제어)</text>
                <text x="436" y="388" font-size="12" fill="var(--muted)">• WebSocket 0.1초 실시간 호가·체결틱</text>
                <text x="436" y="408" font-size="12" fill="var(--muted)">• 시장가[KRX] / 장외 지정가[SOR·NXT]</text>
                <text x="436" y="428" font-size="12" fill="var(--muted)">• 조건검색식('60일이상추가 1000억')</text>
                <text x="436" y="454" font-size="12" fill="var(--error)">• 주문 allow_retry=False (중복차단)</text>
              </g>
              <g class="arch-node" data-id="ov-loop" onclick="selectNode('ov-loop')">
                <rect class="node-bg" x="768" y="316" width="314" height="172" rx="11" fill="var(--card)" stroke="var(--c5)" stroke-width="1.8"/>
                <text x="782" y="344" font-size="14" font-weight="700" fill="var(--fg)">⑦ 성과 검증 &amp; 자가학습 폐루프</text>
                <text x="782" y="368" font-size="12" fill="var(--muted)">• 15:35 정규장 마감 시 트랙레코드 확정</text>
                <text x="782" y="388" font-size="12" fill="var(--muted)">• 실계좌 실현손익(ka10073) 자동 대사</text>
                <text x="782" y="408" font-size="12" fill="var(--muted)">• 손실 브레이크: 낙폭 -10%·첫 15건 손실 → 40%</text>
                <text x="782" y="428" font-size="12" fill="var(--muted)">• 10일 손절 쿨다운 + 승리섹터(+4점)</text>
                <text x="782" y="454" font-size="12" fill="var(--c5)">• 트랙레코드 익일 보정 + 텔레메트리 미러</text>
              </g>
              <path d="M 232 133 L 278 133" stroke="var(--warning)" stroke-width="2.4" fill="none" marker-end="url(#o-w)" class="flow-line"/>
              <path d="M 548 133 L 594 133" stroke="var(--success)" stroke-width="2.4" fill="none" marker-end="url(#o-s)" class="flow-line"/>
              <path d="M 820 133 L 864 133" stroke="var(--primary)" stroke-width="2.4" fill="none" marker-end="url(#o-p)"/>
              <path d="M 708 202 L 708 248 L 201 248 L 201 314" stroke="var(--success)" stroke-width="2.6" fill="none" marker-end="url(#o-s)" class="flow-line"/>
              <rect x="356" y="234" width="212" height="25" rx="7" fill="var(--card)" stroke="var(--success)" stroke-width="1.2"/>
              <text x="368" y="251" font-size="12" font-weight="700" fill="var(--success)">실시간 시그널 수신 (HTTPS)</text>
              <path d="M 368 402 L 420 402" stroke="var(--error)" stroke-width="2.6" fill="none" marker-end="url(#o-e)" class="flow-line"/>
              <path d="M 714 402 L 766 402" stroke="var(--primary)" stroke-width="2.4" fill="none" marker-end="url(#o-p)" class="flow-line"/>
              <path d="M 974 316 L 974 204" stroke="var(--primary)" stroke-width="2" stroke-dasharray="5 4" fill="none" marker-end="url(#o-p)"/>
              <rect x="912" y="234" width="126" height="25" rx="7" fill="var(--card)" stroke="var(--primary)" stroke-width="1.2"/>
              <text x="922" y="251" font-size="12" font-weight="700" fill="var(--primary)">체결/성과 피드백</text>
            </svg>
          </div>

          <!-- 1. INFRA -->
          <div id="view-infra" class="hidden" style="min-width:1060px;">
            <svg viewBox="0 0 1240 740" style="width:100%;height:auto;" xmlns="http://www.w3.org/2000/svg">
              <defs>
                <marker id="i-p" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0 1 L10 5 L0 9z" fill="var(--primary)"/></marker>
                <marker id="i-w" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0 1 L10 5 L0 9z" fill="var(--warning)"/></marker>
                <marker id="i-s" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0 1 L10 5 L0 9z" fill="var(--success)"/></marker>
                <marker id="i-e" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0 1 L10 5 L0 9z" fill="var(--error)"/></marker>
              </defs>
              <rect x="12" y="12" width="248" height="328" rx="13" fill="var(--bg)" stroke="var(--warning)" stroke-width="1.5" stroke-dasharray="5 4"/>
              <text x="24" y="36" font-size="13" font-weight="700" fill="var(--warning)">ZONE A · 외부 트리거</text>
              <rect x="280" y="12" width="548" height="328" rx="13" fill="var(--bg)" stroke="var(--c1)" stroke-width="1.5" stroke-dasharray="5 4"/>
              <text x="294" y="36" font-size="13" font-weight="700" fill="var(--c1)">ZONE B · GitHub 클라우드 (CI/CD · CDN · Git)</text>
              <rect x="850" y="12" width="378" height="328" rx="13" fill="var(--bg)" stroke="var(--c2)" stroke-width="1.5" stroke-dasharray="5 4"/>
              <text x="864" y="36" font-size="13" font-weight="700" fill="var(--c2)">ZONE C · 외부 금융 · 공시 · 알림 API</text>
              <rect x="12" y="368" width="816" height="360" rx="13" fill="var(--bg)" stroke="var(--c3)" stroke-width="1.5" stroke-dasharray="5 4"/>
              <text x="24" y="392" font-size="13" font-weight="700" fill="var(--c3)">ZONE D · 로컬 Windows 실전 서버 (Mutex · Multi-Thread)</text>
              <rect x="850" y="368" width="378" height="360" rx="13" fill="var(--bg)" stroke="var(--error)" stroke-width="1.6" stroke-dasharray="5 4"/>
              <text x="864" y="392" font-size="13" font-weight="700" fill="var(--error)">ZONE E · 키움증권 실전 게이트웨이 (KRX + NXT)</text>

              <g class="arch-node" data-id="infra-cron" onclick="selectNode('infra-cron')">
                <rect class="node-bg" x="24" y="54" width="224" height="122" rx="10" fill="var(--card)" stroke="var(--warning)" stroke-width="1.6"/>
                <text x="36" y="77" font-size="13" font-weight="700" fill="var(--fg)">cron-job.org (현행)</text>
                <text x="36" y="97" font-size="12" fill="var(--muted)">평일 KST 9대 정각 POST</text>
                <text x="36" y="115" font-size="12" fill="var(--muted)">07:00/40·08:00/30·13/14</text>
                <text x="36" y="133" font-size="12" fill="var(--muted)">15:15·15:35·19:40</text>
                <text x="36" y="155" font-size="12" fill="var(--warning)">Header: GitHub PAT</text>
              </g>
              <g class="arch-node" data-id="infra-cf" onclick="selectNode('infra-cf')">
                <rect class="node-bg" x="24" y="192" width="224" height="132" rx="10" fill="var(--card)" stroke="var(--c5)" stroke-width="1.6" stroke-dasharray="4 3"/>
                <text x="36" y="215" font-size="13" font-weight="700" fill="var(--fg)">Cloudflare Workers (권장)</text>
                <text x="36" y="235" font-size="12" fill="var(--c5)">단일 Cron */5 21-23,0-11</text>
                <text x="36" y="253" font-size="12" fill="var(--muted)">Secrets 암호화 (PAT 격리)</text>
                <text x="36" y="271" font-size="12" fill="var(--muted)">5xx 3회 재시도 + 텔레경고</text>
                <text x="36" y="289" font-size="12" fill="var(--muted)">한국 공휴일 스킵 코드화</text>
                <text x="36" y="309" font-size="12" fill="var(--success)">무료 10만 req/일 (0원)</text>
              </g>
              <g class="arch-node" data-id="infra-gha-smart" onclick="selectNode('infra-gha-smart')">
                <rect class="node-bg" x="294" y="54" width="256" height="134" rx="10" fill="var(--card)" stroke="var(--c1)" stroke-width="1.6"/>
                <text x="306" y="77" font-size="13" font-weight="700" fill="var(--fg)">smart-alert.yml (메인)</text>
                <text x="306" y="97" font-size="12" fill="var(--muted)">ubuntu-latest · Py 3.11 · 8m</text>
                <text x="306" y="115" font-size="12" fill="var(--muted)">smart_dispatcher.py (알림)</text>
                <text x="306" y="133" font-size="12" fill="var(--muted)">+ generate_web.py (fatal=T)</text>
                <text x="306" y="151" font-size="12" fill="var(--muted)">Secrets: DART/TG/PNL/GH</text>
                <text x="306" y="171" font-size="12" fill="var(--c1)">actions/cache@v6 (state/)</text>
              </g>
              <g class="arch-node" data-id="infra-gha-pages" onclick="selectNode('infra-gha-pages')">
                <rect class="node-bg" x="566" y="54" width="248" height="134" rx="10" fill="var(--card)" stroke="var(--success)" stroke-width="1.6"/>
                <text x="578" y="77" font-size="13" font-weight="700" fill="var(--fg)">deploy-web.yml &amp; Pages</text>
                <text x="578" y="97" font-size="12" fill="var(--muted)">push(src/data) · 15m timeout</text>
                <text x="578" y="115" font-size="12" fill="var(--muted)">concurrency: pages 직렬</text>
                <text x="578" y="133" font-size="12" fill="var(--muted)">parkseungbin1.github.io</text>
                <text x="578" y="151" font-size="12" fill="var(--muted)">dist/index.html + PWA</text>
                <text x="578" y="171" font-size="12" fill="var(--success)">암호화 PnL·아키텍처 내장</text>
              </g>
              <g class="arch-node" data-id="infra-repo" onclick="selectNode('infra-repo')">
                <rect class="node-bg" x="294" y="204" width="520" height="120" rx="10" fill="var(--card)" stroke="var(--border)" stroke-width="1.6"/>
                <text x="306" y="227" font-size="13" font-weight="700" fill="var(--fg)">GitHub Dual Repositories &amp; Git Auto-Persist</text>
                <text x="306" y="248" font-size="12" fill="var(--muted)">• binistock: data/*.json 자동 커밋 [skip ci] + rebase -X theirs (3회)</text>
                <text x="306" y="268" font-size="12" fill="var(--muted)">• 14:50~15:30 조건식 푸시 시 [skip ci] 생략 → deploy-web 즉시 재빌드</text>
                <text x="306" y="288" font-size="12" fill="var(--muted)">• kiwoom-auto-trader: git_sync.py 동기화 · .env .gitignore 격리</text>
                <text x="306" y="308" font-size="12" fill="var(--c1)">• 보조: market-score.yml(8m) · disclosure-alert.yml(10m)</text>
              </g>
              <g class="arch-node" data-id="infra-ext-naver" onclick="selectNode('infra-ext-naver')">
                <rect class="node-bg" x="864" y="54" width="350" height="104" rx="10" fill="var(--card)" stroke="var(--c2)" stroke-width="1.5"/>
                <text x="876" y="77" font-size="13" font-weight="700" fill="var(--fg)">국내 시세 · 수급 · 차트 · 글로벌</text>
                <text x="876" y="97" font-size="12" fill="var(--muted)">• Naver (m.stock / polling / fchart XML)</text>
                <text x="876" y="115" font-size="12" fill="var(--muted)">• FinanceDataReader · AwakePlus</text>
                <text x="876" y="133" font-size="12" fill="var(--c2)">• Yahoo v8 (NQ=F, ^TNX) · CNN F&amp;G</text>
              </g>
              <g class="arch-node" data-id="infra-ext-dart" onclick="selectNode('infra-ext-dart')">
                <rect class="node-bg" x="864" y="172" width="350" height="76" rx="10" fill="var(--card)" stroke="var(--c2)" stroke-width="1.5"/>
                <text x="876" y="195" font-size="13" font-weight="700" fill="var(--fg)">OpenDART · 글로벌 경제 캘린더</text>
                <text x="876" y="215" font-size="12" fill="var(--muted)">• opendart (list.json / document.xml ZIP)</text>
                <text x="876" y="233" font-size="12" fill="var(--muted)">• Investing(curl_cffi) → FF+TE+Naver 폴백</text>
              </g>
              <g class="arch-node" data-id="infra-ext-tg" onclick="selectNode('infra-ext-tg')">
                <rect class="node-bg" x="864" y="260" width="350" height="64" rx="10" fill="var(--card)" stroke="var(--primary)" stroke-width="1.6"/>
                <text x="876" y="283" font-size="13" font-weight="700" fill="var(--fg)">Telegram Bot API &amp; Open-Meteo</text>
                <text x="876" y="305" font-size="12" fill="var(--muted)">• 9대 정기 리포트 + 체결/경고 푸시 + 날씨</text>
              </g>
              <g class="arch-node" data-id="infra-local-qt" onclick="selectNode('infra-local-qt')">
                <rect class="node-bg" x="24" y="410" width="254" height="146" rx="10" fill="var(--card)" stroke="var(--c3)" stroke-width="1.6"/>
                <text x="36" y="433" font-size="13" font-weight="700" fill="var(--fg)">Qt Main Thread (app_window)</text>
                <text x="36" y="453" font-size="12" fill="var(--muted)">• Windows Mutex 단일실행 보장</text>
                <text x="36" y="471" font-size="12" fill="var(--muted)">• timer_1s (1s/3s 감시·스케줄)</text>
                <text x="36" y="489" font-size="12" fill="var(--muted)">• timer_5s (예수금·잔고·WS)</text>
                <text x="36" y="507" font-size="12" fill="var(--muted)">• QTextEditLogger pyqtSignal</text>
                <text x="36" y="527" font-size="12" fill="var(--c3)">main_gui.py / BiniStock_GUI.vbs</text>
              </g>
              <g class="arch-node" data-id="infra-local-workers" onclick="selectNode('infra-local-workers')">
                <rect class="node-bg" x="294" y="410" width="260" height="146" rx="10" fill="var(--card)" stroke="var(--warning)" stroke-width="1.6"/>
                <text x="306" y="433" font-size="13" font-weight="700" fill="var(--fg)">백그라운드 스레드 &amp; 3중 RLock</text>
                <text x="306" y="453" font-size="12" fill="var(--muted)">• WS Daemon (asyncio 0.1s 틱)</text>
                <text x="306" y="471" font-size="12" fill="var(--muted)">• Async 조건식동기화 (09:00~30억제)</text>
                <text x="306" y="489" font-size="12" fill="var(--muted)">• 19:48 야간 리스크청산 워커</text>
                <text x="306" y="507" font-size="12" fill="var(--muted)">• Subprocess 폴백 (45s/125s)</text>
                <text x="306" y="527" font-size="12" fill="var(--warning)">• _token_lock · _http_lock · pm._lock</text>
              </g>
              <g class="arch-node" data-id="infra-local-sec" onclick="selectNode('infra-local-sec')">
                <rect class="node-bg" x="570" y="410" width="244" height="146" rx="10" fill="var(--card)" stroke="var(--border)" stroke-width="1.6"/>
                <text x="582" y="433" font-size="13" font-weight="700" fill="var(--fg)">로컬 보안 · 원자적 저장소</text>
                <text x="582" y="453" font-size="12" fill="var(--muted)">• .env (AppKey/Secret/계좌)</text>
                <text x="582" y="471" font-size="12" fill="var(--muted)">• positions.json (.tmp→replace)</text>
                <text x="582" y="489" font-size="12" fill="var(--muted)">• trade_history.json (ka10073)</text>
                <text x="582" y="507" font-size="12" fill="var(--muted)">• master_codes.json (2,879종목)</text>
                <text x="582" y="527" font-size="12" fill="var(--success)">PBKDF2-HMAC-SHA256 텔레메트리</text>
              </g>
              <g class="arch-node" data-id="infra-local-bridge" onclick="selectNode('infra-local-bridge')">
                <rect class="node-bg" x="24" y="574" width="790" height="138" rx="10" fill="var(--card)" stroke="var(--primary)" stroke-width="1.5"/>
                <text x="36" y="597" font-size="13" font-weight="700" fill="var(--fg)">클라우드 ↔ 로컬 연동 &amp; 다중 폴백 (Zero-Downtime Bridge)</text>
                <text x="36" y="618" font-size="12" fill="var(--muted)">1. 대시보드: Pages (?_nocache, 6s) → 로컬 dist/ → 15:27 미갱신 시 recommender.py 125s 격리 폴백</text>
                <text x="36" y="638" font-size="12" fill="var(--muted)">2. 조건식 푸시: 12:56/13:56/15:06/15:18/15:32/19:36 Contents API PUT(토큰有) / git CLI(토큰無)</text>
                <text x="36" y="658" font-size="12" fill="var(--muted)">3. 로컬 초고속 채점: 누락 HTS 종목 score_condition_items_only() 45s 서브프로세스 (__COND_JSON__)</text>
                <text x="36" y="678" font-size="12" fill="var(--muted)">4. 텔레메트리 미러: 체결 즉시 PBKDF2 암호화 → GitHub 자동 업로드 → 웹 PnL 캘린더</text>
                <text x="36" y="698" font-size="12" fill="var(--primary)">5. 19:48 야간방어: NQ=F≤-1.5% · VIX 급등 · 네이버 악재 16키워드 → cur*0.997 지정가 청산</text>
              </g>
              <g class="arch-node" data-id="infra-kw-rest" onclick="selectNode('infra-kw-rest')">
                <rect class="node-bg" x="864" y="410" width="350" height="158" rx="10" fill="var(--card)" stroke="var(--error)" stroke-width="1.8"/>
                <text x="876" y="433" font-size="13" font-weight="700" fill="var(--fg)">Kiwoom REST API (api.kiwoom.com)</text>
                <text x="876" y="453" font-size="12" fill="var(--muted)">• Auth: /oauth2/token (401/8005 자동갱신)</text>
                <text x="876" y="471" font-size="12" fill="var(--muted)">• 계좌(1.15s): kt00001·kt00018·ka10073·kt00007·ka10075</text>
                <text x="876" y="489" font-size="12" fill="var(--muted)">• 주문(No Retry): kt10000·kt10001·kt10003(취소)</text>
                <text x="876" y="507" font-size="12" fill="var(--muted)">  시장가[KRX] / 지정가[SOR: NXT + KRX 애프터 16~20시]</text>
                <text x="876" y="525" font-size="12" fill="var(--muted)">• 시세/수급/차트: ka10001(_AL)·ka10059·ka10081/80</text>
                <text x="876" y="543" font-size="12" fill="var(--error)">• 프로그램: ka90008(30분)·ka90013(일별)</text>
              </g>
              <g class="arch-node" data-id="infra-kw-ws" onclick="selectNode('infra-kw-ws')">
                <rect class="node-bg" x="864" y="582" width="350" height="130" rx="10" fill="var(--card)" stroke="var(--warning)" stroke-width="1.6"/>
                <text x="876" y="605" font-size="13" font-weight="700" fill="var(--fg)">Kiwoom WebSocket (:10000)</text>
                <text x="876" y="625" font-size="12" fill="var(--muted)">• 상시 세션: LOGIN → REG(04/0B/0D) → REAL(0.1s)</text>
                <text x="876" y="643" font-size="12" fill="var(--muted)">  PING 에코 · 코드별 1.5s 쿨다운</text>
                <text x="876" y="661" font-size="12" fill="var(--muted)">• 단발 조건식: LOGIN → CNSRLST → CNSRREQ</text>
                <text x="876" y="679" font-size="12" fill="var(--muted)">  ('60일이상추가 1000억', 8s/6s timeout)</text>
                <text x="876" y="699" font-size="12" fill="var(--warning)">09:00~09:30 보유 중 조건식 WS 억제</text>
              </g>
              <path d="M 248 114 L 292 114" stroke="var(--warning)" stroke-width="2" fill="none" marker-end="url(#i-w)" class="flow-line"/>
              <path d="M 248 256 C 270 256, 270 148, 292 148" stroke="var(--c5)" stroke-width="1.6" stroke-dasharray="4 4" fill="none" marker-end="url(#i-p)"/>
              <path d="M 550 121 L 564 121" stroke="var(--success)" stroke-width="2" fill="none" marker-end="url(#i-s)" class="flow-line"/>
              <path d="M 814 102 L 862 102" stroke="var(--primary)" stroke-width="1.8" fill="none" marker-end="url(#i-p)"/>
              <path d="M 690 188 L 690 352 L 424 352 L 424 408" stroke="var(--success)" stroke-width="2.2" fill="none" marker-end="url(#i-s)" class="flow-line"/>
              <path d="M 814 486 L 862 486" stroke="var(--error)" stroke-width="2.2" fill="none" marker-end="url(#i-e)" class="flow-line"/>
              <path d="M 814 646 L 862 646" stroke="var(--warning)" stroke-width="2.2" fill="none" marker-end="url(#i-w)" class="flow-line"/>
            </svg>
          </div>

          <!-- 2. DATA -->
          <div id="view-data" class="hidden" style="min-width:1060px;">
            <svg viewBox="0 0 1240 760" style="width:100%;height:auto;" xmlns="http://www.w3.org/2000/svg">
              <defs>
                <marker id="d-p" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0 1 L10 5 L0 9z" fill="var(--primary)"/></marker>
                <marker id="d-w" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0 1 L10 5 L0 9z" fill="var(--warning)"/></marker>
                <marker id="d-s" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0 1 L10 5 L0 9z" fill="var(--success)"/></marker>
              </defs>
              <rect x="12" y="12" width="276" height="736" rx="13" fill="var(--bg)" stroke="var(--c2)" stroke-width="1.5" stroke-dasharray="5 4"/>
              <text x="24" y="36" font-size="13" font-weight="700" fill="var(--c2)">① 원천 수집 &amp; 폴백 체인</text>
              <rect x="308" y="12" width="302" height="736" rx="13" fill="var(--bg)" stroke="var(--c1)" stroke-width="1.5" stroke-dasharray="5 4"/>
              <text x="320" y="36" font-size="13" font-weight="700" fill="var(--c1)">② 퀀트 스코어링 · 수식 변환</text>
              <rect x="630" y="12" width="310" height="736" rx="13" fill="var(--bg)" stroke="var(--warning)" stroke-width="1.5" stroke-dasharray="5 4"/>
              <text x="642" y="36" font-size="13" font-weight="700" fill="var(--warning)">③ 영속화 저장소 (19 JSON)</text>
              <rect x="960" y="12" width="268" height="736" rx="13" fill="var(--bg)" stroke="var(--success)" stroke-width="1.5" stroke-dasharray="5 4"/>
              <text x="972" y="36" font-size="13" font-weight="700" fill="var(--success)">④ 계약 소비 &amp; 자가학습 폐루프</text>

              <g class="arch-node" data-id="data-in-pool" onclick="selectNode('data-in-pool')">
                <rect class="node-bg" x="24" y="54" width="252" height="150" rx="10" fill="var(--card)" stroke="var(--c2)" stroke-width="1.5"/>
                <text x="36" y="77" font-size="13" font-weight="700" fill="var(--fg)">KRX 실시간 종목 풀 &amp; 차트</text>
                <text x="36" y="97" font-size="12" fill="var(--muted)">• Naver 시총/상승 + Top60 polling</text>
                <text x="36" y="115" font-size="12" fill="var(--muted)">• fchart XML (65일봉·420분봉)</text>
                <text x="36" y="133" font-size="12" fill="var(--muted)">• integration (dealTrend[:6])</text>
                <text x="36" y="153" font-size="12" fill="var(--c2)">폴백: &lt;50건 → fdr.StockListing</text>
                <text x="36" y="173" font-size="12" fill="var(--muted)">보통주: 끝자리 '0' · ETF 배제</text>
              </g>
              <g class="arch-node" data-id="data-in-macro" onclick="selectNode('data-in-macro')">
                <rect class="node-bg" x="24" y="220" width="252" height="150" rx="10" fill="var(--card)" stroke="var(--c2)" stroke-width="1.5"/>
                <text x="36" y="243" font-size="13" font-weight="700" fill="var(--fg)">글로벌 거시 · 이벤트 · 수급</text>
                <text x="36" y="263" font-size="12" fill="var(--muted)">• Yahoo: NQ=F(25p), ^TNX(4p)</text>
                <text x="36" y="281" font-size="12" fill="var(--muted)">• Naver: SOX·VIX·FX·KOSPI/Q</text>
                <text x="36" y="299" font-size="12" fill="var(--muted)">• CNN F&amp;G · AwakePlus 섹터</text>
                <text x="36" y="319" font-size="12" fill="var(--c2)">• Investing(curl_cffi 3회재시도)</text>
                <text x="36" y="339" font-size="12" fill="var(--muted)">  &lt;3건 → FF+TE+Naver 병합</text>
              </g>
              <g class="arch-node" data-id="data-in-dart" onclick="selectNode('data-in-dart')">
                <rect class="node-bg" x="24" y="386" width="252" height="148" rx="10" fill="var(--card)" stroke="var(--c2)" stroke-width="1.5"/>
                <text x="36" y="409" font-size="13" font-weight="700" fill="var(--fg)">DART 공시 · 26종 위험필터</text>
                <text x="36" y="429" font-size="12" fill="var(--muted)">• OpenDART list.json / ZIP XML</text>
                <text x="36" y="447" font-size="12" fill="var(--muted)">• 네이버 공시 8건 + 뉴스 30건</text>
                <text x="36" y="467" font-size="12" fill="var(--error)">• 26개 toxic_keywords 차단</text>
                <text x="36" y="485" font-size="12" fill="var(--muted)">  (T1/5: 7일 · T2/4: 14일)</text>
                <text x="36" y="505" font-size="12" fill="var(--c2)">status=014 시 seen 미기록</text>
              </g>
              <g class="arch-node" data-id="data-in-kw" onclick="selectNode('data-in-kw')">
                <rect class="node-bg" x="24" y="550" width="252" height="182" rx="10" fill="var(--card)" stroke="var(--error)" stroke-width="1.6"/>
                <text x="36" y="573" font-size="13" font-weight="700" fill="var(--fg)">키움 실전 실시간 스트림</text>
                <text x="36" y="593" font-size="12" fill="var(--muted)">• kt00001 예수금 / kt00018 잔고</text>
                <text x="36" y="611" font-size="12" fill="var(--muted)">• ka10073 손익 / kt00007 체결</text>
                <text x="36" y="629" font-size="12" fill="var(--muted)">• ka10001(_AL) · ka10059 수급</text>
                <text x="36" y="647" font-size="12" fill="var(--muted)">• ka90008 프로그램 · ka10080 5분봉</text>
                <text x="36" y="667" font-size="12" fill="var(--error)">• WS 04/0B 틱 + CNSRREQ 조건식</text>
                <text x="36" y="689" font-size="12" fill="var(--muted)">  ('60일이상추가 1000억')</text>
              </g>

              <g class="arch-node" data-id="data-proc-risk" onclick="selectNode('data-proc-risk')">
                <rect class="node-bg" x="320" y="54" width="278" height="182" rx="10" fill="var(--card)" stroke="var(--c1)" stroke-width="1.6"/>
                <text x="332" y="77" font-size="13" font-weight="700" fill="var(--fg)">AI Risk Score v2.0 (10-Factor)</text>
                <text x="332" y="97" font-size="12" fill="var(--muted)">• NQ=F(25) + KRX(18) + 수급(15)</text>
                <text x="332" y="115" font-size="12" fill="var(--muted)">• 윗꼬리·폭(12) + SOX(10) + FX(8)</text>
                <text x="332" y="133" font-size="12" fill="var(--muted)">• VIX(5) + US10Y(4) + CNN(3)</text>
                <text x="332" y="151" font-size="12" fill="var(--warning)">• 국장 디커플링 가드: +8점</text>
                <text x="332" y="171" font-size="12" fill="var(--muted)">• 4단계: ≤40 / 41~60 / 61~70 / &gt;70</text>
                <text x="332" y="191" font-size="12" fill="var(--c1)">• 웹: health=100-risk / 숨김 span 전달</text>
              </g>
              <g class="arch-node" data-id="data-proc-5track" onclick="selectNode('data-proc-5track')">
                <rect class="node-bg" x="320" y="252" width="278" height="190" rx="10" fill="var(--card)" stroke="var(--primary)" stroke-width="1.6"/>
                <text x="332" y="275" font-size="13" font-weight="700" fill="var(--fg)">5-Track + 조건식 채점 엔진</text>
                <text x="332" y="295" font-size="12" fill="var(--muted)">• T1 종가: Base40+거래13+SR14…</text>
                <text x="332" y="313" font-size="12" fill="var(--muted)">• T2 스윙: 대금상위45 + 내 조건식 심사</text>
                <text x="332" y="331" font-size="12" fill="var(--muted)">• T4 눌림(-10%↓ 제외) ⚔ T2 점수경합</text>
                <text x="332" y="349" font-size="12" fill="var(--primary)">• T5 조건식: T1수식 + 더블컨펌(+4.0)</text>
                <text x="332" y="369" font-size="12" fill="var(--warning)">• 공통캡: toxic/F→74 · 이격/SR→84</text>
                <text x="332" y="389" font-size="12" fill="var(--muted)">• 420분봉 VWAP·오전덤핑·소각가점</text>
              </g>
              <g class="arch-node" data-id="data-proc-kelly" onclick="selectNode('data-proc-kelly')">
                <rect class="node-bg" x="320" y="458" width="278" height="152" rx="10" fill="var(--card)" stroke="var(--c5)" stroke-width="1.6"/>
                <text x="332" y="481" font-size="13" font-weight="700" fill="var(--fg)">투입 비중 (고정 60% · 칼만 참고)</text>
                <text x="332" y="501" font-size="12" fill="var(--muted)">• INVEST_PCT_FIXED 60% (리스크 ≤60)</text>
                <text x="332" y="519" font-size="12" fill="var(--muted)">• 손실 브레이크 → 40% (낙폭·첫 15건)</text>
                <text x="332" y="537" font-size="12" fill="var(--muted)">• 칼만 [25~72%]은 로그 참고값</text>
                <text x="332" y="557" font-size="12" fill="var(--c5)">• 역추세(61~70) 소액 · 패닉(&gt;70) 0%</text>
                <text x="332" y="577" font-size="12" fill="var(--muted)">• 방식 C 배분 (스윙 = 종가와 같은 금액)</text>
              </g>
              <g class="arch-node" data-id="data-proc-track" onclick="selectNode('data-proc-track')">
                <rect class="node-bg" x="320" y="626" width="278" height="106" rx="10" fill="var(--card)" stroke="var(--border)" stroke-width="1.5"/>
                <text x="332" y="649" font-size="13" font-weight="700" fill="var(--fg)">트랙레코드 &amp; 체결 대사</text>
                <text x="332" y="669" font-size="12" fill="var(--muted)">• 15:35 이후 당일 일봉 확정 가드</text>
                <text x="332" y="687" font-size="12" fill="var(--muted)">• 스윙 10일 손절종목 재진입 차단</text>
                <text x="332" y="707" font-size="12" fill="var(--muted)">• ka10073+kt00007 부분합 중복제거</text>
              </g>

              <g class="arch-node" data-id="data-st-track" onclick="selectNode('data-st-track')">
                <rect class="node-bg" x="642" y="54" width="286" height="182" rx="10" fill="var(--card)" stroke="var(--warning)" stroke-width="1.6"/>
                <text x="654" y="77" font-size="13" font-weight="700" fill="var(--fg)">웹 트랙레코드 · 메타 (Git 6종)</text>
                <text x="654" y="97" font-size="12" fill="var(--muted)">1. betting_track_record.json (30d)</text>
                <text x="654" y="115" font-size="12" fill="var(--muted)">2. swing_track_record.json (35d)</text>
                <text x="654" y="133" font-size="12" fill="var(--muted)">3. condition_track_record.json (60건)</text>
                <text x="654" y="151" font-size="12" fill="var(--muted)">4. daily_market_meta.json</text>
                <text x="654" y="169" font-size="12" fill="var(--muted)">5. market_flow_cache.json</text>
                <text x="654" y="187" font-size="12" fill="var(--muted)">6. web_disclosure_cache.json</text>
                <text x="654" y="211" font-size="12" fill="var(--warning)">Atomic .tmp→replace + Git 커밋</text>
              </g>
              <g class="arch-node" data-id="data-st-event" onclick="selectNode('data-st-event')">
                <rect class="node-bg" x="642" y="252" width="286" height="140" rx="10" fill="var(--card)" stroke="var(--border)" stroke-width="1.5"/>
                <text x="654" y="275" font-size="13" font-weight="700" fill="var(--fg)">이벤트 · 공시 캐시 (4종)</text>
                <text x="654" y="295" font-size="12" fill="var(--muted)">7. global_event_master.json</text>
                <text x="654" y="313" font-size="12" fill="var(--muted)">8. event_risk_cache.json (RED/YEL)</text>
                <text x="654" y="331" font-size="12" fill="var(--muted)">9. event_track_record.json (≥5%)</text>
                <text x="654" y="349" font-size="12" fill="var(--muted)">10. state/disclosure_state.json</text>
                <text x="654" y="371" font-size="12" fill="var(--c1)">   (GH Actions Cache v6)</text>
              </g>
              <g class="arch-node" data-id="data-st-bridge" onclick="selectNode('data-st-bridge')">
                <rect class="node-bg" x="642" y="408" width="286" height="128" rx="10" fill="var(--card)" stroke="var(--primary)" stroke-width="1.6"/>
                <text x="654" y="431" font-size="13" font-weight="700" fill="var(--fg)">양방향 브리지 &amp; 암호화 (2종)</text>
                <text x="654" y="451" font-size="12" fill="var(--muted)">11. kiwoom_condition_cache.json</text>
                <text x="654" y="469" font-size="12" fill="var(--muted)">12. live_trade_telemetry.json</text>
                <text x="654" y="489" font-size="12" fill="var(--primary)">   PBKDF2-HMAC-SHA256 100k</text>
                <text x="654" y="509" font-size="12" fill="var(--muted)">   salt+nonce+HMAC+CTR</text>
              </g>
              <g class="arch-node" data-id="data-st-bot" onclick="selectNode('data-st-bot')">
                <rect class="node-bg" x="642" y="552" width="286" height="180" rx="10" fill="var(--card)" stroke="var(--c3)" stroke-width="1.6"/>
                <text x="654" y="575" font-size="13" font-weight="700" fill="var(--fg)">로컬 매매봇 원장 (3종 Atomic)</text>
                <text x="654" y="595" font-size="12" fill="var(--muted)">13. positions.json (30개 필드)</text>
                <text x="654" y="613" font-size="12" fill="var(--muted)">    pending_ah_tp1_qty 추적</text>
                <text x="654" y="633" font-size="12" fill="var(--muted)">14. trade_history.json (11액션)</text>
                <text x="654" y="653" font-size="12" fill="var(--muted)">15. master_codes.json (2,879)</text>
                <text x="654" y="683" font-size="12" fill="var(--c3)">.tmp flush → Path.replace</text>
              </g>

              <g class="arch-node" data-id="data-out-html" onclick="selectNode('data-out-html')">
                <rect class="node-bg" x="972" y="54" width="244" height="182" rx="10" fill="var(--card)" stroke="var(--success)" stroke-width="1.6"/>
                <text x="984" y="77" font-size="13" font-weight="700" fill="var(--fg)">HTML/DOM 파싱 계약</text>
                <text x="984" y="97" font-size="12" fill="var(--muted)">• dist/index.html (정적 SSR)</text>
                <text x="984" y="115" font-size="12" fill="var(--muted)">• .risk-score-num (숨김)</text>
                <text x="984" y="133" font-size="12" fill="var(--muted)">• #rec-closing / #rec-swing</text>
                <text x="984" y="151" font-size="12" fill="var(--muted)">  #rec-breakout / #rec-condition</text>
                <text x="984" y="171" font-size="12" fill="var(--success)">• __DPNL_ENC__ / __ARCH_ENC__</text>
              </g>
              <g class="arch-node" data-id="data-out-dc" onclick="selectNode('data-out-dc')">
                <rect class="node-bg" x="972" y="252" width="244" height="174" rx="10" fill="var(--card)" stroke="var(--warning)" stroke-width="1.6"/>
                <text x="984" y="275" font-size="13" font-weight="700" fill="var(--fg)">DashboardClient 소비기</text>
                <text x="984" y="295" font-size="12" fill="var(--muted)">• Regex + __COND_JSON__</text>
                <text x="984" y="313" font-size="12" fill="var(--muted)">• DOUBLE_CONFIRMED 병합</text>
                <text x="984" y="331" font-size="12" fill="var(--muted)">• 티어: 100/90/80/65%</text>
                <text x="984" y="351" font-size="12" fill="var(--warning)">• price &gt; budget×1.25 스킵</text>
                <text x="984" y="371" font-size="12" fill="var(--muted)">• 비보통주 2중 차단</text>
              </g>
              <g class="arch-node" data-id="data-out-tg" onclick="selectNode('data-out-tg')">
                <rect class="node-bg" x="972" y="442" width="244" height="114" rx="10" fill="var(--card)" stroke="var(--primary)" stroke-width="1.5"/>
                <text x="984" y="465" font-size="13" font-weight="700" fill="var(--fg)">텔레그램 통합 리포팅</text>
                <text x="984" y="485" font-size="12" fill="var(--muted)">• 9대 정기 리포트 + 15:35</text>
                <text x="984" y="503" font-size="12" fill="var(--muted)">• 체결·익절·비상손절 푸시</text>
                <text x="984" y="523" font-size="12" fill="var(--primary)">HTML 자동 분할 발송</text>
              </g>
              <g class="arch-node" data-id="data-out-loop" onclick="selectNode('data-out-loop')">
                <rect class="node-bg" x="972" y="572" width="244" height="160" rx="10" fill="var(--card)" stroke="var(--c5)" stroke-width="1.6"/>
                <text x="984" y="595" font-size="13" font-weight="700" fill="var(--fg)">자가학습 폐루프</text>
                <text x="984" y="615" font-size="12" fill="var(--muted)">1. 체결 → trade_history</text>
                <text x="984" y="633" font-size="12" fill="var(--muted)">2. 15:35 트랙레코드 확정</text>
                <text x="984" y="651" font-size="12" fill="var(--muted)">3. 손실 브레이크 점검(60→40%)</text>
                <text x="984" y="669" font-size="12" fill="var(--muted)">4. 10일 손절제외·승리섹터</text>
                <text x="984" y="693" font-size="12" fill="var(--c5)">익일 투입 비중 반영</text>
              </g>
              <path d="M 276 128 L 318 128" stroke="var(--primary)" stroke-width="1.8" fill="none" marker-end="url(#d-p)" class="flow-line"/>
              <path d="M 276 294 L 318 294" stroke="var(--primary)" stroke-width="1.8" fill="none" marker-end="url(#d-p)" class="flow-line"/>
              <path d="M 276 640 C 296 640, 296 534, 318 534" stroke="var(--warning)" stroke-width="1.8" fill="none" marker-end="url(#d-w)"/>
              <path d="M 598 144 L 640 144" stroke="var(--warning)" stroke-width="1.8" fill="none" marker-end="url(#d-w)" class="flow-line"/>
              <path d="M 598 346 L 640 346" stroke="var(--warning)" stroke-width="1.8" fill="none" marker-end="url(#d-w)"/>
              <path d="M 598 534 L 640 534" stroke="var(--primary)" stroke-width="1.8" fill="none" marker-end="url(#d-p)"/>
              <path d="M 928 144 L 970 144" stroke="var(--success)" stroke-width="2" fill="none" marker-end="url(#d-s)" class="flow-line"/>
              <path d="M 1094 236 L 1094 250" stroke="var(--warning)" stroke-width="2" fill="none" marker-end="url(#d-w)" class="flow-line"/>
              <path d="M 928 650 L 970 650" stroke="var(--primary)" stroke-width="1.8" fill="none" marker-end="url(#d-p)" class="flow-line"/>
            </svg>
          </div>


          <!-- 4. VERSION (구 → 신) -->
          <div id="view-version" class="hidden" style="min-width:920px;padding:6px 4px;">
            <p style="margin:0 0 10px;font-size:13px;color:var(--muted);">기준일 <b style="color:var(--fg);">2026-12-11</b> · 구버전 = 2026-12-10까지 · 신버전 칸 = <b style="color:var(--fg);">2026-12-18 현재 실전값</b>(봇 재시작 후 적용). 성과 숫자는 12-11 당시 2023-04~2026-12 정규장 일봉 백테스트, 비용 0.3% 포함.</p>
            <table class="ver-table">
              <tr><th style="width:17%;">항목</th><th style="width:27%;">구버전</th><th style="width:33%;">신버전</th><th>파일 · 설정</th></tr>
              <tr class="grp"><td colspan="4">🎯 종가베팅 (15:20 매수 → 다음 날 09:00 매도)</td></tr>
              <tr><td>지수 조건</td><td class="old">코스피·코스닥 <b>둘 다</b> 20일선 위</td><td class="new">코스닥만 20일선 위</td><td class="mono">CLOSING_INDEX_MA20_MODE=kosdaq</td></tr>
              <tr><td>점수 기준</td><td class="old">90점 (완화장 85점, 실제로는 대시보드 90점 고정)</td><td class="new">항상 80점 (12-17 85→80)</td><td class="mono">MIN_CLOSING_AI_SCORE · CLOSING_MIN_SCORE</td></tr>
              <tr><td>상승끼 제외</td><td class="old">없음</td><td class="new">과거 224거래일 +5% 다음 날 시가 갭 평균이 마이너스(2회↑)면 제외</td><td class="mono">closing_filters · CLOSING_GAP_LOOKBACK_DAYS</td></tr>
              <tr><td>과열 방지</td><td class="old">없음</td><td class="new">5일선 이격 12% 이하 + 20일선 이격 20% 이하 (하락장도 같음 · 12-18 안 A, 12-17 10%, 12-16 8%)</td><td class="mono">CLOSING_D5_MAX_PCT(_BEAR) · CLOSING_D20_MAX_PCT</td></tr>
              <tr><td>규모·등락</td><td class="old">대금 300억↑ · 회전율 3% · 등락 +3.5~10%(S급 15%)</td><td class="new">대금 300억~2,000억 · 회전율 5%↑ · 등락 +3.5~15% (12-17)</td><td class="mono">CLOSING_MAX_AMOUNT_EOK · recommender</td></tr>
              <tr><td>아침 청산</td><td class="old">09:00:15 시초가 전량</td><td class="new">시가 플러스면 09:00:15 즉시 · 마이너스면 09:10 전량(그 사이 -6% 비상손절) (12-18)</td><td class="mono">CLOSING_NEG_GRACE_MINUTES · _STOP_PCT</td></tr>
              <tr><td>추세 조건</td><td class="old">없음</td><td class="new">15:20 현재가가 5일선 위 + 120일선 위</td><td class="mono">CLOSING_REQUIRE_MA5 / MA120</td></tr>
              <tr><td>걸렸을 때</td><td class="old">-</td><td class="new">대시보드: 관망 표시 후 다음 통과 종목을 카드로 · 봇: 대체 후보(최대 3) 심사, 없으면 자리 비움 · 조회·계산 실패면 그 종목은 안 삼(FILTER_FAIL_SKIP) → 대체 후보 심사 · 웹 카드엔 "⚠️필터 확인 실패" 표시</td><td class="mono">recommender · position_manager</td></tr>
              <tr><td>성과 (1건 평균)</td><td class="old">-0.02% · PF 0.98 · 4년 402건</td><td class="new">+0.77% · PF 2.66 · 4년 218건 · 하락장 +1.50%</td><td class="mono">docs/reports/종가베팅_현재상태_재점검</td></tr>
              <tr class="grp"><td colspan="4">🚀 스윙 (15:20 매수 → 최대 5일)</td></tr>
              <tr><td>지수 조건</td><td class="old">두 지수 20·60일선 위</td><td class="new">그대로</td><td class="mono">SWING_REQUIRE_INDEX_MA20/60</td></tr>
              <tr><td>상승끼 제외</td><td class="old">없음</td><td class="new">과거 120거래일 기준 (224일은 2022 검증에서 나빠서 안 씀)</td><td class="mono">swing_filters · SWING_GAP_LOOKBACK_DAYS</td></tr>
              <tr><td>1년 고점 위치</td><td class="old">없음</td><td class="new">1년(250일) 최고가 대비 -15% 이내만 (12-17 20→15) · 시총 1조↑ · 20일선 이격 8% 이내</td><td class="mono">SWING_NEAR_HIGH_PCT=15</td></tr>
              <tr><td>실적 발표</td><td class="old">없음</td><td class="new">작년 같은 시기 기준 5거래일 안에 잠정실적 예상이면 신규 매수 안 함 (DART I002)</td><td class="mono">SWING_EARNINGS_BLOCK_DAYS=5</td></tr>
              <tr><td>성과 (1건 평균)</td><td class="old">+0.47% · PF 1.29 · 2022 검증 -0.94%</td><td class="new">+0.97% · PF 1.68 · 2022 검증 +0.35%</td><td class="mono">docs/reports/2단계_스윙개선</td></tr>
              <tr class="grp"><td colspan="4">💰 자금 배분</td></tr>
              <tr><td>종목당 금액</td><td class="old">총 투입금 ÷ (보유+당일 통과 종목 수, 최소 2·최대 3) · 스윙 ×1.0(12-13 전 ×0.70) — 15:10에 고정</td><td class="new">15:20에 종가 자리가 지수·필터로 비고 대체도 없으면 남은 종목 금액을 다시 나눔 (예: ÷3 → ÷2, 상한 총투입금 절반)</td><td class="mono">alloc_divisor · REALLOC_ON_FILTER_SKIP</td></tr>
              <tr class="grp"><td colspan="4">🧩 종가와 스윙은 맞는 조건이 다름</td></tr>
              <tr><td>추세 조건</td><td class="old" colspan="2">종가 = <b>120일선 위 + 5일선 위</b> (1년 고점 근처는 하룻밤 보유에 오히려 나쁨) · 스윙 = <b>1년 고점 -15% 이내</b> (강한 종목의 눌림)</td><td class="mono">-</td></tr>
            </table>
          </div>

          <!-- 3. APPLICATION -->
          <div id="view-app" class="hidden" style="min-width:1060px;">
            <svg viewBox="0 0 1240 760" style="width:100%;height:auto;" xmlns="http://www.w3.org/2000/svg">
              <defs>
                <marker id="a-p" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0 1 L10 5 L0 9z" fill="var(--primary)"/></marker>
                <marker id="a-w" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0 1 L10 5 L0 9z" fill="var(--warning)"/></marker>
                <marker id="a-s" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0 1 L10 5 L0 9z" fill="var(--success)"/></marker>
              </defs>
              <rect x="12" y="12" width="584" height="736" rx="13" fill="var(--bg)" stroke="var(--c1)" stroke-width="1.6" stroke-dasharray="5 4"/>
              <text x="26" y="36" font-size="13" font-weight="700" fill="var(--c1)">APP A · Stock-News-and-Schedule (클라우드 퀀트 &amp; PWA)</text>
              <rect x="644" y="12" width="584" height="736" rx="13" fill="var(--bg)" stroke="var(--c3)" stroke-width="1.6" stroke-dasharray="5 4"/>
              <text x="658" y="36" font-size="13" font-weight="700" fill="var(--c3)">APP B · kiwoom-auto-trader (로컬 실전 자동매매 엔진)</text>

              <g class="arch-node" data-id="app-a-disp" onclick="selectNode('app-a-disp')">
                <rect class="node-bg" x="24" y="54" width="560" height="104" rx="10" fill="var(--card)" stroke="var(--warning)" stroke-width="1.6"/>
                <text x="36" y="77" font-size="13" font-weight="700" fill="var(--fg)">1. 오케스트레이션 (scripts/smart_dispatcher.py)</text>
                <text x="36" y="97" font-size="12" fill="var(--muted)">• 주말 스킵 · 9대 action 분기 (daily_digest / market_alert / disclosure_alert)</text>
                <text x="36" y="117" font-size="12" fill="var(--warning)">• 알림 성패 무관하게 generate_web.py (fatal=True) 항상 동시 빌드</text>
              </g>
              <g class="arch-node" data-id="app-a-rec" onclick="selectNode('app-a-rec')">
                <rect class="node-bg" x="24" y="174" width="274" height="248" rx="10" fill="var(--card)" stroke="var(--c1)" stroke-width="1.6"/>
                <text x="36" y="197" font-size="13" font-weight="700" fill="var(--fg)">2. 5-Track 채점 &amp; 시뮬레이터</text>
                <text x="36" y="217" font-size="12" fill="var(--muted)">• src/recommender.py</text>
                <text x="36" y="235" font-size="12" fill="var(--muted)">  - T1 종가 · T2 스윙(+조건식 심사)</text>
                <text x="36" y="253" font-size="12" fill="var(--muted)">  - T3 돌파 · T4 눌림(스윙 점수경합)</text>
                <text x="36" y="271" font-size="12" fill="var(--muted)">  - T5 조건식 (+4 더블컨펌)</text>
                <text x="36" y="293" font-size="12" fill="var(--c1)">• score_condition_items_only()</text>
                <text x="36" y="313" font-size="12" fill="var(--muted)">• src/swing_simulator.py</text>
                <text x="36" y="333" font-size="12" fill="var(--muted)">• src/kalman_kelly.py</text>
                <text x="36" y="353" font-size="12" fill="var(--muted)">• src/risk_score.py · market_score</text>
              </g>
              <g class="arch-node" data-id="app-a-ext" onclick="selectNode('app-a-ext')">
                <rect class="node-bg" x="310" y="174" width="274" height="248" rx="10" fill="var(--card)" stroke="var(--c2)" stroke-width="1.6"/>
                <text x="322" y="197" font-size="13" font-weight="700" fill="var(--fg)">3. 수집 · 이벤트 · 공시 모듈</text>
                <text x="322" y="217" font-size="12" fill="var(--muted)">• src/crawler.py (curl_cffi+폴백)</text>
                <text x="322" y="237" font-size="12" fill="var(--muted)">• src/disclosure.py (OpenDART)</text>
                <text x="322" y="257" font-size="12" fill="var(--muted)">• src/event_manager.py</text>
                <text x="322" y="275" font-size="12" fill="var(--muted)">  (RED/YELLOW · 소각≥5%)</text>
                <text x="322" y="295" font-size="12" fill="var(--muted)">• src/market_flow.py (AwakePlus)</text>
                <text x="322" y="315" font-size="12" fill="var(--muted)">• src/calendar_view.py · digest.py</text>
                <text x="322" y="335" font-size="12" fill="var(--muted)">• src/weather.py (Open-Meteo)</text>
                <text x="322" y="365" font-size="12" fill="var(--c2)">@lru_cache + 다중 폴백 체인</text>
              </g>
              <g class="arch-node" data-id="app-a-tr" onclick="selectNode('app-a-tr')">
                <rect class="node-bg" x="24" y="438" width="560" height="128" rx="10" fill="var(--card)" stroke="var(--border)" stroke-width="1.5"/>
                <text x="36" y="461" font-size="13" font-weight="700" fill="var(--fg)">4. 트랙레코드 검증 (track_record / swing / condition)</text>
                <text x="36" y="483" font-size="12" fill="var(--muted)">• 09:05~15:20 미완성 일봉 조기확정 차단 → 15:35 이후 확정</text>
                <text x="36" y="503" font-size="12" fill="var(--muted)">• 스윙 rule_v4 (+6%/+9%/-3%, 조기BE +3%→+0.3%, 5영업일)</text>
                <text x="36" y="523" font-size="12" fill="var(--c1)">• 10일 손절종목 쿨다운 &amp; winning_sectors (+4점) 피드백</text>
              </g>
              <g class="arch-node" data-id="app-a-web" onclick="selectNode('app-a-web')">
                <rect class="node-bg" x="24" y="582" width="560" height="148" rx="10" fill="var(--card)" stroke="var(--success)" stroke-width="1.6"/>
                <text x="36" y="605" font-size="13" font-weight="700" fill="var(--fg)">5. 프레젠테이션 · 전달 (generate_web.py · architecture_view.py)</text>
                <text x="36" y="627" font-size="12" fill="var(--muted)">• dist/index.html 정적 빌드 + sw.js / manifest.json PWA</text>
                <text x="36" y="647" font-size="12" fill="var(--muted)">• PBKDF2-HMAC-SHA256 암호화: 일별손익(__DPNL_ENC__) &amp; 아키텍처(__ARCH_ENC__)</text>
                <text x="36" y="667" font-size="12" fill="var(--success)">• 봇 파싱 DOM 보존 (.risk-score-num · #rec-closing/swing/breakout/condition)</text>
                <text x="36" y="689" font-size="12" fill="var(--muted)">• telegram_sender.py (9대 정시 리포트 HTML 발송)</text>
              </g>

              <g class="arch-node" data-id="app-b-ui" onclick="selectNode('app-b-ui')">
                <rect class="node-bg" x="656" y="54" width="560" height="104" rx="10" fill="var(--card)" stroke="var(--c3)" stroke-width="1.6"/>
                <text x="668" y="77" font-size="13" font-weight="700" fill="var(--fg)">1. PyQt 데스크톱 UI &amp; 타이머 (main_gui.py / app_window.py)</text>
                <text x="668" y="97" font-size="12" fill="var(--muted)">• Windows Mutex · timer_1s(매초 감시/진입) · timer_5s(잔고/WS 동기화)</text>
                <text x="668" y="117" font-size="12" fill="var(--c3)">• 수동 단일매수 · 긴급 전량청산 · 15:35 마감리포트 · 19:48 야간청산 워커</text>
              </g>
              <g class="arch-node" data-id="app-b-dc" onclick="selectNode('app-b-dc')">
                <rect class="node-bg" x="656" y="174" width="274" height="248" rx="10" fill="var(--card)" stroke="var(--warning)" stroke-width="1.6"/>
                <text x="668" y="197" font-size="13" font-weight="700" fill="var(--fg)">2. 시그널 파싱 · 자금 배분</text>
                <text x="668" y="217" font-size="12" fill="var(--muted)">• src/dashboard_client.py</text>
                <text x="668" y="235" font-size="12" fill="var(--muted)">  - 25s 폴링 → 15:19 재채점 → 15:27 폴백</text>
                <text x="668" y="253" font-size="12" fill="var(--muted)">  - 누락 HTS 45s 초고속 채점</text>
                <text x="668" y="275" font-size="12" fill="var(--warning)">• 4단계 리스크 컷오프</text>
                <text x="668" y="293" font-size="12" fill="var(--muted)">  ≤40(85/82) · 41~60(85/85)</text>
                <text x="668" y="311" font-size="12" fill="var(--muted)">  61~70(종가95·30%) · &gt;70(차단)</text>
                <text x="668" y="331" font-size="12" fill="var(--muted)">• 방식 C 배분 (스윙×1.0, 125%스킵)</text>
                <text x="668" y="351" font-size="12" fill="var(--muted)">• is_non_stock_instrument() 2중차단</text>
                <text x="668" y="371" font-size="12" fill="var(--muted)">• src/swing_filters.py · kalman_kelly</text>
              </g>
              <g class="arch-node" data-id="app-b-pm" onclick="selectNode('app-b-pm')">
                <rect class="node-bg" x="942" y="174" width="274" height="248" rx="10" fill="var(--card)" stroke="var(--error)" stroke-width="1.8"/>
                <text x="954" y="197" font-size="13" font-weight="700" fill="var(--fg)">3. 포지션 · 주문 상태머신</text>
                <text x="954" y="217" font-size="12" fill="var(--muted)">• src/position_manager.py (RLock)</text>
                <text x="954" y="235" font-size="12" fill="var(--muted)">• 슬롯: 종가 1 + 스윙 2 = 총 3</text>
                <text x="954" y="253" font-size="12" fill="var(--muted)">• 시드 감응: &lt;5억(일괄) / ≥5억(분할)</text>
                <text x="954" y="275" font-size="12" fill="var(--error)">• 진입 게이트: 위험종목·종가/스윙 필터·수급</text>
                <text x="954" y="295" font-size="12" fill="var(--muted)">• 청산: 08:00 NXT(+3%)·09:00:15(손실 09:10)</text>
                <text x="954" y="313" font-size="12" fill="var(--muted)">  스윙 러너C: +6% 50% → -8% 트레일(60일)·조기BE</text>
                <text x="954" y="335" font-size="12" fill="var(--warning)">• 가드: 09:00~05 휩소유예·15초확정</text>
                <text x="954" y="355" font-size="12" fill="var(--muted)">  비상손절(-3.5%/-4.5%) 즉시우회</text>
                <text x="954" y="375" font-size="12" fill="var(--error)">• 지수: 스윙 두지수 20·60일선 · 종가 코스닥 20일선</text>
                <text x="954" y="395" font-size="12" fill="var(--warning)">• 종가: 나스닥선물 하락일 비중 50%</text>
              </g>
              <g class="arch-node" data-id="app-b-api" onclick="selectNode('app-b-api')">
                <rect class="node-bg" x="656" y="438" width="560" height="128" rx="10" fill="var(--card)" stroke="var(--primary)" stroke-width="1.6"/>
                <text x="668" y="461" font-size="13" font-weight="700" fill="var(--fg)">4. 브로커리지 어댑터 (src/kiwoom_api.py)</text>
                <text x="668" y="483" font-size="12" fill="var(--muted)">• 12 REST TRs · _token_lock(401/8005 자동갱신) · 계좌 1.15s 유량제어</text>
                <text x="668" y="503" font-size="12" fill="var(--error)">• 주문 allow_retry=False · 시장가[KRX] / 지정가[SOR, NXT] 라우팅</text>
                <text x="668" y="523" font-size="12" fill="var(--primary)">• WS 상시 04/0B/0D(1.5s 쿨다운) + 단발 CNSRLST/CNSRREQ</text>
              </g>
              <g class="arch-node" data-id="app-b-infra" onclick="selectNode('app-b-infra')">
                <rect class="node-bg" x="656" y="582" width="560" height="148" rx="10" fill="var(--card)" stroke="var(--border)" stroke-width="1.5"/>
                <text x="668" y="605" font-size="13" font-weight="700" fill="var(--fg)">5. 영속화 · 대사 · 알림 · 동기화</text>
                <text x="668" y="627" font-size="12" fill="var(--muted)">• Atomic JSON: positions.json / trade_history.json (.tmp → replace)</text>
                <text x="668" y="647" font-size="12" fill="var(--muted)">• 실계좌 대사: verify_real_account_fills(2s후) + ka10073/kt00007 부분합</text>
                <text x="668" y="667" font-size="12" fill="var(--muted)">• PBKDF2-HMAC-SHA256 암호화 미러 → live_trade_telemetry.json</text>
                <text x="668" y="689" font-size="12" fill="var(--c3)">• 장외(20:05~07:59) &amp; 동시호가(15:15~15:32) 포지션 오삭제 차단</text>
              </g>
              <path d="M 160 158 L 160 172" stroke="var(--primary)" stroke-width="1.8" fill="none" marker-end="url(#a-p)"/>
              <path d="M 446 158 L 446 172" stroke="var(--primary)" stroke-width="1.8" fill="none" marker-end="url(#a-p)"/>
              <path d="M 304 422 L 304 436" stroke="var(--primary)" stroke-width="1.8" fill="none" marker-end="url(#a-p)"/>
              <path d="M 304 566 L 304 580" stroke="var(--success)" stroke-width="1.8" fill="none" marker-end="url(#a-s)"/>
              <path d="M 794 158 L 794 172" stroke="var(--primary)" stroke-width="1.8" fill="none" marker-end="url(#a-p)"/>
              <path d="M 1078 158 L 1078 172" stroke="var(--primary)" stroke-width="1.8" fill="none" marker-end="url(#a-p)"/>
              <path d="M 930 298 L 940 298" stroke="var(--warning)" stroke-width="2" fill="none" marker-end="url(#a-w)" class="flow-line"/>
              <path d="M 1078 422 L 1078 436" stroke="var(--warning)" stroke-width="2" fill="none" marker-end="url(#a-w)" class="flow-line"/>
              <path d="M 936 566 L 936 580" stroke="var(--primary)" stroke-width="1.8" fill="none" marker-end="url(#a-p)"/>
              <path d="M 584 656 C 620 656, 610 264, 654 264" stroke="var(--success)" stroke-width="2.2" fill="none" marker-end="url(#a-s)" class="flow-line"/>
              <path d="M 654 672 C 618 672, 624 640, 586 640" stroke="var(--primary)" stroke-width="1.8" stroke-dasharray="4 3" fill="none" marker-end="url(#a-p)"/>
            </svg>
          </div>
        </div>
      </div>
    </div>

    <!-- INSPECTOR -->
    <div class="card inspector">
      <div class="insp-top">
        <span style="font-size:12px;font-weight:800;color:var(--primary);">엔지니어링 인스펙터</span>
        <span id="insp-badge" class="badge">요약</span>
      </div>
      <h3 id="insp-title" style="margin:0;font-size:15px;font-weight:800;">로컬 실전 자동매매봇</h3>
      <p id="insp-desc" style="margin:0;font-size:12px;color:var(--muted);"></p>
      <div class="insp-box">
        <div class="insp-label">정확한 파일 · 모듈 · 엔드포인트</div>
        <div id="insp-files" class="insp-val mono"></div>
      </div>
      <div class="insp-box">
        <div class="insp-label">프로토콜 · 주기 · 락/유량제어</div>
        <div id="insp-proto" class="insp-val"></div>
      </div>
      <div class="insp-box">
        <div class="insp-label">실전 안전장치 &amp; 엣지케이스 가드</div>
        <ul id="insp-points" class="insp-list"></ul>
      </div>
    </div>
  </div>

  <!-- CONTEXT PANELS -->
  <div id="panel-overview" class="cards-4">
    <div class="mini-card">
      <div style="font-size:12px;font-weight:800;color:var(--c1);margin-bottom:4px;">핵심 아키텍처 철학</div>
      <div style="font-size:13px;font-weight:700;margin-bottom:4px;">클라우드 분석 + 로컬 실전 분리</div>
      <div style="font-size:12px;color:var(--muted);">수집·채점·알림·배포는 GitHub 무료 클라우드에서 24/7 구동하고, 계좌 키와 주문 실행만 로컬 Windows PC에 격리했습니다.</div>
    </div>
    <div class="mini-card">
      <div style="font-size:12px;font-weight:800;color:var(--success);margin-bottom:4px;">핵심 하루 매매 루프</div>
      <div style="font-size:13px;font-weight:700;margin-bottom:4px;">15:15 채점(웹 ~15:19) → 15:25~15:29 매수 → 익일 청산</div>
      <div style="font-size:12px;color:var(--muted);">15:15 클라우드 채점이 ~15:19에 웹에 반영되면 로컬 봇이 15:19~15:23 실시간 재채점 후 15:25~15:29 자동 매수하고, 08:00 NXT(+3%)·09:00:15(이월 미체결 취소 후, 시가 마이너스면 09:10)·트레일링으로 청산합니다.</div>
    </div>
    <div class="mini-card">
      <div style="font-size:12px;font-weight:800;color:var(--error);margin-bottom:4px;">3대 실전 안전장치</div>
      <div style="font-size:13px;font-weight:700;margin-bottom:4px;">다중 폴백 · 중복차단 · 시간대 가드</div>
      <div style="font-size:12px;color:var(--muted);">웹 장애 시 15:27 로컬 폴백, 주문 TR 재시도 금지·1.15초 유량제어·5분 휩소유예·15초 손절확정으로 실전 사고를 막습니다.</div>
    </div>
    <div class="mini-card" style="display:flex;flex-direction:column;justify-content:space-between;gap:8px;">
      <div>
        <div style="font-size:12px;font-weight:800;color:var(--primary);margin-bottom:4px;">상세 설계도 바로가기</div>
        <div style="font-size:13px;font-weight:700;">엔지니어링 상세 스펙 탐색</div>
      </div>
      <div style="display:flex;flex-wrap:wrap;gap:6px;">
        <button class="zbtn" onclick="switchTab('infra')">① 인프라·TR 15종 →</button>
        <button class="zbtn" onclick="switchTab('data')">② 데이터·19 JSON →</button>
        <button class="zbtn" onclick="switchTab('app')">③ 상태머신·청산 →</button>
      </div>
    </div>
  </div>

  <div id="panel-infra" class="hidden cards-2">
    <div class="card">
      <div class="card-head"><h3 class="card-title">키움 실전 REST TR 15종 &amp; 유량제어</h3><span class="mono" style="font-size:12px;color:var(--error);">api.kiwoom.com</span></div>
      <div class="tbl-wrap"><table>
        <thead><tr><th>TR</th><th>Endpoint</th><th>제한</th><th>역할 및 안전 규칙</th></tr></thead>
        <tbody>
          <tr><td class="mono" style="color:var(--warning);font-weight:700;">kt00001</td><td class="mono">/dostk/acnt</td><td>1.15s</td><td>예수금 조회 (`100stk_ord_alow_amt`)</td></tr>
          <tr><td class="mono" style="color:var(--warning);font-weight:700;">kt00018</td><td class="mono">/dostk/acnt</td><td>1.15s</td><td>잔고 조회 (장외·동시호가 빈응답 오삭제 차단)</td></tr>
          <tr><td class="mono" style="color:var(--warning);font-weight:700;">ka10073 / kt00007</td><td class="mono">/dostk/acnt</td><td>1.15s</td><td>일별 실현손익 + 체결시각(`ord_tm`) 대사</td></tr>
          <tr><td class="mono" style="color:var(--error);font-weight:700;">kt10000 / kt10001</td><td class="mono">/dostk/ordr</td><td>No Retry</td><td>매수/매도 (`allow_retry=False`, `[KRX]` / `[SOR,NXT]`)</td></tr>
          <tr><td class="mono" style="color:var(--error);font-weight:700;">ka10075 / kt10003</td><td class="mono">/dostk/acnt · /dostk/ordr</td><td>No Retry</td><td>미체결 조회 · 취소 (프리장 지정가 정규장 이월분 취소 후 청산)</td></tr>
          <tr><td class="mono" style="color:var(--primary);font-weight:700;">ka10100</td><td class="mono">/dostk/stkinfo</td><td>0.30s</td><td>매수 직전 종목상태 확인 (거래정지·관리·투자경고 등 자동매수 차단)</td></tr>
          <tr><td class="mono" style="color:var(--primary);font-weight:700;">ka10001</td><td class="mono">/dostk/stkinfo</td><td>0.10s</td><td>현재가 (장외 `_AL` 통합시세 우선)</td></tr>
          <tr><td class="mono" style="color:var(--primary);font-weight:700;">ka10059</td><td class="mono">/dostk/stkinfo</td><td>0.30s</td><td>외인·진성기관(투신/연기금/사모/보험) 수급</td></tr>
          <tr><td class="mono" style="color:var(--primary);font-weight:700;">ka10081 / ka10080</td><td class="mono">/dostk/chart</td><td>0.35s</td><td>일봉(`[:5/:20/:60]`) · 3/5분봉</td></tr>
          <tr><td class="mono" style="color:var(--primary);font-weight:700;">ka90008 / ka90013</td><td class="mono">/dostk/mrkcond</td><td>0.35s</td><td>장중 30분 프로그램 순매수 (`≤-5억` 차단)</td></tr>
        </tbody>
      </table></div>
    </div>
    <div class="card">
      <div class="card-head"><h3 class="card-title">GitHub Actions 8대 워크플로우</h3><span class="mono" style="font-size:12px;color:var(--c1);">ubuntu-latest · Py 3.11</span></div>
      <div class="tbl-wrap"><table>
        <thead><tr><th>워크플로우</th><th>트리거</th><th>Timeout</th><th>Secrets / Cache / Concurrency</th></tr></thead>
        <tbody>
          <tr><td class="mono" style="color:var(--warning);font-weight:700;">smart-alert.yml</td><td>dispatch (9 actions)</td><td>8m / 5m</td><td>DART·TG·PNL_CAL·GH / state v6 / pages 직렬</td></tr>
          <tr><td class="mono" style="color:var(--success);font-weight:700;">deploy-web.yml</td><td>push·dispatch</td><td>15m / 5m</td><td>DART·TG·PNL_CAL·GH / state v6 / pages 직렬</td></tr>
          <tr><td class="mono">market-score.yml</td><td>dispatch (4 modes)</td><td>8m</td><td>TG·GH / pip cache</td></tr>
          <tr><td class="mono">disclosure-alert.yml</td><td>dispatch (morning)</td><td>10m</td><td>DART·TG / state v4</td></tr>
          <tr><td class="mono">daily-telegram.yml</td><td>dispatch</td><td>default</td><td>TG</td></tr>
          <tr><td class="mono">manual-check.yml</td><td>dispatch</td><td>default</td><td>TG</td></tr>
          <tr><td class="mono">reminders.yml</td><td>cron 매일 09:00 KST</td><td>default</td><td>TG / data/reminders.json 날짜 일치 시 알림</td></tr>
          <tr><td class="mono">bot-alive.yml</td><td>cron 평일 15:40 KST</td><td>default</td><td>TG / data/live_buys.json 오늘 기록 없으면 봇 꺼짐 알림</td></tr>
        </tbody>
      </table></div>
    </div>
  </div>

  <div id="panel-data" class="hidden" style="display:flex;flex-direction:column;gap:14px;">
    <div class="card">
      <div class="card-head">
        <h3 class="card-title">19개 영속 데이터 저장소(JSON) 스키마 카탈로그</h3>
        <input id="schema-search" class="search-inp" type="text" placeholder="파일명·키·모듈 검색..." oninput="filterSchemaTable()" />
      </div>
      <div class="tbl-wrap"><table id="schema-table">
        <thead><tr><th>파일</th><th>핵심 키</th><th>생산자</th><th>소비자</th><th>보존/쓰기</th></tr></thead>
        <tbody>
          <tr><td class="mono">data/betting_track_record.json</td><td class="mono">history[{date,picks[score,gap_pct,high_pct,plan_return_pct]}]</td><td>track_record.py</td><td>generate_web, kalman_kelly</td><td>Atomic · 30d</td></tr>
          <tr><td class="mono">data/swing_track_record.json</td><td class="mono">history[{date,picks[entry_price,rule_v(4),status,holding_days]}]</td><td>swing_track_record.py</td><td>generate_web, recommender</td><td>Atomic · 35d</td></tr>
          <tr><td class="mono">data/condition_track_record.json</td><td class="mono">history[{date,cond_name,picks[is_double_confirmed]}]</td><td>condition_track_record.py</td><td>generate_web</td><td>Atomic · 60건</td></tr>
          <tr><td class="mono">data/daily_market_meta.json</td><td class="mono">{"YYYY-MM-DD":{ai_risk_score}}</td><td>generate_web.py</td><td>generate_web.py</td><td>Atomic · Git</td></tr>
          <tr><td class="mono">data/event_risk_cache.json</td><td class="mono">overnight_risk(RED/YELLOW), burn_catalysts, stock_boost_map</td><td>event_manager.py</td><td>recommender, position_manager</td><td>Atomic · Git</td></tr>
          <tr><td class="mono">data/event_track_record.json</td><td class="mono">{"corp_date":{ratio_pct≥5%,cum_ret_pct,max_ret_pct}}</td><td>event_manager.py</td><td>event_manager.py</td><td>Atomic · Git</td></tr>
          <tr><td class="mono">data/global_event_master.json</td><td class="mono">bok_mpc_meetings, msci_rebalancing, global_industry_expos</td><td>정적 마스터</td><td>event_manager.py</td><td>Git 수동</td></tr>
          <tr><td class="mono">data/market_flow_cache.json</td><td class="mono">sectors[{sector_name,stars,total_volume_eok,stocks[]}]</td><td>market_flow.py</td><td>generate_web, 폴백</td><td>Atomic · Git</td></tr>
          <tr><td class="mono">data/web_disclosure_cache.json</td><td class="mono">seen[-300:], buyback_cards[:30], earnings_cards[:30]</td><td>generate_web.py</td><td>generate_web, event_manager</td><td>Atomic · Git</td></tr>
          <tr><td class="mono">state/disclosure_state.json</td><td class="mono">seen[-3000:], ir_dates</td><td>disclosure.py</td><td>disclosure.py</td><td>GH Cache v6</td></tr>
          <tr><td class="mono" style="color:var(--primary);">data/kiwoom_condition_cache.json</td><td class="mono">cond_name, seq, codes[], items[], updated_at</td><td>DashboardClient</td><td>recommender(T5), 봇</td><td>Contents PUT</td></tr>
          <tr><td class="mono" style="color:var(--primary);">data/live_trade_telemetry.json</td><td class="mono">{encrypted:true, payload:b64(salt+nonce+HMAC+CTR)}</td><td>position_manager.py</td><td>generate_web(복호화)</td><td>PBKDF2</td></tr>
          <tr><td class="mono" style="color:var(--primary);">data/live_buys.json</td><td class="mono">{encrypted:true, payload} → {date, buys:[{code,name,track}]}</td><td>telemetry_sync.py</td><td>today_picks(브라우저 복호화)</td><td>PBKDF2 · [skip ci]</td></tr>
          <tr><td class="mono" style="color:var(--c3);">bot/data/positions.json</td><td class="mono">{code:{track,entry_price,remaining_qty,highest_price,pending_ah_tp1_qty}}</td><td>position_manager.py</td><td>position_manager, GUI</td><td>Atomic</td></tr>
          <tr><td class="mono" style="color:var(--c3);">bot/data/trade_history.json</td><td class="mono">[{timestamp,code,action(11종),qty,pnl_won,synced_from_kiwoom}]</td><td>position_manager.py</td><td>GUI, telemetry</td><td>Atomic·대사</td></tr>
          <tr><td class="mono" style="color:var(--c3);">bot/data/master_codes.json</td><td class="mono">{codes,markets,market_caps,amounts} (2,879)</td><td>마스터 갱신</td><td>kiwoom_api</td><td>로컬 캐시</td></tr>
          <tr><td class="mono" style="color:var(--c3);">bot/data/invest_brake.json</td><td class="mono">{triggered_at,reason,n,mdd} (있으면 40%)</td><td>invest_brake.py</td><td>dashboard_client(투입률)</td><td>로컬 · 지울 때까지 유지</td></tr>
          <tr><td class="mono">data/update_log.json</td><td class="mono">{"YYYY-MM-DD":["쉬운 한 줄", ...]}</td><td>수동(수정 시 추가)</td><td>calendar_view(🔧)</td><td>Git</td></tr>
          <tr><td class="mono">data/reminders.json</td><td class="mono">[{date,text}]</td><td>수동</td><td>reminders.yml(09:00 텔레그램)</td><td>Git</td></tr>
          <tr><td class="mono">data/shadow_{g,h,i}_summary.json</td><td class="mono">%·건수 요약 (원화 없음)</td><td>shadow_sync.py / shadow_h.py (16:00)</td><td>track_record(그림자 카드)</td><td>GitHub API</td></tr>
        </tbody>
      </table></div>
    </div>
  </div>

  <div id="panel-version" class="hidden" style="display:flex;flex-direction:column;gap:10px;">
    <div class="card" style="padding:14px 16px;">
      <div class="card-head"><h3 class="card-title">🗺️ 다음 단계 (순서대로)</h3><span class="mono" style="font-size:12px;color:var(--muted);">2026-12-11 기준</span></div>
      <div style="display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px;">
        <div class="next-item"><div class="when">다음 1 · 바로</div><b>봇 재시작 후 첫 매매일 확인</b><div style="font-size:12px;color:var(--muted);">15:10 필터 미리 받기 로그 · 15:20 [종가 필터]/[스윙 필터] 텔레그램 · 예산 다시 나누기 로그</div></div>
        <div class="next-item"><div class="when" style="color:var(--success,#34d399);">✅ 완료 12/11</div><b>대시보드 수익률을 새 조합으로 다시 계산</b><div style="font-size:12px;color:var(--muted);">신버전 백테스트 성적표 + 1천만·1억 잔고 비교(2024-01 시작)</div></div>
        <div class="next-item"><div class="when" style="color:var(--success,#34d399);">✅ 완료 12/11</div><b>"내 조건식" 카드에 필터 결과 표시</b><div style="font-size:12px;color:var(--muted);">85점 이상이면 종가 필터 결과를 카드에 표시(⏸️ 사유)</div></div>
        <div class="next-item"><div class="when" style="color:var(--success,#34d399);">✅ 완료 12/11</div><b>그림자 I에 "15:20 직전 40분 하락" 태그</b><div style="font-size:12px;color:var(--muted);">실전 규칙 vs 40분 하락 패스를 매일 기록 — 실전 30건 뒤 판단</div></div>
        <div class="next-item"><div class="when" style="color:var(--success,#34d399);">✅ 완료 12/11</div><b>옛 명령줄 경로 정리 (main.py · swing_scanner)</b><div style="font-size:12px;color:var(--muted);">legacy/ 폴더로 보관 — 실행 경로는 GUI 하나만 남김</div></div>
        <div class="next-item"><div class="when">다음 · 2026-12-28</div><b>투입률 60% → 80% 올릴지 판단</b><div style="font-size:12px;color:var(--muted);">기준: 브레이크 안 걸림 + 12/14 이후 손익 합 플러스 (10건 미만이면 1주 더) · 09:00 텔레그램 알림</div></div>
        <div class="next-item"><div class="when">다음 6 · 2027-01-15</div><b>매수 비중 결정 (ATR 비중 · 공격 비중)</b><div style="font-size:12px;color:var(--muted);">그림자 H·I 결과와 함께 판단</div></div>
        <div class="next-item"><div class="when">다음 7 · 실전 30건 후</div><b>신버전 실전 vs 백테스트 점검</b><div style="font-size:12px;color:var(--muted);">맞지 않으면 해당 설정만 되돌림 (모든 새 조건은 설정으로 끌 수 있음)</div></div>
      </div>
    </div>
  </div>

  <div id="panel-app" class="hidden" style="display:flex;flex-direction:column;gap:14px;">
    <div class="card">
      <div class="card-head"><h3 class="card-title">07:35 ~ 20:05 KST 10단계 시간대별 상태머신 &amp; 방어 가드</h3><span class="mono" style="font-size:12px;color:var(--error);">position_manager.py</span></div>
      <div class="cards-5">
        <div class="state-card"><div class="mono" style="font-weight:700;color:var(--muted);">① 20:05~07:59</div><div style="font-weight:700;">장외 배치 방어</div><div style="font-size:11px;color:var(--muted);">kt00018 빈응답 오삭제 차단, 고점 매수가 고정</div></div>
        <div class="state-card" style="border-color:var(--c2);"><div class="mono" style="font-weight:700;color:var(--c2);">② 08:00~08:49</div><div style="font-weight:700;">NXT 프리마켓(3s)</div><div style="font-size:11px;color:var(--muted);">_AL 시세, 고점 동결, 종가 +3%↑ SOR→NXT 지정가</div></div>
        <div class="state-card" style="border-color:var(--error);"><div class="mono" style="font-weight:700;color:var(--error);">③ 08:50~09:00:14</div><div style="font-weight:700;">개장 경계 차단</div><div style="font-size:11px;color:var(--muted);">동시호가 오유입 &amp; 09:00:00 전일종가 착시 하드블록</div></div>
        <div class="state-card" style="border-color:var(--warning);"><div class="mono" style="font-weight:700;color:var(--warning);">④ 09:00:15</div><div style="font-weight:700;">종가 시초가 청산</div><div style="font-size:11px;color:var(--muted);">보유 1일↑ 종가베팅 수익 09:00:15 즉시 / 손실 09:10 유예(-6% 비상)</div></div>
        <div class="state-card" style="border-color:var(--warning);"><div class="mono" style="font-weight:700;color:var(--warning);">⑤ 09:00:15~04:59</div><div style="font-weight:700;">5분 휩소 유예</div><div style="font-size:11px;color:var(--muted);">일반손절 유예, 비상손절(-3.5%/-4.5%)·보호선 즉시우회</div></div>
        <div class="state-card" style="border-color:var(--success);"><div class="mono" style="font-weight:700;color:var(--success);">⑥ 09:05~15:30</div><div style="font-weight:700;">정규장 0.1s WS</div><div style="font-size:11px;color:var(--muted);">일반손절 15초 연속이탈 확인, 09:00~30 조건WS 억제</div></div>
        <div class="state-card" style="border-color:var(--primary);"><div class="mono" style="font-weight:700;color:var(--primary);">⑦ 15:13~15:29</div><div style="font-weight:700;">시드 감응형 진입</div><div style="font-size:11px;color:var(--muted);">15:19 재채점→15:27 폴백 · 위험종목 차단(2등 대체) · 스윙 지수20·60일선+필터(상승끼120·1년고점·실적) · 종가 코스닥20일선+필터(상승끼224·이격·5/120일선) · 빈자리 예산 재배분 · NQ하락 종가 50%</div></div>
        <div class="state-card"><div class="mono" style="font-weight:700;color:var(--c1);">⑧ 15:35~15:45</div><div style="font-weight:700;">마감 대사·확정</div><div style="font-size:11px;color:var(--muted);">웹 트랙레코드 확정 + ka10073 7일 실현손익 리포트</div></div>
        <div class="state-card" style="border-color:var(--c5);"><div class="mono" style="font-weight:700;color:var(--c5);">⑨ 16:00~19:59</div><div style="font-weight:700;">야간 지정가(3s)</div><div style="font-size:11px;color:var(--muted);">SOR→NXT 60s 쿨다운, pending_ah_tp1_qty 보호</div></div>
        <div class="state-card" style="border-color:var(--error);"><div class="mono" style="font-weight:700;color:var(--error);">⑩ 19:48~19:53</div><div style="font-weight:700;">야간 글로벌 방어</div><div style="font-size:11px;color:var(--muted);">NQ=F≤-1.5%·VIX·16악재 → cur*0.997 지정가 청산</div></div>
      </div>
    </div>
  </div>
</div>

<script>
const NODE_DATA = {
  'ov-trigger': { badge: '요약 · ① 트리거', title: '정시 스케줄러 (cron-job.org / Cloudflare)', desc: '평일 07:00~19:40 9대 KST 정각에 GitHub Actions smart-alert.yml을 호출합니다.', files: 'CRON_SETUP_GUIDE.md · smart-alert.yml', proto: 'HTTPS POST (workflow_dispatch)', points: ['실전 SLA·보안 기준 Cloudflare Workers 전환 권장', '주말 서버 자동 스킵'] },
  'ov-engine': { badge: '요약 · ② AI 분석', title: '클라우드 AI 퀀트 엔진 (GitHub Actions)', desc: '시세·DART·거시 수집 후 리스크 v2.0, 5-Track 채점을 하고 투입 비중(고정 60%, 칼만은 참고값)을 표시합니다.', files: 'scripts/smart_dispatcher.py · src/recommender.py', proto: 'ubuntu-latest · Python 3.11', points: ['위험공시 26종·윗꼬리·이격과열 공통 필터', '트랙레코드 Git 자동 영속화'] },
  'ov-pages': { badge: '요약 · ③ 대시보드', title: '정적 PWA 웹 대시보드 (GitHub Pages)', desc: 'dist/index.html을 배포해 모바일 조회와 매매봇 실시간 시그널 원천 역할을 겸합니다.', files: 'generate_web.py · src/architecture_view.py', proto: 'HTTPS CDN · ?_nocache 우회', points: ['일별손익 및 개발자 아키텍처 탭 PBKDF2-HMAC-SHA256 암호화', '첫 화면 🏆 오늘의 매수 후보: 종가+조건식 1자리 · 스윙 2자리 · 쉬는 이유 (today_picks.py)', '🔒 실제 체결 보기: live_buys.json을 브라우저에서 복호화해 봇이 실제 산 종목 표시'] },
  'ov-user': { badge: '요약 · ④ 사용자', title: '사용자 단말 & 텔레그램 알림', desc: '9대 정기 브리핑과 로컬 실전 체결·익절·비상손절 푸시를 모바일로 수신합니다.', files: 'src/telegram_sender.py · src/notifier.py', proto: 'Telegram Bot API + Mobile PWA', points: ['PC 꺼져도 클라우드 9대 알림 무중단 동작'] },
  'ov-bot': { badge: '요약 · ⑤ 실전 봇', title: '로컬 실전 자동매매봇 (kiwoom-auto-trader)', desc: 'Windows PC에서 평일 07:50~16:30 켜서 대시보드 파싱·HTS 조건검색식 병합·자동 진입/청산을 집행합니다. (16:30 뒤 꺼 두면 야간 감시·19:50 선제 탈출은 동작하지 않음)', files: 'main_gui.py · src/position_manager.py · dashboard_client.py', proto: 'PyQt GUI + WS 0.1s + 3중 RLock', points: ['15:27 지연 시 로컬 125s 폴백', 'Global\\BiniStock_KiwoomAutoTrader_Mutex 단일실행'] },
  'ov-kiwoom': { badge: '요약 · ⑥ 증권사', title: '키움증권 실전 게이트웨이 (KRX · NXT)', desc: '12개 실전 REST TR과 WebSocket 실시간 체결틱·조건검색식을 연결합니다.', files: 'kiwoom-auto-trader/src/kiwoom_api.py', proto: 'REST (계좌 1.15s) + WSS (:10000)', points: ['주문 TR allow_retry=False 중복체결 차단', '시장가[KRX] / 지정가[SOR, NXT] 분리'] },
  'ov-loop': { badge: '요약 · ⑦ 피드백', title: '성과 검증 & 손실 브레이크 폐루프', desc: '15:35 트랙레코드를 확정하고, 실현 손익으로 손실 브레이크(60%→40%)를 점검하며, ka10073 실계좌 대사 및 텔레메트리를 미러링합니다.', files: 'bot/src/invest_brake.py · track_record.py · trade_history.json', proto: 'Closed-Loop Quant Calibration', points: ['2026-12-14 이후 실현 손익 기준: 계좌 낙폭 -10% 이하 또는 첫 15건 손익 합 마이너스 → 40% (기록 지울 때까지 유지)', '10일 손절종목 재진입 차단', '80%로 올릴지는 2026-12-28 재검토: 16:00 그림자 작업이 판단표를 텔레그램으로 보냄 (judge_invest_1228.py, 읽기 전용)'] },
  'infra-cron': { badge: 'ZONE A · 현행', title: 'cron-job.org', desc: '9대 KST 정각에 smart-alert.yml workflow_dispatch를 호출하는 외부 무료 크론입니다.', files: 'CRON_SETUP_GUIDE.md · smart-alert.yml', proto: 'HTTPS POST · 평일 9회', points: ['GUI 토글·TEST RUN 간편', '연속 실패 시 자동 비활성화 주의'] },
  'infra-cf': { badge: 'ZONE A · 권장', title: 'Cloudflare Workers Cron', desc: '단일 통합 Cron(*/5)으로 9대 KST 시간대를 Secrets 암호화·3회 재시도로 호출합니다.', files: 'wrangler.toml · src/index.ts (권장)', proto: 'Edge Cron → GitHub REST API', points: ['무료 10만 req/일 · 공휴일 스킵 코드화'] },
  'infra-gha-smart': { badge: 'ZONE B · CI/CD', title: 'smart-alert.yml', desc: 'smart_dispatcher.py 실행 후 알림 성패와 무관하게 웹 대시보드를 항상 동시 빌드합니다.', files: '.github/workflows/smart-alert.yml', proto: '8m dispatch / 5m deploy · state/ cache v6', points: ['data/*.json 자동 커밋 + rebase 3회 재시도'] },
  'infra-gha-pages': { badge: 'ZONE B · CDN', title: 'deploy-web.yml & GitHub Pages', desc: '코드/데이터 푸시 시 15분 타임아웃으로 PWA 대시보드를 빌드·배포합니다.', files: '.github/workflows/deploy-web.yml', proto: 'concurrency: pages (non-cancel)', points: ['14:50~15:30 조건식 푸시 시 즉시 재빌드'] },
  'infra-repo': { badge: 'ZONE B · Git', title: 'GitHub Dual Repositories', desc: '웹(binistock)과 봇(kiwoom-auto-trader) 저장소를 분리하고 JSON으로 연동합니다.', files: 'Stock-News-and-Schedule/ · kiwoom-auto-trader/', proto: 'Git HTTPS · Contents API PUT', points: ['.env 키값 .gitignore 격리'] },
  'infra-ext-naver': { badge: 'ZONE C · 시세', title: '국내외 시세·수급·차트 API', desc: 'Naver, Yahoo v8, CNN F&G, AwakePlus, FinanceDataReader 폴백 체인입니다.', files: 'src/recommender.py · risk_score.py · market_flow.py', proto: 'HTTPS REST / XML (2.5~10s)', points: ['실시간 풀 <50건 시 fdr.StockListing 폴백'] },
  'infra-ext-dart': { badge: 'ZONE C · 공시', title: 'OpenDART & 글로벌 경제 캘린더', desc: 'OpenDART 공시와 curl_cffi Chrome 위장 Investing.com 크롤러입니다.', files: 'src/disclosure.py · src/crawler.py', proto: 'curl_cffi + FF/TE/Naver 3중 폴백', points: ['status=014 시 seen 미기록 재시도'] },
  'infra-ext-tg': { badge: 'ZONE C · 알림', title: 'Telegram Bot API & Open-Meteo', desc: '정기 리포트, 체결 푸시, 서울 날씨 브리핑을 제공합니다.', files: 'src/telegram_sender.py · notifier.py · weather.py', proto: 'HTTPS POST', points: ['긴 메시지 자동 분할'] },
  'infra-local-qt': { badge: 'ZONE D · GUI', title: 'Qt Main Thread & Mutex', desc: 'Windows Named Mutex 단일 실행과 timer_1s/timer_5s 루프를 구동합니다.', files: 'main_gui.py · src/gui/app_window.py', proto: 'Global\\BiniStock_KiwoomAutoTrader_Mutex', points: ['QTextEditLogger pyqtSignal 스레드 안전 로그'] },
  'infra-local-workers': { badge: 'ZONE D · 스레드', title: '백그라운드 스레드 & 3중 RLock', desc: 'WS 0.1s 데몬, 조건식 동기화, 19:48 야간청산 워커를 RLock으로 직렬화합니다.', files: 'src/kiwoom_api.py · position_manager.py', proto: '_token_lock · _http_lock · pm._lock', points: ['09:00~09:30 보유 중 조건식 WS 억제'] },
  'infra-local-sec': { badge: 'ZONE D · 저장소', title: '로컬 보안 · 원자적 JSON', desc: '.env 격리, positions/trade_history 원자 교체, PBKDF2 텔레메트리 미러링을 수행합니다.', files: '.env · data/positions.json · trade_history.json', proto: '.tmp flush → Path.replace', points: ['정전 시 JSON 파손 제로'] },
  'infra-local-bridge': { badge: 'ZONE D · 브리지', title: 'Zero-Downtime 다중 폴백 브리지', desc: '웹 지연 시 로컬 dist/ → 15:27 recommender.py 125s 격리 폴백으로 전환합니다.', files: 'src/dashboard_client.py · git_sync.py', proto: 'HTTPS → Local → Subprocess → Git', points: ['25s 폴링 · 45s 초고속 조건식 채점'] },
  'infra-kw-rest': { badge: 'ZONE E · REST', title: 'Kiwoom REST API (14 TRs)', desc: '계좌 1.15s 스로틀링, 401/8005 토큰 자동갱신, 주문 allow_retry=False를 강제합니다.', files: 'kiwoom-auto-trader/src/kiwoom_api.py', proto: 'https://api.kiwoom.com', points: ['시장가[KRX] / 지정가[SOR, NXT] 분리'] },
  'infra-kw-ws': { badge: 'ZONE E · WS', title: 'Kiwoom WebSocket (:10000)', desc: '상시 04/0B/0D 실시간 틱과 단발 CNSRLST/CNSRREQ 조건식을 처리합니다.', files: 'src/kiwoom_api.py (KiwoomWSClient)', proto: 'wss://api.kiwoom.com:10000/api/dostk/websocket', points: ['코드별 1.5s 쿨다운 · PING 에코'] },
  'data-in-pool': { badge: '데이터 ①', title: 'KRX 실시간 종목 풀 & OHLCV', desc: 'Naver 시총/상승 풀 + Top60 polling + fchart 65일봉/420분봉을 수집합니다.', files: 'src/recommender.py', proto: 'Naver → fdr.StockListing 폴백', points: ['보통주(끝자리 0) 외 ETF/스팩/리츠 차단'] },
  'data-in-macro': { badge: '데이터 ①', title: '글로벌 거시 · 이벤트 · 수급', desc: 'NQ=F, ^TNX, SOX, VIX, FX, CNN F&G, AwakePlus 섹터 수급을 수집합니다.', files: 'src/risk_score.py · crawler.py', proto: '@lru_cache(32) + 3중 폴백', points: ['장애 시 안전한 중립값 폴백'] },
  'data-in-dart': { badge: '데이터 ①', title: 'DART 공시 · 26종 위험필터', desc: '유상증자·CB/BW·감자·거래정지 등 26개 toxic_keywords와 뉴스 촉매를 판별합니다.', files: 'src/disclosure.py · recommender.py', proto: 'OpenDART + Naver News(30)', points: ['T1/5 7일, T2/4 14일 위험공시 차단'] },
  'data-in-kw': { badge: '데이터 ①', title: '키움 실전 실시간 스트림', desc: '계좌·진성기관(ka10059)·프로그램(ka90008)·5분봉(ka10080)·조건식을 수집합니다.', files: 'kiwoom-auto-trader/src/kiwoom_api.py', proto: '14 TRs + WSS', points: ['프로그램 30분 순매수 -5억 이하 차단'] },
  'data-proc-risk': { badge: '데이터 ②', title: 'AI Risk Score v2.0 (10-Factor)', desc: '10개 지표 + 국장 디커플링 +8점으로 0~100점 리스크와 4단계 레짐을 판정합니다.', files: 'src/risk_score.py · config.py', proto: 'compute_risk_score()', points: ['≤40(85/82)·41~60(85/85)·61~70(95/30%)·>70(차단) — 종가 85점 상시(2026-12-11)'] },
  'data-proc-5track': { badge: '데이터 ②', title: '5-Track + 조건식(+4) 채점', desc: 'Track 1~5 채점, 일반 스윙·눌림 점수 경합, 더블컨펌(+4.0) 및 공통 캡(74/84)을 적용합니다.', files: 'src/recommender.py', proto: '100점 정량 수식', points: ['위험공시/F뉴스 74캡, 이격/SR 84캡', '스윙 심사 대상 = 거래대금 상위45 + 내 조건식 종목 (기준 동일)', '일반 스윙과 눌림이 점수순 경합, 섹터 중복 제외 TOP3', '눌림 중 기준봉 종가 대비 -10% 이상 빠지면 제외', '종가 카드: 85점↑ + 종가 필터 통과 종목만 (걸리면 관망, 다음 종목이 카드로)', '스윙 경합: 스윙 필터(상승끼120·1년고점-20%·실적) 통과 종목만'] },
  'data-proc-kelly': { badge: '데이터 ②', title: '투입 비중 & 방식 C', desc: '시장 안전 정상 구간(리스크 ≤60)에서는 고정 60%(INVEST_PCT_FIXED)로 종목별 예산을 나눕니다. 칼만 [25%~72%] 값은 참고용으로 로그에만 남깁니다. 역추세 소액·패닉 차단은 그대로입니다.', files: 'src/kalman_kelly.py', proto: 'Prior(0.73, P=0.04)', points: ['일평균 수익률로 상관손실 과증폭 방지', '웹·봇 kalman_kelly.py 사본 2개 분기 (검증 동결 후 단일화 예정)', '리스크 점수 경로 3종(웹 표시·추천엔진 pre_ai_risk·봇 15:27 폴백) 혼재'] },
  'data-proc-track': { badge: '데이터 ②', title: '트랙레코드 & 체결 대사', desc: '15:35 확정 가드와 ka10073+kt00007 부분합 중복제거를 수행합니다.', files: 'src/track_record.py · position_manager.py', proto: '>=15:35 KST 확정', points: ['10일 손절종목 재진입 쿨다운'] },
  'data-st-track': { badge: '데이터 ③', title: '웹 트랙레코드 · 메타 (6종)', desc: '종가/스윙/조건식 성과와 시황 메타를 Atomic JSON + Git 커밋으로 보관합니다.', files: 'Stock-News-and-Schedule/data/*.json', proto: 'Atomic + Git [skip ci]', points: ['종가 30d / 스윙 35d / 조건식 60건'] },
  'data-st-event': { badge: '데이터 ③', title: '이벤트 · 공시 캐시 (4종)', desc: '오버나잇 RED/YELLOW 리스크, 소각≥5% 추적, DART 중복방지 캐시입니다.', files: 'data/event_*.json · state/disclosure_state.json', proto: 'Git JSON + GH Cache v6', points: ['RED 시 월~목 종가 매수 차단'] },
  'data-st-bridge': { badge: '데이터 ③', title: '양방향 브리지 & 암호화 (2종)', desc: '조건식 캐시와 PBKDF2-HMAC-SHA256 암호화 텔레메트리를 공유합니다.', files: 'data/kiwoom_condition_cache.json · live_trade_telemetry.json · live_buys.json', proto: 'Contents PUT · PBKDF2 100k', points: ['계좌번호·키값 제거 후 암호화', 'telemetry_sync.py: 손익 저장 직후 암호문만 자동 업로드 (원격에 더 많은 거래가 있으면 덮지 않음)', '15:20 매수 뒤 오늘 체결(코드·이름·트랙)만 암호화 업로드 → 첫 화면 🔒 실제 체결 보기'] },
  'data-st-bot': { badge: '데이터 ③', title: '로컬 매매봇 원장 (3종)', desc: 'positions(30필드), trade_history(11액션), master_codes(2,879)를 관리합니다.', files: 'kiwoom-auto-trader/data/*.json', proto: 'Atomic .tmp→replace', points: ['pending_ah_tp1_qty로 야간 체결 추적'] },
  'data-out-html': { badge: '데이터 ④', title: 'HTML/DOM 파싱 계약', desc: 'dist/index.html에 봇 파싱 앵커와 암호화 페이로드(__DPNL_ENC__, __ARCH_ENC__)를 내장합니다.', files: 'generate_web.py', proto: 'SSR Static HTML', points: ['암호화 영역은 평문 0바이트 노출'] },
  'data-out-dc': { badge: '데이터 ④', title: 'DashboardClient 소비기', desc: 'HTML Regex와 __COND_JSON__을 병합해 DOUBLE_CONFIRMED와 주문수량을 산출합니다.', files: 'kiwoom-auto-trader/src/dashboard_client.py', proto: 'Live → Local → Subprocess', points: ['125% 초과 고가주 스킵'] },
  'data-out-tg': { badge: '데이터 ④', title: '텔레그램 통합 리포팅', desc: '9대 정기 리포트와 실시간 체결·경고를 발송합니다.', files: 'src/telegram_sender.py · notifier.py', proto: 'Telegram Bot API', points: ['비상손절 시 즉시 푸시'] },
  'data-out-loop': { badge: '데이터 ④', title: '자가학습 폐루프', desc: '실전 체결·트랙레코드가 손실 브레이크·손절쿨다운·승리섹터로 환류됩니다.', files: 'bot/src/invest_brake.py · track_record.py', proto: 'Closed-Loop Feedback', points: ['과최적화 및 파산위험 통제'] },
  'app-a-disp': { badge: 'APP A · 오케스트레이션', title: 'smart_dispatcher.py', desc: '9대 action 분기 후 알림 성패와 무관하게 generate_web.py를 항상 빌드합니다.', files: 'scripts/smart_dispatcher.py', proto: '알림 fatal=False, 웹 fatal=True', points: ['주말 자동 스킵'] },
  'app-a-rec': { badge: 'APP A · 퀀트', title: '5-Track 채점 & 시뮬레이터', desc: 'Track 1~5, 스윙 점수 경합, 더블컨펌(+4), 리스크 v2.0을 수행합니다(칼만-켈리는 참고값).', files: 'src/recommender.py · risk_score.py · kalman_kelly.py', proto: '6-Thread Pool', points: ['전 트랙 동일 필터 적용', '내 조건식 종목: 종가 경합 + 스윙 심사 통과 시 스윙 경합'] },
  'app-a-ext': { badge: 'APP A · 수집', title: '크롤러 · DART · 이벤트', desc: '외부 시세·공시·경제캘린더·소각·섹터수급을 폴백 체인으로 수집합니다.', files: 'src/crawler.py · disclosure.py · event_manager.py', proto: 'curl_cffi + 폴백', points: ['오버나잇 리스크 산출'] },
  'app-a-tr': { badge: 'APP A · 검증', title: '트랙레코드 3종', desc: '15:35 이후 일봉으로만 당일 성과를 확정하고 승리 섹터를 피드백합니다.', files: 'src/track_record.py · swing_track_record.py', proto: '>=15:35 확정 가드', points: ['장중 조기확정 차단'] },
  'app-a-web': { badge: 'APP A · 전달', title: 'PWA 빌더 & 암호화 탭', desc: 'dist/index.html, 첫 화면 오늘의 매수 후보 상자, 일별손익 암호화, 개발자 아키텍처 암호화 탭을 빌드합니다.', files: 'generate_web.py · src/today_picks.py · src/architecture_view.py', proto: 'Static Site + PBKDF2', points: ['DashboardClient 파싱 호환 보장'] },
  'app-b-ui': { badge: 'APP B · UI', title: 'PyQt 데스크톱 GUI', desc: '단일 인스턴스 Mutex와 1s/5s 타이머로 매매 루프를 제어합니다.', files: 'main_gui.py · src/gui/app_window.py', proto: 'Qt Main Thread', points: ['수동 매수·긴급 전량청산'] },
  'app-b-dc': { badge: 'APP B · 시그널', title: 'DashboardClient & 스캐너', desc: '라이브 파싱, 15:19 실체결가 재채점, 로컬 폴백(125s/45s), 4단계 컷오프, 방식 C 배분을 담당합니다.', files: 'src/dashboard_client.py (swing_scanner.py는 legacy/ 보관)', proto: 'Live → 15:19 Rerank → Local Fallback', points: ['비보통주 2중 차단', '15:19 종가 후보군 실시간 재정렬', '내 조건식 종목은 종가 후보와 점수 경합', '계획에 alloc_divisor(15:10 나눗수) 저장 → 15:20 빈자리 재배분에 사용'] },
  'app-b-pm': { badge: 'APP B · 상태머신', title: 'SwingPositionManager', desc: '07:35~20:05 10단계 상태머신과 종가 1 + 스윙 2 슬롯을 총괄합니다.', files: 'src/position_manager.py · config.py', proto: 'RLock 직렬화', points: ['5분 휩소유예 vs 비상손절(-3.5%/-4.5%) 즉시우회', '15초 연속 손절 확인', '자동매수 차단: 거래정지·정리매매·관리·투자환기·투자경고·투자위험·단기과열', '스윙 자동매수는 코스피·코스닥 둘 다 20일선·60일선 위일 때만', '종가베팅 자동매수는 코스닥 20일선 위일 때만 (2026-12-11, 예전: 두 지수)', '종가 필터: 상승끼 224일 · 5일선 이격 12% · 20일선 이격 20%(12-18) · 대금 ≤2,000억 · 회전율 5%↑ · +3.5~15% · 바이오 제외 · 쌍끌이 우선 · 고점수급주의 후순위 · 5/120일선 위 → 걸리면 대체 후보', '스윙 필터: 시총 1조↑ · 20일선 이격 8% · 상승끼 120일 · 1년 고점 -15% 이내(12-17) · 실적 5거래일 전 금지 · 쌍끌이 우선 → 걸리면 대체 후보', '종가 자리가 비면 남은 종목 예산 다시 나눔(최소 ÷2)', '위험 종목으로 1등이 막히면 같은 트랙 2등으로 대체', '스윙 손절: 산 다음 거래일 하루만 -4%, 이후 -3%', '종가베팅: 나스닥 선물 하락일에는 투자비중 50%', '손절선 맴돌기 방지: 첫 이탈 뒤 최대 60초 안에 손절(STOP_LOSS_MAX_WAIT_SECONDS)', '금요일: 일정 없음 + 시장 안전 60↑이면 평소 비중(FRIDAY_SAFE_SCALE 1.0)', '투입률 고정 60% + 손실 브레이크 40%(invest_brake.py), 주문 합계는 예수금 98% 이내', '오류 방어: 필터 계산 오류는 그 종목만 건너뜀, 1초 타이머의 매수·감시 오류는 로그+텔레그램 후 계속(excepthook)'] },
  'app-b-api': { badge: 'APP B · API', title: 'KiwoomRealClient & WSClient', desc: '12 REST TR과 상시/단발 WebSocket을 유량제어·토큰자동갱신과 함께 제공합니다.', files: 'src/kiwoom_api.py', proto: '1.15s 계좌 / No Retry 주문', points: ['SOR→NXT 지정가 전용'] },
  'app-b-infra': { badge: 'APP B · 영속', title: '원자적 원장 · 대사 · 미러', desc: 'Atomic JSON, ka10073 대사, PBKDF2 암호화 텔레메트리, 텔레그램 알림을 처리합니다.', files: 'src/notifier.py · git_sync.py', proto: 'Atomic JSON + PBKDF2', points: ['장외/동시호가 오삭제 차단'] }
};

function switchTab(tab) {
  ['overview', 'infra', 'data', 'app', 'version'].forEach(t => {
    document.getElementById('view-' + t).classList.toggle('hidden', t !== tab);
    document.getElementById('panel-' + t).classList.toggle('hidden', t !== tab);
    document.getElementById('tab-' + t).classList.toggle('active', t === tab);
  });
  const titles = {
    overview: ['⓪ 전체 시스템 구성도 (High-Level Overview)', '클라우드 자동 분석·배포부터 로컬 실전 매매·자가학습 피드백까지 한눈에 파악하는 핵심 구조'],
    infra: ['① 인프라 구성도 (Infrastructure & Network Topology)', '5개 보안/네트워크 존 · 키움 REST 14 TR / WS 프로토콜 · 로컬 멀티스레드 프로세스 경계'],
    data: ['② 데이터 구성도 (Data Pipeline & 19 JSON Stores)', '원천 폴백 체인 → 리스크 v2.0·5-Track·고정 투입 비중 → 19개 JSON 영속화 → 손실 브레이크 폐루프'],
    app: ['③ 어플리케이션 구성도 (Modules & 10-Stage State Machine)', 'Stock-News-and-Schedule ↔ kiwoom-auto-trader 모듈 계층 · 07:35~20:05 상태머신'],
    version: ['④ 버전 비교 (구버전 → 신버전) · 다음 단계', '2026-12-11 종가·스윙 개선으로 바뀐 매매 규칙과 앞으로 할 일']
  };
  document.getElementById('diagram-title').textContent = titles[tab][0];
  document.getElementById('diagram-subtitle').textContent = titles[tab][1];
  const defs = { overview: 'ov-bot', infra: 'infra-kw-rest', data: 'data-proc-risk', app: 'app-b-pm', version: 'app-b-pm' };
  selectNode(defs[tab]);
}

function selectNode(id) {
  const info = NODE_DATA[id];
  if (!info) return;
  document.querySelectorAll('.arch-node').forEach(el => {
    el.classList.toggle('selected', el.getAttribute('data-id') === id);
  });
  document.getElementById('insp-badge').textContent = info.badge;
  document.getElementById('insp-title').textContent = info.title;
  document.getElementById('insp-desc').textContent = info.desc;
  document.getElementById('insp-files').textContent = info.files;
  document.getElementById('insp-proto').textContent = info.proto;
  const ul = document.getElementById('insp-points');
  ul.innerHTML = '';
  info.points.forEach(p => {
    const li = document.createElement('li');
    li.textContent = p;
    ul.appendChild(li);
  });
}

function setZoom(scale) {
  document.getElementById('svg-zoom-wrap').style.transform = 'scale(' + scale + ')';
}

function filterSchemaTable() {
  const q = (document.getElementById('schema-search').value || '').toLowerCase();
  document.querySelectorAll('#schema-table tbody tr').forEach(tr => {
    tr.style.display = tr.textContent.toLowerCase().includes(q) ? '' : 'none';
  });
}

selectNode('ov-bot');
</script>
</body>
</html>"""


def build_encrypted_architecture_tab_html() -> str:
    """
    PNL_CAL_PASSWORD를 사용해 아키텍처 문서를 PBKDF2-HMAC-SHA256(100k) + SHA256-CTR + HMAC-SHA256으로
    암호화해 대시보드 전용 탭 HTML을 생성한다.
    비밀번호 미설정 시 Fail-Closed(평문 노출 원천 차단).
    """
    pw = os.getenv("PNL_CAL_PASSWORD", "").strip()
    if not pw:
        return """
        <div id="arch-lock-wrap" class="dpnl-wrap" style="text-align:center; padding:38px 20px;">
            <div style="font-size:1.8rem; margin-bottom:8px;">🔒</div>
            <div style="font-size:1.08rem; font-weight:800; color:#f8fafc; margin-bottom:6px;">개발자 전용 아키텍처 구성도 (접근 잠금)</div>
            <div style="font-size:0.82rem; color:#94a3b8;">보안 정책상 비밀번호(PNL_CAL_PASSWORD)가 설정된 빌드 환경에서만 암호화 열람이 활성화됩니다.</div>
        </div>
        """

    raw_doc = build_architecture_document_html()
    salt = os.urandom(16)
    nonce = os.urandom(16)
    dk = hashlib.pbkdf2_hmac("sha256", pw.encode("utf-8"), salt, 100000, dklen=64)
    enc_key, mac_key = dk[:32], dk[32:]
    pt = raw_doc.encode("utf-8")
    ks = bytearray()
    ctr = 0
    while len(ks) < len(pt):
        ks.extend(hashlib.sha256(enc_key + nonce + ctr.to_bytes(4, "big")).digest())
        ctr += 1
    ct = bytes(a ^ b for a, b in zip(pt, ks))
    tag = hmac.new(mac_key, salt + nonce + ct, hashlib.sha256).digest()
    b64_payload = base64.b64encode(salt + nonce + tag + ct).decode("ascii")

    return f'''
    <div id="arch-lock-wrap" class="dpnl-wrap" style="text-align:center; padding:36px 20px;">
        <div style="font-size:1.8rem; margin-bottom:8px;">🛠️🔒</div>
        <div style="font-size:1.1rem; font-weight:800; color:#f8fafc; margin-bottom:6px;">개발자 전용 시스템 아키텍처 구성도 (암호화 잠금)</div>
        <div style="font-size:0.82rem; color:#94a3b8; margin-bottom:18px;">PBKDF2 + 256-bit 암호화로 보호 중입니다. 개발자 비밀번호를 입력해야 전체·인프라·데이터·어플리케이션 구성도가 복호화됩니다.</div>
        <div style="display:flex; justify-content:center; align-items:center; gap:8px; flex-wrap:wrap; max-width:420px; margin:0 auto;">
            <input id="arch-pw-input" type="password" placeholder="개발자 비밀번호 입력" onkeydown="if(event.key==='Enter') unlockArchTab();" style="flex:1; min-width:180px; padding:9px 12px; border-radius:8px; border:1px solid #334155; background:#0f172a; color:#f8fafc; font-size:0.9rem;" />
            <button type="button" onclick="unlockArchTab()" style="cursor:pointer; padding:9px 16px; border-radius:8px; border:none; background:#38bdf8; color:#082f49; font-weight:800; font-size:0.88rem;">🔓 잠금 해제</button>
        </div>
        <label style="display:inline-flex; align-items:center; gap:6px; margin-top:12px; font-size:0.78rem; color:#94a3b8; cursor:pointer;">
            <input id="arch-pw-remember" type="checkbox" checked /> 이 기기에서 개발자 잠금해제 기억
        </label>
        <div id="arch-pw-err" style="margin-top:10px; font-size:0.8rem; color:#f87171; min-height:18px;"></div>
    </div>
    <div id="arch-unlocked-area" style="display:none;">
        <div style="display:flex; justify-content:flex-end; align-items:center; gap:8px; margin-bottom:8px; flex-wrap:wrap;">
            <button type="button" onclick="openArchFullscreen()" style="cursor:pointer; background:rgba(56,189,248,0.16); color:#7dd3fc; border:1px solid rgba(56,189,248,0.4); border-radius:7px; padding:5px 11px; font-size:0.78rem; font-weight:700;">🗖 새 탭에서 크게 보기</button>
            <button type="button" onclick="lockArchTab()" style="cursor:pointer; background:rgba(239,68,68,0.16); color:#fca5a5; border:1px solid rgba(239,68,68,0.4); border-radius:7px; padding:5px 11px; font-size:0.78rem; font-weight:700;">🔒 다시 잠그기</button>
        </div>
        <iframe id="arch-blueprint-iframe" sandbox="allow-scripts" style="width:100%; height:960px; border:1px solid #334155; border-radius:12px; background:#0b1120;"></iframe>
    </div>
    <script>
    window.__ARCH_ENC__ = "{b64_payload}";
    window.__ARCH_PLAIN_CACHE__ = "";
    async function _decryptArchPayload(pw) {{
        if (!window.crypto || !window.crypto.subtle) throw new Error("HTTPS 환경에서만 복호화가 지원됩니다.");
        var enc = window.__ARCH_ENC__;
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
    async function unlockArchTab(savedPw) {{
        var inp = document.getElementById("arch-pw-input");
        var err = document.getElementById("arch-pw-err");
        var pw = (typeof savedPw === "string") ? savedPw : (inp ? inp.value.trim() : "");
        if (!pw) {{ if (err) err.textContent = "비밀번호를 입력해 주세요."; return; }}
        if (err) err.textContent = "복호화 중...";
        try {{
            var html = await _decryptArchPayload(pw);
            window.__ARCH_PLAIN_CACHE__ = html;
            var rem = document.getElementById("arch-pw-remember");
            if (typeof savedPw !== "string" && rem && rem.checked) {{
                try {{ localStorage.setItem("binistock_arch_pw", pw); }} catch(e) {{}}
            }}
            var ifr = document.getElementById("arch-blueprint-iframe");
            if (ifr) ifr.srcdoc = html;
            document.getElementById("arch-unlocked-area").style.display = "block";
            document.getElementById("arch-lock-wrap").style.display = "none";
            if (err) err.textContent = "";
        }} catch(e) {{
            if (typeof savedPw === "string") {{
                if (e && e.message === "비밀번호가 일치하지 않습니다.") {{ try {{ localStorage.removeItem("binistock_arch_pw"); }} catch(_) {{}} }}  // 파일 못 받은 경우(오프라인)엔 저장 비번 유지
                if (err) err.textContent = "";
            }} else {{
                if (err) err.textContent = "❌ " + (e.message || "비밀번호가 틀렸습니다.");
            }}
        }}
    }}
    function openArchFullscreen() {{
        if (!window.__ARCH_PLAIN_CACHE__) return;
        try {{
            var blob = new Blob([window.__ARCH_PLAIN_CACHE__], {{type: "text/html;charset=utf-8"}});
            var url = URL.createObjectURL(blob);
            window.open(url, "_blank", "noopener");
        }} catch(e) {{}}
    }}
    function lockArchTab() {{
        try {{ localStorage.removeItem("binistock_arch_pw"); }} catch(e) {{}}
        window.__ARCH_PLAIN_CACHE__ = "";
        var ifr = document.getElementById("arch-blueprint-iframe");
        if (ifr) ifr.srcdoc = "";
        document.getElementById("arch-unlocked-area").style.display = "none";
        document.getElementById("arch-lock-wrap").style.display = "block";
        var inp = document.getElementById("arch-pw-input");
        if (inp) inp.value = "";
    }}
    document.addEventListener("DOMContentLoaded", function() {{
        try {{
            var sp = localStorage.getItem("binistock_arch_pw");
            if (sp) unlockArchTab(sp);
        }} catch(e) {{}}
    }});
    </script>
    '''
