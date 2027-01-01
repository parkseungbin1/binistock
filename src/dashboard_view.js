(()=>{
'use strict';
// 기본 HTML을 남겨 구형 브라우저와 봇에서도 같은 종목과 기록을 읽을 수 있게 한다.
const routeURL=new URL(location.href);
if(routeURL.searchParams.get('view')==='classic'||!window.CSS?.supports('selector(:has(*))')||
   !window.HTMLDialogElement||!Object.hasOwn)return;
try{
const $=(s,p=document)=>p?.querySelector(s)??null, $$=(s,p=document)=>Array.from(p?.querySelectorAll(s)||[]);
const shapes={"home":"M3 3h7v9H3zM14 3h7v5h-7zM3 16h7v5H3zM14 12h7v9h-7z","closing":"M2 18h20M5 14a7 7 0 0 1 14 0M12 2v2M2 6l2 2m18-2-2 2M7 22h10","swing":"M3 17l5-6 5 3 8-10M15 4h6v6M3 21h18","pink":"M3 14h4v6H3zM10 6h4v9h-4zM17 9h4v8h-4zM5 11v3m0 6v2M12 2v4m0 9v4M19 5v4m0 8v3","more":"M5 11a1 1 0 1 1 0 2 1 1 0 0 1 0-2M12 11a1 1 0 1 1 0 2 1 1 0 0 1 0-2M19 11a1 1 0 1 1 0 2 1 1 0 0 1 0-2","cond":"M10 4a6 6 0 1 1-6 6 6 6 0 0 1 6-6M15 15l6 6M8 10l2 2 3-4","down":"M6 9l6 6 6-6","right":"m9 5 7 7-7 7","info":"M12 2a10 10 0 1 1-10 10A10 10 0 0 1 12 2M12 11v5m0-9v.5","clock":"M12 2a10 10 0 1 1-10 10A10 10 0 0 1 12 2M12 6v6l4 2","book":"M4 3h13a2 2 0 0 1 2 2v16H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2M7 3v18M11 8h4m-4 4h4","time":"M4 4v5h5M4 8a9 9 0 1 1 0 8M12 7v5l4 2","markets":"M4 20v-5m5 5V9m5 11V4m5 16v-8","phone":"M7 2h10a2 2 0 0 1 2 2v16a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2M11 18h2","pc":"M4 3h16a2 2 0 0 1 2 2v11H2V5a2 2 0 0 1 2-2M12 16v5M7 21h10","check":"M5 12l4 4L19 6","shield":"M12 2 4 5v6c0 5 3 8 8 11 5-3 8-6 8-11V5zM9 11l2 2 4-4","arrow":"M4 12h16m-7-7 7 7-7 7","condition":"M10 4a7 7 0 1 1-7 7 7 7 0 0 1 7-7m5 12 6 6M7 11l2 2 4-4","breakout":"M3 20V4m0 16h18M6 15l5-5 3 3 7-9M15 4h6v6","disclosure":"M5 3h12v18H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2ZM17 7h4v12a2 2 0 0 1-2 2h-2M7 7h6m-6 4h6m-6 4h4","history":"M3 20h18M6 16v-5m6 5V4m6 12V8","flow":"M2 12h4l4-9 4 18 4-9h4","theme":"M12 6a4 4 0 1 1-8 0 4 4 0 0 1 8 0M21 15a6 6 0 1 1-12 0 6 6 0 0 1 12 0M6 17a2 2 0 1 1-4 0 2 2 0 0 1 4 0","pnl_cal":"M3 7h18v13H3zM3 7V5l15-2v4M21 11h-7v5h7M17 13.5h.01","swing_history":"M3 4v16h18M6 12l4-3 3 6 7-10M17 5h3v3","calendar":"M4 5h16a1 1 0 0 1 1 1v14H3V6a1 1 0 0 1 1-1ZM7 3v4m10-4v4M3 10h18M7 14h2m3 0h1m3 0h1M7 17h2","playbook":"M12 6C8 3 6 3 2 4v15c4-1 7-1 10 2 3-3 6-3 10-2V4c-4-1-6-1-10 2v15","arch":"M9 3h6v5H9zM3 16h6v5H3zM15 16h6v5h-6zM12 8v4H6v4m6-4h6v4","calc":"M6 2h12a2 2 0 0 1 2 2v16a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2ZM8 6h8v3H8zM8 13h.4m3.6 0h.4m3.6 0h.4M8 17h.4m3.6 0h.4m3.6 0h.4","sun":"M12 7a5 5 0 1 0 0 10 5 5 0 1 0 0-10M12 2v2m0 16v2M2 12h2m16 0h2M5 5l1 1m12 12 1 1m0-14-1 1M6 18l-1 1","cloud":"M5 18a4 4 0 0 1-1-7.9 7.3 7.3 0 0 1 14-2A5 5 0 0 1 19 18M12 21V10m-4 4 4-4 4 4","moon":"M20 15A9 9 0 0 1 9 4a9 9 0 1 0 11 11Z","back":"M20 12H4m7-7-7 7 7 7","cross":"M6 6l12 12M18 6 6 18","menu":"M3 6h18M3 12h18M3 18h18","refresh":"M4 4v6h6M4 9a8 8 0 1 1 .4 7","lock":"M6 10h12a2 2 0 0 1 2 2v8H4v-8a2 2 0 0 1 2-2Zm2 0V7a4 4 0 0 1 8 0v3m-4 4v2","globe":"M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0M2 12h20M12 2c6 5 6 15 0 20-6-5-6-15 0-20Z","dollar":"M12 2v20m5-15a4 3 0 0 0-4-3h-2a4 4 0 1 0 0 8h2a4 4 0 1 1 0 8h-2a4 3 0 0 1-4-3","rows":"M4 5h16M4 12h16M4 19h16","external":"M13 4h7v7m0-7L9 15M9 4H4v16h16v-5","watch":"M2 12Q12-2 22 12 12 26 2 12ZM15 12a3 3 0 1 0-6 0 3 3 0 0 0 6 0","flag":"M5 21V4m0 1c4-5 10 4 15-1v10c-5 5-11-4-15 1","filter":"M3 6h18m-15 6h12m-9 6h6","grid":"M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z"};
const icon=(id,d=18)=>'<svg aria-hidden="true" class="vi vi-'+id+'" viewBox="0 0 24 24" width="'+d+'" height="'+d+'" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="'+(shapes[id]||shapes.grid)+'"/></svg>';
function create(tag,cls,html=''){let el=document.createElement(tag);if(cls)el.className=cls;if(html)el.innerHTML=html;return el}
function btn(cls,title,html){const e=create('button',cls,html);e.type='button';e.title=title;e.setAttribute('aria-label',title);return e}
const t=e=>e?.textContent.trim()||'', esc=s=>String(s??'').replace(/[&<>"']/g,x=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[x]));
const format=n=>Number(n).toLocaleString('ko-KR',{maximumFractionDigits:2}), side=n=>n>0?'rise':n<0?'fall':'flat', sign=n=>(n>0?'+':'')+Number(n).toFixed(2)+'%';
const main=document.body;
const names={home:'오늘의 시장',closing:'종가베팅',swing:'스윙추천',condition:'내 조건식',pink:'분홍봉',breakout:'돌파·눌림',flow:'수급플로우',theme:'테마',disclosure:'공시',calendar:'주요일정',pnl_cal:'일별손익',history:'종가성과',swing_history:'스윙성과',playbook:'매매공식',arch:'아키텍처',macro:'시장 지표·계산기',guide:'시간대별 매매 가이드'};
const navOrder=[['매매 전략',['closing','condition','swing','pink','breakout']],['시장 탐색',['flow','theme','disclosure','calendar']],['성과 기록',['pnl_cal','history','swing_history']],['도구',['macro','guide','playbook','arch']]];
const subtitles={closing:'AI 종가로 포착한 종목과 판정 근거',swing:'2~5일 추세와 눌림목을 확인합니다.',condition:'키움 조건식 전체 명단과 종가 기준 판정',pink:'V5 신호와 상위 테마 관찰을 구분해서 봅니다.',breakout:'당일 기준봉과 이후 눌림목을 구분해서 봅니다.',flow:'섹터별 거래대금과 구성 종목',theme:'테마별 등락률과 주요 종목',disclosure:'후보 종목 뉴스와 공시 원문',calendar:'국내외 주요 일정과 당일 위험 요인',history:'최근 30일 종가 후보와 다음 날 결과',swing_history:'최근 30일 스윙 진입과 청산 결과',playbook:'전략별 활용 방법과 용어 사전',pnl_cal:'실제 매매 기록과 검증 자료',arch:'시스템 구성과 데이터 흐름',macro:'정기판 안전점수와 글로벌 지표, 시드별 주문량',guide:'시간대에 맞는 지침을 확인하세요.'};
const icoKey=k=>({macro:'calc',guide:'clock'}[k]||k);
const origNav=$('nav.top-sticky-nav'), mobile=$('nav.mobile-bottom-nav'), origHeader=$('header'), title=$('h1',origHeader), quick=$('.quick-etf-bar'), actions=$('.header-right-controls'), clock=$('.time-badge'), live=$('#live-board'), risk=$('.risk-banner-card'), macro=$('.macro-accordion'), guide=$('.guide-accordion'), today=$('#today-box'), marcap=$('.marcap-filter-bar'), footer=$('footer'), mainAnchor=$('#rec-main-anchor');
const tracks=Object.fromEntries($$('.rec-container').map(e=>[e.id.slice(4,-10).replaceAll('-','_'),e]));
const primaries=$$('.nav-big-btn',origNav), secondary=$$('.nav-sub-btn',origNav), navMap=Object.fromEntries([...primaries,...secondary].map(b=>[b.dataset.track,b]));
const mainStocks=['closing','swing','condition','breakout'];
let page='home',compact=false;
const jump=(e,block='start')=>{if(e)requestAnimationFrame(()=>e.scrollIntoView({block,behavior:'instant'}))};
function cleanLead(el){
 if(!el)return;
 const node=[...el.childNodes].find(e=>e.nodeType===3&&e.textContent.trim());if(!node)return;
 const m=node.textContent.match(/^(\s*(?:[\p{Extended_Pictographic}\u2190-\u21ff\u2300-\u23ff\uFE0F\u200D]\s*)+)/u);if(!m)return;
 const dec=create('span','old-deco');dec.textContent=m[1];dec.setAttribute('aria-hidden','true');
 node.textContent=node.textContent.slice(m[1].length);node.before(dec);
}
function makeFold(els,caption,key='info',extra=''){
 if(!els.length)return null;
 const d=create('details','vFold '+extra),s=create('summary','',icon(key,17)+'<span>'+esc(caption)+'</span>'+icon('down',17));
 els[0].before(d);d.append(s);const contents=create('div','foldBody');d.append(contents);contents.append(...els);return d;
}
if(![origNav,mobile,origHeader,title,quick,actions,clock,live,risk,macro,guide,today,marcap,footer,
     $('.lv-line',live),$('#live-market'),$('#live-status'),...mainStocks.map(k=>tracks[k]),tracks.pink,
     ...['closing','condition','swing','pink'].map(k=>navMap[k])].every(Boolean))return;
// 기존 모바일 보정의 강제 글꼴과 내비게이션 배치만 새 화면보다 우선하지 않게 한다.
const baseStyle=Array.from(document.head.querySelectorAll('style')).find(e=>e.textContent.includes('.top-sticky-nav'));
if(baseStyle)baseStyle.textContent=baseStyle.textContent.replace(/!important/gi,'');
$('#dashboard-design').media='all';
main.classList.add('bv');
const shell=create('div','shell'), rail=create('aside','rail'), stage=create('div','stage'), content=create('main','view'), dashboard=create('section','overview'), workarea=create('section','workarea'), worktitle=create('div','worktitle'), trackHolder=create('div','tracks'), utilities=create('div','utilarea');
const headerTitle=create('div','pageHeading'), sideNav=create('nav','sideNav'),backdrop=btn('drawerShade','닫기',''), openMenu=btn('v-square openMenu','전체 메뉴',icon('menu',23)), closeMenu=btn('v-square closeMenu','전체 메뉴 닫기',icon('cross',20));
sideNav.setAttribute('aria-label','전체 메뉴');
const brand=btn('brand','비니stock 첫 화면','<svg class="logoMark" width="34" height="34" viewBox="0 0 40 40" aria-hidden="true"><defs><linearGradient id="blue-ic" x1="0" x2=".85" y2="1"><stop stop-color="#74c6ff"/><stop offset="1" stop-color="#4659ff"/></linearGradient></defs><rect width="40" height="40" rx="12" fill="url(#blue-ic)"/><g fill="#fff"><rect x="9" y="18" width="5.5" height="13" rx="2.5"/><rect x="17.5" y="9" width="5.5" height="22" rx="2.5"/><rect x="26" y="15" width="5.5" height="16" rx="2.5"/><circle cx="28.8" cy="9" r="2.8" fill="#aefffc"/></g></svg><span>비니<span>stock</span></span>');
const brandBar=create('div','brandBar');brandBar.append(brand,closeMenu);
const touchLogo=brand.cloneNode(true);touchLogo.classList.add('touchLogo');touchLogo.querySelector('svg').innerHTML=touchLogo.querySelector('svg').innerHTML.replaceAll('blue-ic','blue-tc');
const titleWrap=create('div','railFoot');cleanLead(title);titleWrap.append(title);
rail.append(brandBar,sideNav,titleWrap);
const bodyHead=create('div','hInner');bodyHead.append(openMenu,touchLogo,quick,actions);origHeader.prepend(bodyHead);
main.append(shell,backdrop);shell.append(rail,stage);stage.append(origHeader,content);content.append(dashboard,workarea,utilities,footer);
const sideButtons={};
function registerSide(key,slot,existing){
 const b=existing||btn('','', '');
 if(!existing){b.removeAttribute('aria-label');b.title=names[key];b.append(create('span','sText',names[key])); b.addEventListener('click',()=>go(key))}
 else cleanLead(b);
 b.classList.add('sideItem');b.dataset.route=key;b.prepend(create('span','sIcon',icon(icoKey(key),18)));
 let count='';
 if(['closing','swing','condition'].includes(key))count=$$('.rec-card[data-code]',tracks[key]).length;
 if(key==='disclosure')count=$$('.disclosure-card',tracks[key]).length;
 if(count!=='')b.append(create('small','sCnt',String(count)));
 if(['pnl_cal','arch'].includes(key))b.append(create('span','sLock',icon('lock',14)));
 slot.append(b);sideButtons[key]=b;
}
registerSide('home',sideNav);
for(const [title,items] of navOrder){
 let group=create('section','sGroup');group.append(create('h3','sLabel',title));sideNav.append(group);
 for(const k of items)registerSide(k,group,navMap[k]?.classList.contains('nav-sub-btn')?navMap[k]:null)
}
for(const b of primaries){
 const k=b.dataset.track;
 b.prepend(create('span','picon '+k,icon(k,21)));
 b.append(create('span','jump',icon('right',16)));
 cleanLead($('.nav-big-title',b));
}
for(const b of $$('.mob-tab-btn',mobile)){
 const e=$('.mob-ico',b);e.classList.add('old-deco');
 b.prepend(create('span','micon',icon(b.dataset.track,20)));
}
for(const [sel,shape,tip] of [['#refresh-now-btn','refresh','실시간 새로고침'],['#cloud-modal-btn','cloud','클라우드 갱신'],['#theme-toggle-btn','sun','밝은 화면·어두운 화면'],['.risk-quick-refresh-btn','refresh','정기판 새로고침']]){
 const b=$(sel);if(!b)continue;cleanLead(b);b.prepend(create('span','toolicon',icon(shape,17)+(shape==='sun'?icon('moon',17):'')));b.setAttribute('aria-label',tip);b.title=tip;
}
cleanLead($('.quick-label'));cleanLead($('.quick-tag:last-child'));
const mobileQuick=btn('v-square mobileQuick','글로벌 빠른 링크',icon('globe',19));
actions.prepend(mobileQuick);mobileQuick.setAttribute('aria-expanded','false');
mobileQuick.onclick=()=>{let open=origHeader.classList.toggle('showLinks');mobileQuick.setAttribute('aria-expanded',String(open))};
const drawer=(on)=>{
 main.classList.toggle('menuOn',on);openMenu.setAttribute('aria-expanded',String(on));
 if(on){closeMenu.focus();sideButtons[page]?.scrollIntoView({block:'nearest'})}
};
openMenu.onclick=()=>drawer(true);closeMenu.onclick=()=>{drawer(false);openMenu.focus()};backdrop.onclick=closeMenu.onclick;
brand.onclick=touchLogo.onclick=()=>go('home');document.addEventListener('keydown',e=>{if(e.key==='Escape'){if(main.classList.contains('menuOn'))closeMenu.onclick();origHeader.classList.remove('showLinks')}});
const topTitle=create('div','homeTitle','<h1>오늘의 시장</h1>');
const liveLine=$(':scope>.lv-line',live);liveLine.prepend(create('i','pulse'));
const deskstamp=create('div','boardStamp');deskstamp.append(clock);
const timings=create('details','timings');
const timeLabel='시황 확인 중';
const ts=create('summary','', '<span class="miniStatus">'+esc(timeLabel)+'</span>'+icon('down',14));
const timeContents=create('div','timeContents');
timings.append(ts,timeContents);
timeContents.append(liveLine,deskstamp);
headerTitle.append(topTitle,timings);
document.addEventListener('click',e=>{if(!timings.contains(e.target))timings.open=false});
document.addEventListener('keydown',e=>{if(e.key==='Escape')timings.open=false});
const quickLinks=create('div','quickActions');
const addQuick=(label,ico,route,host=quickLinks,tip='')=>{let b=btn('vAction',tip||label,icon(ico,16)+'<span>'+label+'</span>');b.onclick=route;host.append(b);return b};
const overviewTop=create('div','overviewTop');
const liveDetailToggle=addQuick('글로벌 지표·수급','globe',()=>{const e=$('.lv-fold',live);if(e){e.open=!e.open;if(e.open)jump(e,'nearest')}});
addQuick('시장 안전점수','shield',()=>go('macro'));
addQuick('시드 계산기','calc',()=>{go('macro');jump($('.vCalc'),'start')});
addQuick('시간대 가이드','clock',()=>go('guide'));
overviewTop.append(headerTitle,live,quickLinks);
const todayGrid=create('div','dayGrid'), decorNav=create('div','navCaption','<h2>전략별 현황</h2><small>정기판</small>');
origNav.prepend(decorNav);
const quickToolbox=create('div','mobileTools');
todayGrid.append(today,origNav);
const avgBox=create('div','scanBox');
dashboard.append(overviewTop,todayGrid,avgBox);
for(const sel of ['.tp-title','.tp-sec','.tp-st','.tp-off','.tp-src','.tp-realbtn'])$$(sel,today).forEach(cleanLead);
$('.tp-tog',today)?.setAttribute('role','button');
const stateMini=$('.tp-mini',today);if(stateMini)stateMini.classList.add('summaryState');
const statusOff=$('.tp-off',today),cols=$$('.tp-cols>div',today);
if(cols[1]&&statusOff&&!statusOff.classList.contains('tp-paused')&&t(statusOff).includes('스윙 쉼'))cols[1].append(statusOff);
if(cols[1]&&!$('.tp-row',cols[1]))cols[1].classList.add('noSwings');
for(const c of $$('.tp-row',today)){
 c.setAttribute('role','button');c.tabIndex=0;c.title='해당 종목의 상세 카드 보기';
 const src=$('.tp-src',c),nm=$('.tp-main b',c);if(nm&&src){const v=create('span','vName');nm.before(v);v.append(nm,src);}
 if(src)src.classList.add(c.getAttribute('onclick')?.includes('condition')?'condSrc':'aiSrc');
 c.append(create('span','toCard',icon('right',16)));
}
for(const el of $$('.tp-tog,.tp-realbtn,.tb-b,.tp-row')){
 el.setAttribute('tabindex','0');el.setAttribute('role','button');el.addEventListener('keydown',e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();el.dispatchEvent(new MouseEvent('click',{bubbles:true,cancelable:true}))}});
}
$('.tp-title',today)?.prepend(create('span','headlineGlyph',icon('flag',18)));
const stockData=[...$$('.rec-card[data-code]',tracks.closing),...$$('.rec-card[data-code]',tracks.condition)];
const seen=new Set(stockData.map(n=>n.dataset.code)),total=seen.size,notifyText=t($('.tp-mini',today)).replace(/^[·\s]+/,'');
{
 const resting=!!$('.tp-paused',today);
 const planned=!!$('.tp-row[data-tpkind="buy"]',today);
 const label=resting?'종가·조건식 대조 '+total+'종목':total?'종가·조건식 '+total+'종목':'종가·스윙';
 const line=create('div','recap','<div class="recapText"><strong>'+label+'</strong>'+(resting?'':'<span>'+esc(notifyText.replace(/^매수 예정/,'자동 매수 예정'))+'</span>')+'</div>');
 const tips=$('.tp-note',today);if(tips){const note=makeFold([tips],'후보 순서 안내','info','explainOrder');line.append(note)}
 const anchor=planned&&$('#tp-pink',today)||$('.tp-cols',today);
 anchor?.before(line);
}
const tpToggleButton=$('.tp-tog',today);
if(tpToggleButton){
 const initial=t(tpToggleButton);tpToggleButton.title=initial;tpToggleButton.setAttribute('aria-label',initial);tpToggleButton.append(create('span','arrowWrap',icon('down',18)));
 const trackState=()=>tpToggleButton.setAttribute('aria-expanded',String(!today.classList.contains('tp-collapsed')));
 trackState();new MutationObserver(trackState).observe(today,{attributes:true,attributeFilter:['class']});
}
for(const col of cols){
 const entries=$$('.tp-row',col);if(!entries.length)continue;
 const sec=$('.tp-sec',col),facts=entries.some(n=>$('.tp-why',n));
 if(sec&&facts){
 const exp=btn('toggleWhy','각 후보의 판정 사유 펼치기','판정 사유'+icon('down',15));
 exp.setAttribute('aria-expanded','false');exp.onclick=()=>{const shown=col.classList.toggle('withReason');exp.setAttribute('aria-expanded',String(shown));exp.setAttribute('aria-label','각 후보의 판정 사유 '+(shown?'접기':'펼치기'))};sec.append(exp)
 }
 for(const row of entries){
   const sub=$('.tp-sub:not(.tp-why)',row);if(!sub)continue;
   const a=t(sub).split(/\s*·\s*/);if(a.length!==3)continue;
   const children=a.map((s,k)=>{const el=create('span',['tpScore','tpMove','tpArea'][k]);el.textContent=s;return el});
   sub.replaceChildren(children[0],create('span','old-deco',' · '),children[1],create('span','old-deco',' · '),children[2]);sub.classList.add('tpFields');
   const src=$('.tp-src',row);if(src){const line=create('span','subLine');line.append(src,children[2]);$('.tp-main',row).append(line)}
   children[1].classList.add(a[1].startsWith('-')?'fall':a[1].startsWith('+')?'rise':'flat');
 }
}
const realtime=$('.tp-realbar',today);if(realtime){const b=$('.tp-realbtn',realtime);if(b)b.prepend(create('span','tinyLock',icon('lock',14)))}
/* 화면 첫 번째 단에서 전략과 개인 성과를 분리한다. */
const menuList=$('.nav-primary-grid',origNav),profit=navMap.pnl_cal;
if(menuList&&realtime&&profit){
 profit.classList.add('profitLink');profit.title=t($('.nav-big-sub',profit));realtime.append(profit);
 const action=btn('nav-big-btn variantBreak','돌파·눌림 보기','<span class="picon breakout">'+icon('breakout',21)+'</span><div class="nav-big-top"><span class="nav-big-title">돌파·눌림</span><span class="nav-big-cnt">'+$$('.rec-card[data-code]',tracks.breakout).length+'종목</span></div><span class="nav-big-sub">당일 기준봉과 눌림목</span><span class="jump">'+icon('right',16)+'</span>');
 action.dataset.track='breakout';action.onclick=()=>go('breakout');
 menuList.append(navMap.closing,navMap.condition,navMap.swing,navMap.pink,action);
}
const liveMarket=$('#live-market');
function decorateMarket(){
 const grid=$('.lv-market',liveMarket);
 const data=liveMarket.marketSnapshot;
 if(!grid||grid.dataset.styled||data?.indices?.length!==2)return;
 grid.dataset.styled='1';
 const columns=Array.from(grid.children),nasd=data.globalData?.find(x=>x[0]?.includes('나스닥 선물'));
 const gauge=columns[2];
 if(nasd&&gauge){
 const cell=create('div','kpi nasdaq','<span>나스닥 선물</span><b>'+esc(nasd[1]==null?'미확인':format(nasd[1]))+'</b><small class="'+side(nasd[2])+'">'+(nasd[2]==null?'미확인':sign(nasd[2]))+'</small>');
 const other=data.globalData.find(x=>x[0]==='반도체');
 if(other)cell.append(create('div','kpiFoot','<span>반도체</span><strong class="'+side(other[2])+'">'+(other[2]==null?'미확인':sign(other[2]))+'</strong>'));
 gauge.before(cell);
 }
 for(let j=0;j<2;j++){
  const c=columns[j],xs=data.indices[j];c.classList.add('kpi');
  const v=k=>xs[k]==null?'미확인':(xs[k]>0?'+':'')+format(xs[k])+'억';
  c.append(create('div','kpiFoot','<span>외인 <strong class="'+side(xs[3])+'">'+v(3)+'</strong></span><span>기관 <strong class="'+side(xs[4])+'">'+v(4)+'</strong></span>'));
 }
 if(gauge&&data.health!=null){
  const n=Math.min(100,Math.max(0,+data.health||0));
  gauge.classList.add('kpi','gauge');
  gauge.append(create('div','dial','<svg viewBox="0 0 76 76" aria-hidden="true"><circle class="ringBase" cx="38" cy="38" r="31" fill="none" stroke-width="6"/><circle class="ringBar" cx="38" cy="38" r="31" fill="none" stroke-linecap="round" stroke-width="6" pathLength="100" stroke-dasharray="'+n+' 100" transform="rotate(-90 38 38)"/></svg><span>'+n+'</span>'));
  const regular=t($('.market-health-num',risk));
  if(regular)gauge.append(create('div','kpiFoot','<span>정기판 <strong>'+esc(regular)+'점</strong></span>'));
 }
 for(const el of Array.from(grid.children)){el.tabIndex=0;el.setAttribute('role','button');el.title='시장 지표와 정기판 점수 보기';el.addEventListener('click',()=>go('macro'));el.onkeydown=e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();go('macro')}}}
 const fold=$('.lv-fold',liveMarket);if(fold){fold.ontoggle=()=>liveDetailToggle.setAttribute('aria-expanded',String(fold.open))}
}
new MutationObserver(decorateMarket).observe(liveMarket,{childList:true});decorateMarket();

const themeNodes=$$('.tb-b',tracks.theme);
const themes=themeNodes.map((node,i)=>{let v=t($('title',node)),m=v.match(/\s([+-]?[\d.]+)%$/);return {i,name:m?v.slice(0,-m[0].length):v,v:m?Number(m[1]):null}}).filter(x=>x.v!==null);
const flows=$$('.tmf-card',tracks.flow).map((c,i)=>{
 const name=($('.tmf-sector-name',c)?.firstChild?.textContent||'').trim().replace(/^#/,'');
 const text=t($('.tmf-vol-pill b',c));
 const v=parseFloat(text.replaceAll(',',''))*(text.includes('조')?10000:1);
 return {name,text,v,i,node:c}
}).filter(x=>Number.isFinite(x.v)).sort((a,b)=>b.v-a.v);
const tabsForList=(type,title,subtitle)=>{const el=create('section','vizPanel '+type+'Vis'),h=create('div','vizHead','<div><h2>'+title+'</h2><small>'+subtitle+'</small></div>');let b=btn('moreLink','전체 '+title+' 보기','전체 보기'+icon('right',14));b.onclick=()=>go(type);h.append(b);el.append(h);avgBox.append(el);return el};
const flowPanel=tabsForList('flow','섹터별 거래대금','수급플로우 · 표시 금액 기준');
const bars=create('div','bars');
for(const x of flows.slice(0,5)){
 const b=btn('barRow',x.name+' 섹터 보기','<span class="sectorLabel">'+esc(x.name)+'</span><span class="barWell"><i style="width:'+Math.max(0,100*x.v/flows[0].v)+'%"></i></span><strong>'+esc(x.text)+'</strong>');
 b.onclick=()=>{go('flow');$('.tmf-filter-btn',tracks.flow)?.click();jump(x.node,'center');highlight(x.node)};bars.append(b);
}
if(!flows.length)bars.append(create('p','vMissing','섹터별 거래대금 자료를 기다리고 있습니다.'));
flowPanel.append(bars);
const themePanel=tabsForList('theme','테마 등락률','네이버 증권 · 상승·하락 상위 각 3개');
const tileList=create('div','heat');
const selectedThemes=[...themes.filter(x=>x.v>=0).sort((a,b)=>b.v-a.v).slice(0,3),...themes.filter(x=>x.v<0).sort((a,b)=>a.v-b.v).slice(0,3)];
for(const x of selectedThemes){
 const b=btn('heatItem '+side(x.v),x.name+' 구성 종목 보기','<span>'+esc(x.name)+'</span><strong>'+sign(x.v)+'</strong>');
 b.style.setProperty('--weight',Math.min(31,Math.round(10+Math.abs(x.v)*2.6))+'%');
 b.onclick=()=>{go('theme');window.tbShow(x.i);jump($('#tb-detail'),'nearest')};
 tileList.append(b);
}
if(!selectedThemes.length)tileList.append(create('p','vMissing','테마 등락률 자료를 기다리고 있습니다.'));
themePanel.append(tileList);
const oldShow=window.tbShow;
window.tbShow=i=>{oldShow?.(i);themeNodes.forEach((n,j)=>{n.classList.toggle('chosen',j===i);n.setAttribute('aria-pressed',String(j===i));n.setAttribute('aria-label',t($('title',n)))})};
themeNodes.forEach((n,j)=>{n.classList.toggle('chosen',j===0);n.setAttribute('aria-pressed',String(j===0));n.setAttribute('aria-label',t($('title',n)))})
const headingControls=create('div','topPageControls'), returnHome=btn('v-square returnHome','오늘의 시장으로',icon('back',20));
returnHome.onclick=()=>go('home');
const headingText=create('div','headText','<h1></h1><p></p>'),clockcopy=create('span','smallStamp',esc(t(clock)));
worktitle.append(returnHome,headingText,headingControls);
const jumpCalc=addQuick('시드 계산기','calc',()=>{go('macro');jump($('.vCalc'))},headingControls);
headingControls.append(clockcopy);
const stratNav=create('div','stratNav');
for(const k of ['closing','condition','swing','pink','breakout']){
 const name=names[k],ct=k==='pink'?t($('.nav-big-cnt',navMap[k])):$$('.rec-card[data-code]',tracks[k]).length;
 const b=btn('strat_'+k,name+' 보기',icon(k,17)+'<span>'+name+'</span><small>'+esc(ct)+'</small>');
 b.dataset.route=k;b.onclick=()=>go(k);stratNav.append(b)
}
const viewControl=create('div','listControl');
const bigMode=btn('viewChoice','카드로 보기',icon('grid',16)+'<span>카드</span>'),miniMode=btn('viewChoice','간략한 목록으로 보기',icon('rows',16)+'<span>목록</span>');
viewControl.append(bigMode,miniMode);marcap.append(viewControl);
const capTrigger=btn('capTrigger','시가총액 필터 선택',icon('filter',16)+'<span>시가총액 전체보기</span>'+icon('down',15));
capTrigger.setAttribute('aria-expanded','false');
const capMenu=create('div','capMenu');
capMenu.append(...$$('.mfilter-btn',marcap));marcap.prepend(capTrigger);marcap.append(capMenu);
const capShow=open=>{capTrigger.setAttribute('aria-expanded',String(open));marcap.classList.toggle('openCap',open)};
capTrigger.onclick=()=>capShow(!marcap.classList.contains('openCap'));
capMenu.addEventListener('click',event=>{
 const b=event.target.closest('button');if(!b)return;
 $('span',capTrigger).textContent=t(b)==='전체보기'?'시가총액 전체보기':t(b);
 capShow(false)
});
const syncMode=v=>{compact=v;main.classList.toggle('compactList',v);bigMode.setAttribute('aria-pressed',String(!v));miniMode.setAttribute('aria-pressed',String(v))};
bigMode.onclick=()=>syncMode(false);miniMode.onclick=()=>syncMode(true);syncMode(false);
workarea.append(worktitle,mainAnchor,stratNav,marcap,trackHolder);
trackHolder.append(...Object.values(tracks));
const macroBox=create('div','macroBox'),guideBox=create('div','guideBox');
macroBox.append(risk,macro);guideBox.append(guide);utilities.append(macroBox,guideBox);
const calc=$('.macro-accordion-body>div:last-child',macro);
if(calc)calc.classList.add('vCalc');
const macroJumps=create('div','macroJumps');
const titles=$$('.macro-accordion-body>div',macro);
for(const [j,n,shape] of [[0,'글로벌 지표','globe'],[1,'추천 레이더','flow'],[4,'주도 섹터','history'],[5,'시드 계산기','calc']]){
 if(titles[j])addQuick(n,shape,()=>{macro.open=true;jump(titles[j])},macroJumps)
}
macroBox.prepend(macroJumps);
const statusFilters=()=>{
 if(!(mainStocks.includes(page)))return;
 for(const grid of $$('.rec-grid',tracks[page])){
   const cards=$$('.rec-card[data-code]',grid);if(!cards.length)continue;
   let m=$('.noMatch',grid);if(!m){m=create('p','noMatch','해당 시가총액 범위에 종목이 없습니다. ');const reset=btn('resetFilter','필터 초기화','전체보기');reset.onclick=()=>$('.mfilter-btn',marcap).click();m.append(reset);grid.append(m)}
   m.hidden=cards.some(c=>c.style.display!=='none');
 }
};
const originalFilter=window.filterByMarcap;
window.filterByMarcap=(kind,b)=>{const former=$('.pb-filter-btn.active');originalFilter(kind,b);for(const card of $$('.rec-card[data-code]'))if(card.style.display==='flex')card.style.removeProperty('display');if(former)former.classList.add('active');statusFilters();};
const originalPlay=window.filterPlaybook;
window.filterPlaybook=(kind,b)=>{originalPlay(kind,b);};
const originFlow=window.filterFlowSectors;
window.filterFlowSectors=(type,b)=>{
 originFlow(type,b);
 const grid=$('.tmf-grid',tracks.flow);if(!grid)return;
 let n=$('.noMatch',grid);if(!n){n=create('div','noMatch','이 조건에 해당하는 섹터가 없습니다.');grid.append(n)}
 n.hidden=$$('.tmf-card',grid).some(c=>c.style.display!=='none');
};
for(const key of mainStocks){
 const block=tracks[key],criteria=$(':scope>.criteria-card',block),banner=$(':scope>.rec-strategy-banner',block);
 if(banner&&banner.nextElementSibling&&!banner.nextElementSibling.className)banner.nextElementSibling.classList.add('indexGuide');
 if(criteria){
   const array=[banner,criteria].filter(Boolean);
   const fold=makeFold(array,names[key]+' 선별 기준과 매매 가이드','book','strategyInfo');
   if(fold){
    const guide=$('.indexGuide',block);
    if(guide)fold.before(guide);
   }
 }
 for(const c of $$('.rec-card[data-code]',block)){
   const tp=$('.rec-card-top',c),details=$('.rec-details-toggle',c);
   const exp=btn('cardOpen','종목 카드 전체 보기',icon('down',19));
   exp.setAttribute('aria-expanded','false');
   exp.onclick=()=>{const v=c.classList.toggle('unroll');exp.setAttribute('aria-expanded',String(v))};
   tp.append(exp);
   const arrow=$('.rec-chart-link',c); if(arrow)arrow.setAttribute('title','기존 외부 호가·차트 링크');
   if(details)details.addEventListener('toggle',()=>{if(details.open)c.classList.add('reading');else c.classList.remove('reading')});
 }
}
/* 종목의 모든 원문과 링크를 유지하면서 읽는 순서를 맞춘다. */
for(const card of $$('.rec-card[data-code]')){
 for(const el of $$('.rec-score-badge,.rec-exit-rule,.rec-gate-badge,.rec-date-badge,.cat-label,.rec-desc-title,.rec-details-summary span,.rec-chart-link,.rec-tag,.sr-status-line,.sr-pill,.rec-period-tag',card))cleanLead(el);
 const score=$('.rec-score-badge',card),change=$('.rec-change-box',card),name=$('.rec-stock-title',card),gate=$('.rec-gate-badge',card);
 const separate=(el,regex,keys)=>{
  const node=[...el.childNodes].find(n=>n.nodeType===3&&n.textContent.trim()),m=node?.textContent.trim().match(regex);if(!m)return;
  const stack=keys.map((k,i)=>{const part=create('span',k);part.textContent=m[i+1]||'';return part});node.replaceWith(...stack);
 };
 if(score)separate(score,/^(.*?)(\s*\d+(?:\.\d+)?점)$/,['labelScore','numScore']);
 if(change)separate(change,/^([+-]?[\d.]+%)(.*)$/s,['movePercent','moveMeta']);
 if(gate)separate(gate,/^(.*?)(\s*\(.*\))$/s,['gateStatement','gateReason']);
 if(name){const meta=create('div','stockMeta'),group=$$('.rec-market-badge,.rec-sector-badge,.rec-marcap-badge',name);
  if(group.length){meta.append(...group);name.append(meta)}}
 const info=$('.rec-details-summary>span:first-child',card);
 if(info)separate(info,/^(.*?)(\s*\(.*\))$/s,['detailTitle','detailSubjects']);
 const tags=$('.rec-tags-row',card),ex=$('.rec-exit-rule',card),news=$('.rec-cat-card',card),date=$('.rec-date-badge',card);
 const groups=[ex,date,tags,news].filter(Boolean);
 if(groups.length){const f=makeFold(groups,news?'매매 규칙과 핵심 재료':'매매 규칙과 특징','book','stockFacts');if(f){const mate=$('.rec-details-toggle',card);if(mate)mate.before(f)}}
}
for(const el of $$('.mfilter-label,.indexGuide>b,.criteria-head>span,.rec-strategy-banner,.empty-card'))cleanLead(el);
for(const el of $$('.indexGuide')){
 let parts=[...el.children],tools=parts.slice(1);
 if(tools.length){let fold=makeFold(tools,'지수 조건 상세','info','guideMore'); if(fold){el.append(fold);const state=$('b',tools[0]);if(state){const stateText=create('span','indexMode');stateText.textContent='지수 기준 판정';parts[0].after(stateText);$('.foldBody',fold).append(create('span','modeCaveat','지수 조건을 설명하는 문구입니다. 실제 자동 매수 여부는 매매봇 설정을 따릅니다.'))}}}
}
const forms=$('.pb-filter-btn',tracks.playbook)?.parentElement;if(forms)forms.classList.add('formulaFilters');
const themeIntro=$('.tb-note',tracks.theme); if(themeIntro)cleanLead(themeIntro);
const history=tracks.history;
const histBlocks=$$(':scope>div',history).filter(n=>!n.className);
if(histBlocks.length>=7){
 histBlocks.forEach(e=>e.classList.add('histPanel'));
 const namesToShow=['누적 수익지수와 최대 낙폭','AI 오답노트와 자가보정','실제 손익과 트랙레코드 대조','그림자 H · ATR 비중 비교','그림자 G · 금요일 매수 가정','그림자 I · 종가 규칙과 강의 태그','그림자 J · 중소형 첫 돌파'];
 histBlocks.forEach((e,i)=>{if(i>=1&&namesToShow[i])makeFold([e],namesToShow[i],i>2?'watch':'history','histFold')});
 const stats=$('.track-summary-grid',history);if(stats)history.prepend(stats);
}
const sc=$('.track-summary-grid',tracks.swing_history);if(sc)tracks.swing_history.prepend(sc);
const calRoot=$(':scope>div',tracks.calendar);if(calRoot){calRoot.classList.add('calHome');[...calRoot.children].filter(x=>x.tagName==='DIV').forEach((x,i)=>x.classList.add('calSection','cal'+i))}
for(const k of ['pnl_cal','arch'])for(const e of $$(':scope > details',tracks[k]))e.classList.add('extraDetail');
for(const table of $$('#rec-pnl-cal-container table')){
 if(!table.parentElement.style.overflowX){const w=create('div','tableScroll');table.before(w);w.append(table)}
 const pane=table.parentElement;
 pane.tabIndex=0;
 pane.setAttribute('role','region');
 pane.setAttribute('aria-label',(t(pane.previousElementSibling).slice(0,42)||'손익 자료')+' 표 · 좌우 이동');
}
const pk=$('section.pk',tracks.pink),pkTop=$('#pink-top-panel');
if(pk&&pkTop){
 const header=$('.pk-head',pk),note=$('.pk-note',pk);if(header&&note)header.after(note);
 const list=$('.pk-grid',pk);if(list){if($('#live-pink'))list.before($('#live-pink'));list.before(pkTop)}
}

/* 반복되는 메뉴는 제목에서 펼쳐 원하는 전략으로 이동한다. */
const chooseTrack=btn('chooseTrack','전략 바꾸기',icon('down',18));
const nameGroup=create('div','nameGroup');
chooseTrack.setAttribute('aria-expanded','false');stratNav.id='strategy-options';chooseTrack.setAttribute('aria-controls',stratNav.id);
nameGroup.append($('h1',headingText),chooseTrack);
headingText.prepend(nameGroup);
const optionsMode=on=>{chooseTrack.setAttribute('aria-expanded',String(on));workarea.classList.toggle('showOptions',on)};
chooseTrack.onclick=()=>optionsMode(!workarea.classList.contains('showOptions'));
nameGroup.onclick=event=>{if(event.target.closest('h1')&&!chooseTrack.hidden)chooseTrack.click()};
document.addEventListener('keydown',e=>{if(e.key==='Escape'){optionsMode(false);capShow(false)}});
for(const b of $$('.stratNav button')){
 const blurb=create('span','choiceHint');blurb.textContent=subtitles[b.dataset.route];b.append(blurb);
}
for(const e of $$('.tmf-filter-btn,.tmf-hero-title,.tmf-stat-badge,.tmf-dir-badge,.tmf-vol-pill,.tmf-cnt-pill,.disc-tab,.badge,.cat-title,.pb-filter-btn,.rec-strategy-banner>div,.pb-card .rec-score-badge,.stat-label,.day-title,.hist-badge,.metric-label,.impact-badge,.metric-desc,.live-quote-link,.risk-icon-pill,.tab-btn,.pk-watch summary span,.extraDetail>summary,.histPanel>div,.calSection>span,.cal2>div:first-child>div,.cal3>div>div,.cal4 button,.vCalc>div:first-child>div>div,.vCalc>div:last-child>div>div,.section-title')) cleanLead(e);
const watch=$('#pink-top-panel');if(watch)watch.classList.add('vWatch');
for(const el of $$('.tmf-table-scroll')){el.tabIndex=0;el.setAttribute('role','region');el.setAttribute('aria-label',t($('.tmf-sector-name',el.closest('.tmf-card')))+' 종목 목록')}
for(const el of $$('.tmf-sector-stars,.tmf-stock-stars,.tmf-star-rank')){
 let stars=t(el).match(/⭐/g)?.length||0;if(!stars)continue;
 const head=[...el.childNodes].find(n=>n.nodeType===3&&n.textContent.includes('⭐'));if(!head)continue;
 const v=create('span','flowStars','★'.repeat(stars));
 v.setAttribute('aria-label',stars+'스타');el.title=t(el);cleanLead(el);el.prepend(v)
}
const calPanels=$$('.evcal-panel',calRoot),calOpts=$$('.evcal-mbtn',calRoot);
function decorateCal(){
 for(const opt of calOpts){const current=calPanels.some(p=>p.dataset.ym===opt.dataset.ym&&p.style.display!=='none');opt.setAttribute('aria-pressed',String(current))}
}
for(const panel of calPanels){
 const items=$$(':scope>div>div:nth-child(2)>div',panel);
 const dayList=create('div','agenda'),counters=[];
 for(const cell of items){
  const day=t($('span',cell));
  const notes=$$('[title]',cell);if(!notes.length)continue;
  const group=create('div','agendaDay');
  const ts=create('time','',esc(panel.dataset.ym.slice(-2)+'월 '+day+'일'));ts.dateTime=panel.dataset.ym+'-'+String(day).padStart(2,'0');group.append(ts);
  const listings=create('div','dayRecords');group.append(listings);
  for(const note of notes){
   const line=create('div','agendaItem');
   const heading=create('b','',esc(t(note)));cleanLead(heading);line.append(heading);
   if(note.title&&note.title!==t(heading))line.append(create('p','',esc(note.title)));
   listings.append(line);counters.push(note);
   note.tabIndex=0;note.setAttribute('role','button');note.setAttribute('aria-label',day+'일 '+note.title);note.onclick=()=>{dayList.closest('details').open=true;jump(line,'center');highlight(line)};
   note.onkeydown=e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();note.click()}};
  }
  dayList.append(group);
 }
 if(counters.length){
  panel.append(dayList);
  const days=makeFold([dayList],'날짜별 상세 일정 '+counters.length+'건','calendar','agendaBox');if(days&&matchMedia('(max-width:700px)').matches)days.open=true;
 }
}
const oldBurn=window.filterBurnRadar;
const markBurn=type=>{for(const b of $$('.cal4 button[id^="btn-burn-"]')){const on=b.id.endsWith(type);b.classList.toggle('activeCal',on);b.setAttribute('aria-pressed',String(on))}};
window.filterBurnRadar=type=>{oldBurn(type);markBurn(type)};
markBurn($$('.burn-radar-row').some(el=>el.style.display==='none')?'golden':'all');
const oldCal=window.switchEvCalMonth;
window.switchEvCalMonth=(ym,b)=>{oldCal(ym,b);decorateCal()};
decorateCal();
const calFirst=$('.cal0',calRoot);if(calFirst){const f=makeFold([calFirst],'일정 기준과 동기화 시각','info','calNotes');calRoot.append(f)}
for(const [selector,caption] of [['.cal3','주요 만기일과 경제 일정'],['.cal4','자사주 소각 일정과 모의 검증'],['.cal5','글로벌 박람회와 학회']]){
 const target=$(selector,calRoot);if(target){const fold=makeFold([target],caption,'calendar','extraCal');if(selector==='.cal3')fold.open=true}
}
for(const e of $$('.pb-card')){
 const content=$('.rec-desc-box',e);if(content)makeFold([content],'체크 포인트와 실전 공식','book','playDetail')
}
for(const e of $$('.histPanel table,.extraDetail table,.macroBox table,.calHome table,.guideBox table'))if(!e.parentElement.classList.contains('tableScroll')&&!e.parentElement.style.overflowX){const wrap=create('div','tableScroll');e.before(wrap);wrap.append(e)}
for(const e of $$('.tableScroll')){e.tabIndex=0;e.setAttribute('role','region');e.setAttribute('aria-label','가로로 이동해 전체 표 보기')}
for(const n of $$('.stat-value,.tmf-td-change')){
 if(t(n).startsWith('+'))n.classList.add('rise');if(t(n).startsWith('-'))n.classList.add('fall');
}
const splitThemeLines=()=>{
 const el=$('#tb-detail');
 if(!el)return;
 for(const entry of $$('li',el)){
   const match=t(entry).match(/^(.*?)\s+([+-]?[\d.]+%)$/);
   if(!match)continue;
   const val=match[2];entry.replaceChildren(create('span','',esc(match[1])+' '),create('strong',side(parseFloat(val)),esc(val)));
 }
};
const showTheme=window.tbShow;window.tbShow=i=>{showTheme(i);splitThemeLines()};splitThemeLines();
const labelUpdate=()=>{
 const current=t($('#live-status')),date=current.match(/\d\d\/\d\d\s+\d\d:\d\d/);
 const problem=/지연|누락|연결 확인/.test(current);
 $('.miniStatus',ts).textContent=date?date[0]+(problem?' · 갱신 확인':' 기준'):(problem?'연결 확인 필요':timeLabel);
 timings.classList.toggle('warn',problem)
};
new MutationObserver(labelUpdate).observe($('#live-status'),{childList:true,characterData:true,subtree:true});labelUpdate();

