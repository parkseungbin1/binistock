(() => {
    'use strict';
    const kst=ms=>new Date(ms+32400000).toISOString().slice(0,16);
    const when=slot=>Date.parse(slot+':00+09:00');
    function status(slot,now) {
        const current=kst(now), hm=current.slice(11), day=current.slice(0,10);
        if (hm<'07:00') return '07:00 시작';
        if (hm>='20:00' && slot===day+'T20:00') return '오늘 갱신 완료';
        if (hm>='20:08') return '마지막 갱신 누락';
        return now-when(slot)>16*60000 ? '지연' : '정상';
    }
    function valid(d,now) {
        return !!(d && d.v===1 && /^\d{4}-\d{2}-\d{2}T\d{2}:\d0$/.test(d.slot) &&
            when(d.slot)<=now+60000 && Array.isArray(d.market?.indices) && d.market.indices.length===2);
    }
    function profitText(row) {
        return row.profit===true?'DART 흑자 확인':row.profit===false?'DART 비흑자':'DART 영업이익 미확인';
    }
    if (typeof module!=='undefined' && module.exports) {
        Object.assign(module.exports,{status,valid,profitText});
        return;
    }
    const $=id=>document.getElementById(id);
    const board=$('live-board'), badge=$('live-status');
    const feed='https://raw.githubusercontent.com/parkseungbin1/binistock/binistock-live/live/latest.json';
    const money=n=>Number(n).toLocaleString('ko-KR',{maximumFractionDigits:2});
    const signed=n=>(n>0?'+':'')+Number(n).toFixed(2);
    const label=s=>s.slice(5,10).replace('-','/')+' '+s.slice(11,16);
    const target=id=>$('rec-'+id+'-container');
    $('rec-main-anchor').after(target('disclosure'));
    let current=null, busy=false, last=0, versionAt=0, failed=false;
    function add(root,tag,cls,txt) {
        const node=document.createElement(tag);
        if (cls) node.className=cls;
        if (txt!=null) node.textContent=txt;
        root.append(node);
        return node;
    }
    function link(root,code,txt,kind='total') {
        const a=add(root,'a','',txt);
        if (/^[0-9A-Z]{6}$/.test(code)) {
            a.href='https://m.stock.naver.com/domestic/stock/'+code+'/'+kind;
            a.target='_blank';
            a.rel='noopener noreferrer';
        }
        return a;
    }
    function area(id) {
        let box=$('lv-'+id);
        if (!box) {
            box=document.createElement('section');
            box.id='lv-'+id;
            box.className='lv lv-panel';
            target(id).prepend(box);
        }
        return box;
    }
    function updateStatus() {
        const note=current?status(current.slot,Date.now()):'자료 대기';
        const warn=failed || ['지연','마지막 갱신 누락'].includes(note);
        board.classList.toggle('lv-warn',warn);
        const prefix=current?label(current.slot)+' 기준 · ':'';
        const msg=failed?'연결 확인 필요':(current?.miss?.length?'일부 지연':note);
        badge.textContent=prefix+msg+' · 07~20시';
        board.classList.toggle('lv-stale',warn || !!current?.miss?.length);
    }
    function market(m) {
        const box=$('live-market');
        box.marketSnapshot=m;
        const root=document.createDocumentFragment();
        const grid=add(root,'div','lv-market');
        for (const [name,price,pct] of m.indices) {
            const cell=add(grid,'div','');
            add(cell,'span','',name);
            add(cell,'b','',price);
            add(cell,'small',pct>=0?'lv-up':'lv-down',signed(pct)+'%');
        }
        const cell=add(grid,'div','');
        add(cell,'span','','시장 안전');
        add(cell,'b','',m.health+'점');
        add(cell,'small','',m.grade);
        const detail=add(root,'details','lv-fold');
        detail.open=!!box.querySelector('details[open]');
        add(detail,'summary','','글로벌 지표와 수급'+(m.partial?' · 일부 미확인':''));
        const rows=add(detail,'div','lv-grid');
        for (const [name,price,pct] of m.globalData) {
            const row=add(rows,'div','lv-metric',name);
            add(row,'b','',price==null || price===''?'미확인':money(String(price).replaceAll(',','')));
            if (price && pct!=null) add(row,'small',pct>=0?'lv-up':'lv-down',signed(pct)+(name==='미국 10년물'?'%p':'%'));
        }
        for (const [name,,,f,i] of m.indices) {
            add(detail,'p','lv-note',name+' · 외인 '+money(f)+'억 · 기관 '+money(i)+'억');
        }
        add(detail,'p','lv-note','국내 지수는 장외·휴장 중 마지막 시세입니다. 정기판과 주문 기준은 별도입니다.');
        box.replaceChildren(root);
    }
    function ideas(q) {
        for (const [id,title] of [['closing','종가'],['swing','스윙'],['breakout','돌파·눌림'],['condition','조건식']]) {
            const rows=id==='breakout'?[...q.tracks.breakout,...q.tracks.pullback]:q.tracks[id];
            const host=area(id), root=document.createDocumentFragment();
            const line=add(root,'div','lv-line');
            add(line,'strong','',title+' 관찰 · '+rows.length+'종목');
            add(line,'span','',label(q.slot)+' · 10분 조회');
            const pause=q.pause?.[id==='condition'?'closing':id];
            if (pause) add(root,'p','lv-warn','진입 보류 · '+pause);
            if (id==='condition') {
                const late=q.hts && when(q.slot)-when(q.hts.slice(0,16).replace(' ','T'))>40*60000;
                add(root,'p',late?'lv-warn':'lv-note',q.hts?'키움 명단 '+q.hts+(late?' · 명단 갱신 지연':'')+' · 현재 시세로 재채점':'오늘의 키움 조건검색 명단 대기 중');
            }
            if (id==='swing') {
                const stamp=q.dartAt?'정기판 '+label(q.dartAt)+' 기준':'당일 조회 기준';
                add(root,'p',q.earnings?'lv-note':'lv-warn','금융감독원 OpenDART · '+stamp+' · '+(q.earnings?'실적 일정 확인':'실적 일정 미확인'));
            }
            if (q.limited && id!=='breakout') add(root,'p','lv-warn','일부 입력을 최신으로 확인하지 못했습니다. 정기판과 대조해 주세요.');
            const cards=add(root,'div','lv-cards');
            for (const r of rows) {
                const card=add(cards,'article','lv-stock');
                const name=add(card,'div','lv-name');
                link(name,r.code,r.name);
                add(name,'b','',r.score+'점'+(r.watch?' · 관찰':''));
                if (r.decision) add(card,'p',r.watch?'lv-note':'lv-pass',r.decision+(r.planScore!==r.score?' · 경합 '+r.planScore+'점':''));
                if (id==='swing') add(card,'p',r.profit===true?'lv-note':'lv-warn',profitText(r));
                const price=add(card,'div','lv-price',money(r.price)+'원');
                add(price,'span',r.chg>=0?'lv-up':'lv-down',signed(r.chg)+'%');
                if (r.sector) add(card,'small','',r.sector);
                if (r.reason) add(card,'p','lv-note',r.reason);
                if (r.news) link(card,r.code,r.news,'news');
            }
            add(root,'p','lv-note',id==='breakout'?'아래는 정기판입니다.':'현재 후보 순위입니다. 보유 종목·예산과 주문 직전 재검사는 반영하지 않습니다. 아래는 정기판입니다.');
            host.replaceChildren(root);
        }
    }
    function themes(scan) {
        window.renderLivePink(scan);
        for (const id of ['theme','flow']) {
            const root=document.createDocumentFragment();
            const line=add(root,'div','lv-line');
            add(line,'strong','','거래대금 가중 테마 TOP 10');
            add(line,'span','',scan.date.slice(5)+' '+scan.asof);
            const grid=add(root,'div','lv-grid');
            for (const [rank,name,pct] of scan.top) {
                const row=add(grid,'div','lv-metric',rank+'위 '+name);
                add(row,'b',pct>=0?'lv-up':'lv-down',signed(pct)+'%');
            }
            area(id).replaceChildren(root);
        }
    }
    function press(d) {
        const root=document.createDocumentFragment();
        const host=area('disclosure');
        const line=add(root,'div','lv-line');
        add(line,'strong','','후보·거래대금 상위 종목');
        add(line,'span','',label(d.slot)+' · 10분 조회');
        for (const kind of ['공시','뉴스']) {
            const items=d.rows.filter(x=>x[1]===kind);
            const section=add(root,'details','lv-fold');
            section.open=!!host.querySelector('[data-kind="'+kind+'"][open]');
            section.dataset.kind=kind;
            add(section,'summary','','최근 '+kind+' '+items.length+'건');
            for (const [ts,,code,name,title] of items) {
                const row=add(section,'div','lv-news');
                add(row,'small','',ts.slice(4,6)+'/'+ts.slice(6,8)+' '+ts.slice(8,10)+':'+ts.slice(10));
                link(row,code,name+' · '+title,kind==='공시'?'disclosure':'news');
            }
        }
        host.replaceChildren(root);
    }
    function show(d) {
        if (!valid(d,Date.now())) throw Error();
        if (current && current.slot>=d.slot) return;
        market(d.market);
        if (d.ideas) ideas(d.ideas);
        else for (const t of ['closing','swing','condition','breakout']) $('lv-'+t)?.remove();
        if (d.press) press(d.press);
        else $('lv-disclosure')?.remove();
        if (d.scan) themes(d.scan);
        else {
            $('live-pink').hidden=true;
            $('lv-theme')?.remove();
            $('lv-flow')?.remove();
        }
        current=d;
    }
    const storageKey='binistock:view-state';
    const selected=()=>document.body.dataset.view || document.querySelector('.top-nav-pill.active')?.dataset.track || 'closing';
    function restore() {
        try {
            const state=JSON.parse(sessionStorage.getItem(storageKey));
            sessionStorage.removeItem(storageKey);
            if (!state || Date.now()-state.at>90000 || !/^[a-z_]+$/.test(state.tab) ||
                    (!document.querySelector('[data-track="'+state.tab+'"]') && !['home','macro','guide'].includes(state.tab))) return;
            board.restoredTab=state.tab;
            switchRecTrack(state.tab,null,false);
            for (const id of state.opens) {
                const node=$(id);
                if (node?.tagName==='DETAILS') node.open=true;
            }
            requestAnimationFrame(()=>window.scrollTo(0,state.y));
        } catch (_) {}
    }
    async function read(url) {
        const ctrl=new AbortController();
        const limit=setTimeout(()=>ctrl.abort(),10000);
        try {
            const r=await fetch(url+'?t='+Math.floor(Date.now()/60000),{cache:'no-store',credentials:'omit',signal:ctrl.signal});
            if (!r.ok) throw Error();
            return await r.json();
        } finally { clearTimeout(limit); }
    }
    async function version(now) {
        if (Math.floor(now/600000)===Math.floor(versionAt/600000)) return;
        versionAt=now;
        const {build}=await read('./version.json');
        if (!Number.isSafeInteger(build) || build<=Number(board.dataset.build)) return;
        const tab=selected();
        if (document.hidden || ['arch','pnl_cal'].includes(tab) || $('cloud-modal')?.style.display==='flex' ||
                document.querySelector('dialog[open]') ||
                document.activeElement?.matches('input,textarea,select,[contenteditable="true"]')) return;
        if (sessionStorage.getItem('binistock:last-build')===String(build)) return;
        const opens=Array.from(document.querySelectorAll('details[id][open]'),n=>n.id);
        sessionStorage.setItem(storageKey,JSON.stringify({tab,opens,y:window.scrollY,at:Date.now()}));
        sessionStorage.setItem('binistock:last-build',String(build));
        window.location.reload();
    }
    async function refresh(force=false) {
        if (busy || document.hidden) return;
        const now=Date.now(), hm=kst(now).slice(11);
        updateStatus();
        const slot=Math.floor(now/600000)*600000;
        if (now-last<15000) return;
        if (!force && last && (hm<'07:00'||hm>'20:10')) return;
        const pending=failed || !current || when(current.slot)<slot;
        if (!force && last>=slot && (!pending || now-slot>480000 || now-last<115000)) return;
        if (!force && last<slot && now-slot<60000) return;
        last=now;
        busy=true;
        try {
            await Promise.all([
                read(feed).then(show).then(()=>{failed=false;}).catch(()=>{failed=true;}),
                version(now).catch(()=>{})
            ]);
        } finally { busy=false; updateStatus(); }
    }
    restore();
    refresh(true);
    setInterval(()=>refresh(),30000);
    document.addEventListener('visibilitychange',()=>{if (!document.hidden) refresh(true);});
    window.addEventListener('pageshow',()=>refresh(true));
    window.addEventListener('online',()=>refresh(true));
})();
