(() => {
    const panel = document.getElementById('pink-top-panel');
    const info = document.getElementById('pink-top-info');
    const content = document.getElementById('pink-top-content');
    const note = document.getElementById('pink-top-note');
    const source = 'https://raw.githubusercontent.com/parkseungbin1/binistock/main/signals/pink_top10.json';
    let last = 0, busy = false, current = null;
    const hm = t => t.slice(0,2) + ':' + t.slice(2,4);
    const kst = () => new Date(Date.now() + 9*3600000).toISOString();
    function add(parent, tag, cls, text) {
        const el = document.createElement(tag);
        if (cls) el.className = cls;
        if (text !== undefined) el.textContent = text;
        parent.append(el);
        return el;
    }
    let liveMode='hit', liveTheme='';
    function show(d, live=false) {
        if (!d || !/^\d{4}-\d{2}-\d{2}$/.test(d.date) || !Array.isArray(d.rows) ||
            !Array.isArray(d.top) || d.top.length!==10 || !Number.isInteger(d.count) ||
            !d.rows.every(r=>Array.isArray(r.groups) && r.groups.every(i=>d.top[i]))) return false;
        if (!live && current && (current.date>d.date || (current.date===d.date && !current.preview && d.preview))) return false;
        const root = document.createDocumentFragment();
        const stage = d.preview ? '재현 예시' : (d.date===kst().slice(0,10) ? '15:10 관찰' : '지난 기록');
        const title = d.date.slice(5).replace('-','/')+' '+stage+' · 일봉 '+d.hits+'종목 · 5분봉 '+d.five_total+'회';
        const date = d.preview ? '16:07 테마 순위와 15:10 시세를 조합한 예시입니다. 당시 15:10 테마 순위는 미확인입니다.'
            : '테마 조회 '+ d.asof +' KST · 정규장 15:05 시작 봉까지 집계';
        add(root,'p','pk-note',live ? d.date+' '+d.asof+' · 네이버 정규장 봉 기준 · 5분봉은 15:15 시작 봉까지 집계합니다. 15:10 확정판과 다를 수 있습니다.' : d.date+' · '+date);
        add(root,'p','pk-watch-rule','상위 10개 테마 · 시총과 거래대금 하한 없음 · 자동 주문 없음');
        const stats = add(root,'div','pk-stats');
        for (const [name,num] of [['검색',d.count],['일봉',d.hits],['5분봉',d.five_count]]) {
            add(add(stats,'span','',name),'b','',num);
        }
        add(root,'p','pk-note','중복 제외 종목 수 · 5분봉 총 '+d.five_total+'회 · 이력 부족 '+d.hold+'개 · 미확인 '+d.missing+'개');
        const picker = add(root,'select','pk-picker');
        picker.setAttribute('aria-label','테마별 보기');
        add(picker,'option','','전체 테마').value='';
        d.top.forEach(([rank,name,value],i) => {
            const members = d.rows.filter(r=>r.groups.includes(i));
            const n = members.filter(r=>r.status==='hit').length;
            const m = members.filter(r=>r.five>0).length;
            add(picker,'option','',rank+'위 '+name+' '+(value>0?'+':'')+Number(value).toFixed(2)+'% · 일봉 '+n+' / 5분봉 '+m).value=i;
        });
        const filters = add(root,'div','pk-choices');
        const cards = add(root,'div','pk-watch-cards');
        let mode = live ? liveMode : 'hit';
        if (live && liveTheme) {
            const idx=d.top.findIndex(t=>t[1]===liveTheme);
            if (idx>=0) picker.value=String(idx);
        }
        const choices = [['hit','일봉 충족'], ['five','5분봉 포착'], ['hold','보류·미확인']];
        const buttons = choices.map(([value,label]) => {
            const btn=add(filters,'button','',label);
            btn.type='button';
            btn.onclick=()=>{mode=value; draw();};
            return btn;
        });
        function draw() {
            if (live) {
                liveMode=mode;
                liveTheme=picker.value===''?'':d.top[Number(picker.value)][1];
            }
            buttons.forEach((btn,i)=>btn.setAttribute('aria-pressed',String(choices[i][0]===mode)));
            cards.replaceChildren();
            const rows = d.rows.filter(r => (picker.value==='' || r.groups.includes(Number(picker.value))) &&
                (mode==='five' ? r.five>0 : mode==='hit' ? r.status==='hit' : ['missing','hold'].includes(r.status)));
            if (mode==='five') rows.sort((a,b)=>b.five-a.five);
            if (!rows.length) add(cards,'p','pk-note','확인된 해당 종목이 없습니다.');
            rows.forEach(r=>{
                const card = add(cards,'article','pk-stock '+(r.status==='hit'?'pk-high':'pk-out'));
                const line = add(card,'div','pk-name');
                add(line,'h3','',r.name);
                add(line,'b','',r.five==null ? '미확인' : '5분봉 '+r.five+'회');
                const status = {hit:'일봉 충족', out:'일봉 미충족', hold:'거래 이력 부족', missing:'시세 미확인'};
                add(card,'small','',r.code+' · '+status[r.status]);
                if (r.price) {
                    const quote=add(card,'div','pk-quote',r.price.toLocaleString('ko-KR')+'원');
                    if (Number.isFinite(r.chg)) add(quote,'b',r.chg>=0?'pk-rise':'pk-fall',(r.chg>0?'+':'')+r.chg.toFixed(2)+'%');
                }
                add(card,'div','pk-theme',r.groups.map(i=>d.top[i][0]+'위 '+d.top[i][1]).join(' · '));
                const detail = [];
                if (Number.isFinite(r.vr)) detail.push('거래량 '+r.vr.toFixed(2)+'배');
                if (r.first) detail.push('첫 포착 '+hm(r.first));
                if (r.five>1 && r.last) detail.push('마지막 '+hm(r.last));
                if (r.at && r.at!=='1505') detail.push('최근 봉 '+hm(r.at));
                if (detail.length) add(card,'p','pk-why',detail.join(' · '));
            });
        }
        picker.onchange=draw;
        draw();
        const rules=add(root,'details','pk-fold');
        add(rules,'summary','','분홍봉과 포착 횟수 읽는 법');
        add(rules,'p','','일봉은 직전 10거래일 평균 대비 거래량 5배 이상, 전일 대비 +5% 이상, 시가 대비 +1% 이상, 고가가 60일 지수이동평균을 넘을 때 표시합니다. V5 선정과 별개입니다.');
        add(rules,'p','','5분봉은 직전 7봉 평균 거래량의 3배 초과, 시가 대비 +1.5% 이상, 전봉 종가 대비 +1.2% 이상, RSI(7) 70 초과입니다. 시간은 봉 시작 기준입니다.');
        if (live) {
            document.getElementById('live-pink-content').replaceChildren(root);
            document.getElementById('live-pink-info').textContent=d.asof+' · 일봉 '+d.hits+'종목 · 5분봉 '+d.five_total+'회';
            document.getElementById('live-pink').hidden=false;
            return true;
        }
        content.replaceChildren(root);
        info.textContent = title;
        current = d;
        return true;
    }
    window.renderLivePink=d=>show(d,true);
    try { show(JSON.parse(document.getElementById('pink-top-data').textContent)); } catch (_) {}
    if (!current) info.textContent='첫 정기 조회 대기 중';
    window.refreshPinkTop = async () => {
        if (window.refreshPinkManual) window.refreshPinkManual();
        if (busy || Date.now()-last<30000 || document.hidden) return;
        last=Date.now();
        busy=true;
        const abort=new AbortController();
        const limit=setTimeout(()=>abort.abort(),8000);
        try {
            const r=await fetch(source+'?v='+Math.floor(last/60000),{cache:'no-store',credentials:'omit',signal:abort.signal});
            if (!r.ok) throw Error();
            const data=await r.json();
            if (!current || data.date>current.date || (current.preview && !data.preview && data.date===current.date)) {
                if (!show(data)) throw Error();
            }
            note.textContent='';
        } catch (_) {
            note.textContent=current?'최신 자료 확인 실패 · 표시 날짜를 확인하세요.':'조회 자료를 불러오지 못했습니다.';
        } finally { clearTimeout(limit); busy=false; }
    };
    panel.addEventListener('toggle',()=>{ if(panel.open) window.refreshPinkTop(); });
    const update=()=>{if(document.body.classList.contains('pk-open')) window.refreshPinkTop();};
    document.addEventListener('visibilitychange',update);
    setInterval(()=>{const time=kst().slice(11,16); if(time>='15:10' && time<'15:20') update();},60000);
})();