/* 조회와 계산 규칙은 그대로 두고, 긴 설명을 항목별로 묶는다. */
for(const n of $$('.cal1>div:first-child>div>span:first-child,.cal2>div:first-child>div>span,.cal2>div:first-child>div>div,.guide-accordion-body>div:first-child,.guide-accordion .cat-header-right span:first-child,.metric-desc-title,.macro-accordion>summary>span:first-child,.section-title>span,.formulaFilters>span,.section-title+div,.risk-icon-pill,.extraDetail>summary,.rec-strategy-banner>b,.track-summary-grid>div .stat-label,.pb-card .rec-desc-box>div,.histPanel>span,.tmf-crown-badge,.disclosure-card .card-details'))cleanLead(n);
function detailFor(node,text,extra=''){if(node)return makeFold([node],text,'info','softFold '+extra)}
const howFlow=$('.tmf-hero-left',tracks.flow);
if(howFlow){
 const right=$('.tmf-hero-right',tracks.flow);const heart=$('.tmf-hero-box',tracks.flow);heart.prepend(right);detailFor(howFlow,'집계 기준','flowSource')
}
const discIntro=$('.section-title',tracks.disclosure);
if(discIntro){
 const adjacent=discIntro.nextElementSibling;
 if(adjacent&&!adjacent.classList.contains('disclosure-nav'))makeFold([discIntro,adjacent],'공시 분류와 선별 기준','info','softFold');
}
const glossary=$(':scope>details',tracks.playbook);
if(glossary){
 glossary.classList.add('extraDetail','glossary');
 cleanLead($('summary>span',glossary))
}
const accessFormula=$('.rec-strategy-banner',tracks.playbook);
detailFor(accessFormula,'매매공식 활용법');
for(const key of ['history','swing_history']){
 const view=tracks[key],intro=$('.rec-strategy-banner',view);
 const metricRow=$(':scope>div:has(>span[title*="Profit Factor"])',view);
 if(metricRow){
  metricRow.classList.add('riskMetricRow');
  for(const n of $$(':scope>span',metricRow)){if(t(n)==='|')n.classList.add('old-deco');else cleanLead(n)}
 }
 if(intro){
  const f=detailFor(intro,'성과 집계 기준과 유의 사항');
  if(metricRow)metricRow.after(f)
 }
}
const calendarGuide=$('.cal2>:first-child>div:first-child>div',calRoot);
if(calendarGuide)detailFor(calendarGuide,'일정 기호 안내','calKey');
const dailyRiskDesc=$('.cal1>div:nth-child(2)',calRoot);
if(dailyRiskDesc)detailFor(dailyRiskDesc,'야간 위험 판단 근거','calKey');
const guideIntro=$('.guide-accordion-body>div:first-child',guide);
if(guideIntro)detailFor(guideIntro,'시간대별 가이드 사용법');
const guideAreas=$('#guide-box'),readGuide=create('div','guideReading');
const showGuideOrig=window.showGuide;
const guidePage=makeFold([guideAreas],'선택한 시간대 원문 보기','book','guideRaw');
guidePage.before(readGuide);
const formattedGuide=()=>{
 const draft=guideAreas.cloneNode(true);
 $$('br',draft).forEach(br=>br.replaceWith('\n'));
 const raw=t(draft);
 const plain=s=>s.replace(/[\p{Extended_Pictographic}\p{Regional_Indicator}\u200d\ufe0f\uFE0E]/gu,'').replace(/\[[■□▉█░▒▓\/\\\s]+\]/g,'').replace(/^[•∙▪\s]+/u,'').replace(/\s+/g,' ').trim();
 let block=null,heading=true;
 const newArea=(title)=>{
  block=create('section','guideSection');readGuide.append(block);
  if(title)block.append(create('h3','',esc(title)))
 };
 readGuide.replaceChildren();
 for(const item of raw.split(/\n/)){
   const text=item.trim();if(!text||/^[\s─━═=_-]+$/.test(text))continue;
   const line=plain(text);if(!line)continue;
   if(heading){newArea(line.replace(/^\[(.+?)\]/,'$1'));heading=false;continue}
   if(!/^[•∙-]/.test(text)&&!line.includes(':')&&line.length<=46){newArea(line.replace(/^\[(.+?)\]$/,'$1'));continue}
   if(!block)newArea('');
   const segments=line.split(/\s+\|\s+(?=[^:\[\]|]{1,16}:\s)/);
   for(const value of segments){
    const match=value.match(/^([^:]{1,21}?)\s*:\s+(.+)$/);
    if(match){
     const entry=create('div','guidePoint');
     entry.append(create('b','',esc(match[1])),create('span','',esc(match[2])));
     block.append(entry)
    }else block.append(create('p','',esc(value)))
   }
 }
};
window.showGuide=(key,b)=>{showGuideOrig(key,b);formattedGuide();guidePage.open=false};
formattedGuide();
const guideHeader=$('.cat-header-left',guide),guideDate=$('.cat-header-right',guide);
if(guideHeader){const sub=$('.cat-sub',guideHeader);if(sub&&guideIntro)guideIntro.prepend(sub)}
const riskDesc=$('.risk-desc-text',risk);if(riskDesc)detailFor(riskDesc,'점수 해석과 적용 기준','riskDetail');
const whyMacro=$('.section-title',macro);
if(whyMacro){
 const next=whyMacro.nextElementSibling;if(next&&!next.className)detailFor(next,'추천 레이더 기준');
}
const h2=$('.tb-wrap',tracks.theme),bubble=$('svg',h2),detail=$('#tb-detail',h2);
if(h2&&themes.length){
 const modes=create('div','themeModes');
 const circles=btn('','버블 차트 보기',icon('grid',15)+'버블'),list=btn('','테마 목록으로 보기',icon('rows',15)+'목록');
 modes.append(circles,list);bubble.before(modes);
 const table=create('div','themeRows'),items=[];
 table.setAttribute('aria-label',themes.length+'개 테마 등락률');table.tabIndex=0;
 for(const item of themes){
  const row=btn('themePick',item.name+' '+sign(item.v)+' 보기','<span>'+esc(item.name)+'</span><b class="'+side(item.v)+'">'+esc(sign(item.v))+'</b>'+icon('right',15));
  row.addEventListener('click',()=>{window.tbShow(item.i);if(innerWidth<=820)jump(detail,'nearest')});
  table.append(row);items.push(row);
 }
 bubble.after(table);
 const act=now=>{table.hidden=!now;bubble.style.display=now?'none':'';circles.setAttribute('aria-pressed',String(!now));list.setAttribute('aria-pressed',String(now))};
 circles.onclick=()=>act(false);list.onclick=()=>act(true);
 const selection=i=>items.forEach((el,j)=>el.setAttribute('aria-pressed',String(themes[j].i===i)));
 const oldView=window.tbShow;
 window.tbShow=i=>{oldView(i);selection(i)};
 selection(0);act(false);
}

const extraMarket=()=>{
 const fold=$('#live-market .lv-fold');
 if(fold){const s=$('summary',fold);if(s){s.setAttribute('aria-label','글로벌 지표와 수급 접기');s.title='글로벌 지표와 수급 접기'}}
};
extraMarket();new MutationObserver(extraMarket).observe(liveMarket,{childList:true});

const tpForm=$('#tp-real-form');const tpAction=$('.tp-realbar>.tp-realbtn');
if(tpForm&&tpAction){
 tpAction.setAttribute('aria-expanded','false');tpAction.setAttribute('aria-controls','tp-real-form');
 const ask=window.tpRealAsk;
 window.tpRealAsk=()=>{
  const open=getComputedStyle(tpForm).display==='none';
  tpAction.setAttribute('aria-expanded',String(open));
  if(open){ask();jump(tpForm,'nearest')}else tpForm.style.display='none'
 };
}
for(const e of $$('.indexGuide')){
 const pill=$('b',e);
 if(pill){const state=t(pill);if(state.includes('쉼')||state.includes('쉬는')||state.includes('중단')||state.includes('미달'))e.classList.add('isPause')}
}
const dollar=$('.recap .explainOrder>summary');if(dollar){dollar.title='후보 순서 안내';dollar.setAttribute('aria-label','후보 순서 안내')}
const topBefore=$('.pageHeading .timings summary');if(topBefore)topBefore.title='정기판과 시황의 기준 시각 확인';
for(const b of $$('.nav-big-btn, .mob-tab-btn'))b.setAttribute('aria-label',names[b.dataset.track]+' 열기');
for(const val of $$('#rec-breakout-container .t-label')){
 const m=t(val).match(/^([^(]+)(\(.*\))$/);if(m){val.replaceChildren(create('span','tpLabelName',esc(m[1])),create('span','tpLabelMeta',esc(m[2])))}
}
const charTitles=$$('.rec-details-summary .detailTitle');
for(const title of charTitles){
 const card=title.closest('details');if(!card)continue;
 card.addEventListener('toggle',()=>{title.textContent=card.open?'상세 분석 접기':'상세 분석 펼치기'})
}

document.addEventListener('click',e=>{
 const s=e.target.closest('details>summary');
 if(!s||!e.isTrusted||s.closest('.timings'))return;
 requestAnimationFrame(()=>{
  const fold=s.parentElement;
  if(!fold.open)return;
  const r=fold.getBoundingClientRect(),visibleBottom=innerHeight-(innerWidth<=960?84:24),available=visibleBottom-parseFloat(getComputedStyle(origHeader).height)-16;
  if(r.bottom<=visibleBottom)return;
  if(r.height>=available||visibleBottom-r.top<150)jump(s,'start');
  else jump(fold,'nearest')
 })
});

/* 분홍봉은 현재 종가 순위에 합산되지 않는다. 같은 날짜의 공개 기록만 종목코드로 맞춘다. */
const compareDate=today.dataset.today||'';
const pinkStamp=t($('.pk-head time',pk)).match(/\d{4}\.\d{2}\.\d{2}/)?.[0]?.replaceAll('.','-')||'';
const previewNow=t($('.pk-stage strong',pk)).includes('미리보기');
const prettyDay=s=>s?s.slice(5).replace('-','/'):'자료 없음';
const sharedIcon='<svg class="vi" width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true"><circle cx="8.5" cy="12" r="6.6"/><circle cx="15.5" cy="12" r="6.6"/></svg>';
const archive=JSON.parse($('#dashboard-comparisons').textContent);
const sameDay=!!pinkStamp&&pinkStamp===compareDate&&!previewNow;
const selectedPink=$$('.pk-main>.pk-stock:not(.pk-out)',pk);
const pinkCode=n=>$('.pk-name a',n)?.href.match(/stock\/([^/]+)/)?.[1]||t($('.pk-id',n)).split(/\s/).at(-1);
const matchNow=sameDay?selectedPink.filter(n=>seen.has(pinkCode(n))):[];
const candidateCaption=sameDay?'통과 '+selectedPink.length+' · 종가와 공통 '+matchNow.length:
 (pinkStamp?prettyDay(pinkStamp)+(previewNow?' 미리보기':' 이전 기록'):'당일 자료 미확인');
const compareTrigger=btn('pinkBrief','분홍봉과 종가 후보 대조',icon('pink',16)+'<b>분홍봉 V5</b><span class="crossTiny">'+esc(candidateCaption)+'</span><strong>종가와 대조 '+icon('right',14)+'</strong>');
if(cols[0])cols[0].after(compareTrigger);
const crossLayer=create('dialog','crossLayer');
crossLayer.setAttribute('aria-labelledby','crossCaption');
const closeCross=btn('v-square closeCross','대조 창 닫기',icon('cross',20));
const crossHeader=create('div','crossHeader','<div><h2 id="crossCaption">분홍봉과 종가 후보</h2><p>종가 순위는 AI 종가와 내 조건식으로 정합니다.</p></div>');
crossHeader.append(closeCross);
const crossBody=create('div','crossBody'),crossFooter=create('div','crossFooter');
crossLayer.append(crossHeader,crossBody,crossFooter);
const recentTitle=create('div','crossRecent','<b>'+esc(prettyDay(compareDate))+' 종가 후보</b><span>AI 종가 '+$$('.rec-card[data-code]',tracks.closing).length+'개 · 내 조건식 '+$$('.rec-card[data-code]',tracks.condition).length+'개</span>');
crossBody.append(recentTitle);
const crossNotice=create('div','crossNotice');
if(sameDay){
 crossNotice.textContent='분홍봉 정기 신호 '+selectedPink.length+'개 중 '+matchNow.length+'개가 같은 날 종가 후보에도 잡혔습니다.';
 const nameRows=create('div','crossNow');
 for(const n of selectedPink){
  const id=pinkCode(n),tag=t($('.pk-name b',n));
  const sources= ['closing','condition'].filter(key=>$$('.rec-card[data-code]',tracks[key]).some(item=>item.dataset.code===id));
  const label=sources.length?(1+sources.length)+'중 컨펌 · 분홍봉 + '+sources.map(s=>s==='closing'?'AI 종가':'내 조건식').join(' + '):'분홍봉 단독';
  const b=btn('todayMatch','분홍봉 근거 보기','<b>'+esc(t($('.pk-name a',n)))+'</b><span>'+esc(tag)+'</span><span>'+esc(label)+'</span>');
  b.onclick=()=>{crossLayer.close();go('pink');jump(n,'center');highlight(n)};nameRows.append(b)
 }
 crossNotice.append(nameRows)
}else{
 crossNotice.textContent=previewNow&&pinkStamp?'분홍봉은 '+prettyDay(pinkStamp)+' 장 마감 후 미리보기입니다.':'해당일의 분홍봉 정기 자료가 확인되지 않아 당일 비교를 보류했습니다.'
}
crossBody.append(crossNotice);
const dayPicker=create('select','compareDay');
dayPicker.setAttribute('aria-label','과거 대조 날짜');
for(const entry of archive)dayPicker.add(new Option(entry.date.replaceAll('-','.'),entry.date));
function showComparison(example){
 if(!example)return;
 $('.crossExample',crossBody)?.remove();
 dayPicker.value=example.date;
 const picks=example.rows.filter(r=>r.pass===true),rejected=example.rows.filter(r=>r.pass===false),others=example.rows.filter(r=>r.pass===null);
 const overlap=picks.filter(r=>r.cond!=null||r.ai!=null);
 const block=create('section','crossExample');
 const head=create('div','crossHead','<div><h3>분홍봉과 함께 잡힌 종목</h3><p>'+esc(example.date.replaceAll('-','.'))+' · 분홍봉 '+esc(example.time)+' 정기 기록</p></div>');
 if(archive.length>1)head.append(dayPicker);else head.append(create('span','','과거 대조'));
 const tally=create('div','crossCounts','<div><span>분홍봉 검색</span><b>'+(picks.length+rejected.length)+'개</b></div><div><span>V5 통과</span><b>'+picks.length+'개</b></div><div><span>종가 후보와 겹침</span><b>'+overlap.length+'개</b></div>');
 const value=n=>n==null?'—':esc(n)+'점';
 const tableFor=(rows,displayReason)=>{
  const tab=create('table','crossTable','<thead><tr><th scope="col">종목명</th><th scope="col">분홍봉 V5</th><th scope="col">종가 기록</th><th scope="col">내 조건식</th></tr></thead>');
  const body=create('tbody');tab.append(body);
  for(const row of rows){
   const sources=Number(row.pass!==null)+Number(row.cond!=null||row.double===true)+Number(row.ai!=null||row.double===true);
   const note=sources>1?'<span class="recordPair">'+sharedIcon+sources+'중 컨펌</span>':'';
   const ai=row.ai==null&&row.double===true?'포착':value(row.ai);
   const tr=create('tr','dataTr','<th scope="row">'+esc(row.name)+note+'</th><td>'+value(row.pink)+'</td><td>'+ai+'</td><td>'+value(row.cond)+'</td>');tr.dataset.matchId=row.code;body.append(tr);
   if(displayReason&&row.why){tr.classList.add('hasWhy');body.append(create('tr','whyTr','<td colspan="4">제외 사유　'+esc(row.why)+'</td>'))}
  }
  return tab
 };
 block.append(head,tally);
 if(picks.length)block.append(tableFor(picks,false));
 block.append(create('p','crossExplain','분홍봉·AI 종가·내 조건식 중 함께 잡힌 명단 수입니다. 세 곳이면 3중 컨펌입니다. 분홍봉에 추가 점수는 없습니다.'));
 if(example.rows.some(r=>r.double&&r.ai==null)){
  block.append(create('details','pairRules timeSources','<summary>종가 점수 대신 포착으로 표시된 이유'+icon('down',16)+'</summary><p>내 조건식 저장 당시 AI 종가에도 있던 종목입니다. 따로 저장한 AI 종가 명단에는 점수가 남지 않아 포착으로 표시했습니다. 두 명단의 저장 시각은 다를 수 있습니다.</p>'));
 }
 for(const [label,rows,reason] of [['분홍봉 제외 사유',rejected,true],['분홍봉에 없던 종가·조건식 종목',others,false]]){
  if(!rows.length)continue;
  const d=create('details','crossList','<summary>'+label+' '+rows.length+'개'+icon('down',16)+'</summary>');d.append(tableFor(rows,reason));block.append(d)
 }
 crossBody.append(block)
}
dayPicker.addEventListener('change',()=>{
 showComparison(archive.find(x=>x.date===dayPicker.value));
 dayPicker.focus({preventScroll:true})
});
showComparison(archive[0]);

/* 정기 신호 원본 목록은 종목코드가 없어 날짜, 이름과 점수가 하나로 일치할 때만 연결한다. */
if(archive[0]){
 for(const day of $$('.pk-history li',tracks.pink)){
  const entry=archive.find(x=>x.date===t($('time',day)));
  if(!entry)continue;
  for(const row of $$(':scope>div',day)){
   const label=$(':scope>span',row),value=t(label);
   const hits=entry.rows.filter(r=>r.pass===true&&r.name+' · '+r.pink+'점'===value);
   if(hits.length!==1)continue;
   const record=hits[0]; if(record.cond==null&&record.ai==null)continue;
   const text=record.double||record.ai!=null&&record.cond!=null?'AI 종가 · 내 조건식':record.cond!=null?'내 조건식':'AI 종가';
   const anchor=btn('pastHint',entry.date+' '+record.name+'과 같은 날 포착된 전략 보기',sharedIcon+esc(text)+icon('right',13));
   anchor.setAttribute('aria-haspopup','dialog');
   anchor.onclick=()=>{
     showComparison(entry);openCross();
     const tr=$$('.crossExample .dataTr',crossBody).find(r=>r.dataset.matchId===record.code);
     if(tr){
       tr.classList.add('hotMatch');jump(tr,'center');
       crossLayer.addEventListener('close',()=>tr.classList.remove('hotMatch'),{once:true});
     }
   };
   label.append(anchor);
  }
 }
}

const returnPink=btn('openPink','분홍봉 화면 열기','분홍봉 상세'+icon('right',15));returnPink.onclick=()=>{crossLayer.close();go('pink')};
const returnRank=btn('openRank','종가 순위로 돌아가기','종가 순위 보기');
returnRank.onclick=()=>{crossLayer.close();go('home');jump(today,'start')};
crossFooter.append(returnRank,returnPink);main.append(crossLayer);
function openCross(){if(!crossLayer.open){crossLayer.showModal();crossBody.scrollTop=0}}
compareTrigger.onclick=openCross;closeCross.onclick=()=>crossLayer.close();
crossLayer.addEventListener('click',e=>{if(e.target===crossLayer){const r=crossLayer.getBoundingClientRect();if(e.clientX<r.left||e.clientX>r.right||e.clientY<r.top||e.clientY>r.bottom)crossLayer.close()}});
const crossBtn=addQuick('종가와 대조','closing',openCross,headingControls);
headingControls.prepend(crossBtn);

/* 더블컨펌 표시는 보존하고, 같은 날짜에 표시된 전략끼리만 연결한다. */
const sourceLabels={closing:'AI 종가',condition:'내 조건식',swing:'AI 스윙',breakout:'돌파·눌림',pink:'분홍봉 V5'};

const stockSets=new Map();
function saveSignal(id,name,key,node,label){
 if(!id||!name)return;
 if(!stockSets.has(id))stockSets.set(id,{id,name,items:[]});
 stockSets.get(id).items.push({key,node,label});
}
for(const key of ['closing','condition','swing','breakout']){
 for(const c of $$('.rec-card[data-code]',tracks[key])){
   const a=$('.rec-stock-title>a',c),name=a?.firstChild?.textContent.trim()||t(a).replace(c.dataset.code,'').trim();
   saveSignal(c.dataset.code,name,key,c,t($('.numScore',c))||t($('.rec-score-badge',c)).match(/\d+점/)?.[0]||'');
 }
}
if(sameDay)for(const c of selectedPink)saveSignal(pinkCode(c),t($('.pk-name a',c)),'pink',c,t($('.pk-name b',c)));
const overlapStocks=[...stockSets.values()].filter(r=>new Set(r.items.map(u=>u.key)).size>1);
const paired=create('dialog','crossLayer pairedLayer');
paired.setAttribute('aria-labelledby','pairTitle');
const pairClose=btn('v-square pairClose','동시 포착 닫기',icon('cross',19));
const pairHead=create('div','crossHeader','<div><h2 id="pairTitle">함께 포착된 종목</h2><p>'+esc(prettyDay(compareDate))+' 정기판 · 같은 종목코드 기준</p></div>');
pairHead.append(pairClose);
const pairBody=create('div','crossBody pairing');
paired.append(pairHead,pairBody);main.append(paired);
pairClose.onclick=()=>paired.close();
paired.addEventListener('click',e=>{if(e.target===paired){const r=paired.getBoundingClientRect();if(e.clientX<r.left||e.clientX>r.right||e.clientY<r.top||e.clientY>r.bottom)paired.close()}});
const chooseSignal=entry=>{
 paired.close();
 if(entry.key!=='pink')$('.mfilter-btn',marcap)?.click();
 go(entry.key);
 if(compact&&entry.key!=='pink'&&!entry.node.classList.contains('unroll'))$('.cardOpen',entry.node)?.click();
 jump(entry.node,'start');highlight(entry.node);
};
function showPairs(wanted=''){
 pairBody.replaceChildren();
 for(const p of overlapStocks){
  if(wanted&&wanted!==p.id)continue;
  const signal=key=>p.items.find(r=>r.key===key);
  const cond=signal('condition'),ai=signal('closing'),swing=signal('swing'),pink=signal('pink'),breakout=signal('breakout');
  const tags=p.items.map(r=>$$('.rec-tag',r.node).map(t).join(' ')).join(' ');
  const plus=/종가더블컨펌|스윙더블컨펌/.test(tags);
 const title=new Set(p.items.map(r=>r.key)).size+'중 컨펌';
  const line=create('section','pairCard','<div class="pairStock"><h3>'+esc(p.name)+'</h3><small>'+esc(p.id)+'</small><span>'+esc(title)+'</span></div>');
  for(const entry of p.items){
   const button=btn('pairChoice',p.name+' '+sourceLabels[entry.key]+' 카드 보기','<span>'+esc(sourceLabels[entry.key])+'</span><b>'+esc(entry.label||'점수 미표시')+'</b>'+icon('right',16));
   button.dataset.trackname=entry.key;button.onclick=()=>chooseSignal(entry);line.append(button)
  }
  const notes=[];
  if(plus&&cond)notes.push('내 조건식에 '+(tags.includes('종가더블컨펌')?'AI 종가':'AI 스윙')+' 동시 포착으로 4점을 한 번 더합니다.');
  if(cond&&breakout&&!plus&&!ai&&!swing)notes.push('돌파·눌림과 겹치면 표시만 붙습니다. 종가 순위에는 내 조건식 '+(cond.label||'점수')+'을 사용합니다.');
  if(ai&&cond)notes.push('종가 순위에는 두 점수 중 높은 쪽을 씁니다.');
  if(pink)notes.push('분홍봉 통과는 같은 날의 별도 신호입니다. 종가 점수에 더하지 않습니다.');
  if(!notes.length)notes.push('전략별 점수는 해당 카드에서 따로 확인할 수 있습니다.');
  for(const note of notes)line.append(create('p','pairNote',esc(note)));
  pairBody.append(line);
 }
 const rule=create('details','pairRules','<summary>어떤 경우에 4점이 붙나요?'+icon('down',16)+'</summary><dl><div><dt>내 조건식과 AI 종가 또는 스윙</dt><dd>조건식에 한 번만 +4점</dd></div><div><dt>내 조건식과 돌파·눌림</dt><dd>표시만</dd></div><div><dt>분홍봉과 같은 날 포착</dt><dd>가점 없음</dd></div></dl><p>가점 계산 뒤에 점수 상한과 제외 조건을 적용합니다.</p>');
 const past=btn('openPast','분홍봉 과거 대조 보기','분홍봉과 종가 대조'+icon('right',16));
 past.onclick=()=>{paired.close();openCross()};
 pairBody.append(rule,past);
 if(!paired.open)paired.showModal();pairBody.scrollTop=0;
}
for(const p of overlapStocks){
 const flags=new Set(p.items.map(i=>i.key));
 for(const entry of p.items){
  const others=[...flags].filter(k=>k!==entry.key);
  const phrases=others.map(k=>k==='pink'?'분홍봉 통과':sourceLabels[k]+' 동시 포착');
  const caption=phrases[0]+(others.length>1?(others.includes('pink')&&others[0]!=='pink'?' · 분홍봉 통과':' 외 '+(others.length-1)):'');
  const selector=entry.key==='pink'?'.pk-name h3':'.rec-stock-title';
  const where=$(selector,entry.node);if(!where)continue;
  const b=btn('pairedHint'+(others[0]==='pink'?' fromPink':''),p.name+' · '+phrases.join(', ')+' 보기',sharedIcon+esc(caption)+icon('right',13));
  b.onclick=()=>showPairs(p.id);b.setAttribute('aria-haspopup','dialog');
  const meta=$('.stockMeta',where);
  if(meta)meta.before(b);else where.append(b);
 }
}
if(overlapStocks.length){
 const pairLink=btn('pairLink','여러 전략에 함께 포착된 종목 '+overlapStocks.length+'개 보기','동시 포착 '+overlapStocks.length+icon('right',14));
 pairLink.setAttribute('aria-haspopup','dialog');pairLink.onclick=()=>showPairs();
 const stamp=$('small',decorNav);if(stamp)stamp.append(pairLink);else decorNav.append(pairLink);
}

for(const stem of $$('.rec-card[data-code] .rec-desc-text')){
 if(stem.childElementCount)continue;
 const text=t(stem);let level=0,point=0;
 const bullets=[];
 for(let i=0;i<text.length;i++){
  if(text[i]==='(')level++;
  if(text[i]===')')level=Math.max(0,level-1);
  if(level===0&&text[i]==='·'&&/\s/.test(text[i-1])&&/\s/.test(text[i+1])){bullets.push(text.slice(point,i).trim());point=i+1}
 }
 bullets.push(text.slice(point).trim());
 if(bullets.length<2)continue;
 const lines=create('ul','analysisLines');
 bullets.filter(Boolean).forEach(v=>{
  const line=create('li','');
  const fragment=v.split(/([\p{Extended_Pictographic}\uFE0F\u200D]+)/gu);
  for(const item of fragment){
   if(!item)continue;
   if(/[\p{Extended_Pictographic}\uFE0F\u200D]/u.test(item)){const dec=create('span','old-deco');dec.textContent=item;line.append(dec)}
   else line.append(document.createTextNode(item))
  }
  lines.append(line)
 });
 stem.replaceChildren(lines)
}
for(const v of $$('.rec-card .sr-badge,.tmf-crown-badge'))cleanLead(v);
function orderLines(node){
 if($('.cashLine',node))return;
 const bits=[...node.childNodes];if(!bits.length)return;
 const box=create('div','cashLine');node.append(box);
 let host=box;
 for(const bit of bits){
   if(bit.nodeType!==3){host.append(bit);continue}
   const groups=bit.textContent.split(/(\s+\|\s+|\s+\/\s+)/);
   for(const value of groups){
    if(value.trim()==='|'||value.trim()==='/'){host=create('div','cashLine');node.append(host)}
    else if(value)host.append(document.createTextNode(value))
   }
 }
 cleanLead(box)
}
for(const n of $$('.rec-kelly-order-box')){
 orderLines(n);new MutationObserver(()=>orderLines(n)).observe(n,{childList:true})
}
const baseSwitch=window.switchRecTrack;

function highlight(el){if(!el)return;el.classList.add('vPicked');setTimeout(()=>el.classList.remove('vPicked'),2000)}
function go(key,scroll=true,quiet=false){
 if(!Object.hasOwn(names,key))key='home';
 page=key;
 capShow(false);drawer(false);origHeader.classList.remove('showLinks');mobileQuick.setAttribute('aria-expanded','false');
 const onHome=page==='home',admin=page==='macro'||page==='guide';
 main.dataset.view=page;
 dashboard.hidden=!onHome;workarea.hidden=onHome;
 utilities.hidden=!admin;macroBox.hidden=page!=='macro';guideBox.hidden=page!=='guide';
 if(key==='macro')macro.open=true;
 if(key==='guide')guide.open=true;
 if(onHome){today.classList.remove('tp-collapsed')}
 baseSwitch(key,null,false);
 for(const [k,node] of Object.entries(tracks)){
   node.hidden=k!==key;node.style.display=k===key?'block':'none'
 }
 trackHolder.hidden=admin||onHome;
 optionsMode(false);stratNav.hidden=!['pink',...mainStocks].includes(page);chooseTrack.hidden=stratNav.hidden;
 worktitle.classList.toggle('isTrack',!stratNav.hidden);
 marcap.hidden=!mainStocks.includes(page);
 crossBtn.hidden=page!=='pink';
 jumpCalc.hidden=!mainStocks.includes(page);
 $('.headText h1',worktitle).textContent=names[page];$('.headText p',worktitle).textContent=subtitles[page]||'';
 for(const n of [...$$('[data-route]'),...$$('button[data-track]')]){
   const on=(n.dataset.route||n.dataset.track)===key;
   n.classList.toggle('selected',on);
   if(on)n.setAttribute('aria-current','page');else n.removeAttribute('aria-current')
 }
 statusFilters();
 if(scroll){window.scrollTo({top:0,left:0,behavior:'instant'});document.documentElement.scrollTop=0}
 if(!quiet&&location.protocol!=='about:'){
   const url=new URL(location.href);
   url.hash=page==='home'?'':'tab-'+page;
   try{window.history.replaceState(window.history.state,'',url)}catch(_){}
 }
}
window.switchRecTrack=(track,b,scroll)=>go(track,scroll!==false,scroll===false);
let selectedCode='';
today.addEventListener('click',e=>{const c=e.target.closest('.tp-row');if(c)selectedCode=c.dataset.tpcode||''},true);
window.tpGo=key=>{
 $('.mfilter-btn',marcap)?.click();go(key);
 const c=$$('.rec-card[data-code]',tracks[key]).find(el=>el.dataset.code===selectedCode);
 if(c){if(compact&&!c.classList.contains('unroll'))$('.cardOpen',c)?.click();jump(c,'start');highlight(c)}
};
function linkedTab(){
 if(location.hash==='#tab-pink-top10')return 'pink';
 const key=location.hash.slice(5).replaceAll('-','_');
 return location.hash.startsWith('#tab-')&&Object.hasOwn(names,key)?key:null
}
window.addEventListener('hashchange',()=>{
 // 분홍봉 전용 링크는 기존 처리기가 열어 준다.
 const key=linkedTab();
 if(key==='pink')return;
 if(key||!location.hash)go(key||'home',true,true)
});
go(live.restoredTab||linkedTab()||'home',!live.restoredTab,true);
}catch(error){
 console.error('대시보드 표시 중 오류가 발생해 기본 화면을 엽니다.',error);
 routeURL.searchParams.set('view','classic');
 location.replace(routeURL.href)
}
})();
