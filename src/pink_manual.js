/* 분홍봉 수동 검토와 첫 화면 요약. V5 결과는 표시만 하고 수동 순위에 반영하지 않는다. */
(() => {
    'use strict';
    const finite = Number.isFinite;
    const stamp = /^15:0[89]:[0-5]\d$|^15:[12]\d:[0-5]\d$/;
    function session(day, now) {
        if (!day) return 'wait';
        if (day.preview) return 'preview';
        if (day.date < now.slice(0,10)) return 'past';
        if (day.date !== now.slice(0,10) || !stamp.test(day.time) || day.time > now.slice(11,19)) return 'wait';
        return now.slice(11,16) < '15:30' ? 'live' : 'closed';
    }
    function target(p) {
        const v = p * 104 / 100;
        const tick = v<2000 ? 1 : v<5000 ? 5 : v<20000 ? 10 : v<50000 ? 50 : v<200000 ? 100 : v<500000 ? 500 : 1000;
        return Math.ceil(v/tick-1e-10)*tick;
    }

    // 순위 자격을 먼저 판단한다. 1위의 위쪽 매물로 매수를 보류해도 2위로 교체하지 않는다.
    function check(row) {
        const m = row.manual || {};
        if (!/^[0-9A-Z]{6}$/.test(row.code) || !/^150[0-7]$/.test(m.at) ||
            !finite(m.price) || m.price<=0 || !finite(m.chg) || !finite(m.turnover) || m.turnover<=0)
            return {unknown:true, reason:'신호가 미확인', unranked:true};
        if (m.chg >= 29.5-1e-8) return {reason:'상한가 근접'};
        if (m.alert === true) return {reason:'직전 7일 경보'};
        if (m.nxt === false) return {reason:'NXT 장전 거래 없음'};
        if (finite(m.high) && m.high > -5+1e-8) return {reason:'고점까지 5% 미만'};
        if (m.nxt !== true) return {unknown:true,reason:'NXT 장전 미확인'};
        if (m.alert !== false) return {unknown:true,reason:'경보 미확인'};
        if (!finite(m.high)) return {unknown:true,reason:'고점 미확인'};
        if (!finite(m.over15) || m.over15<0 || m.over15>100 || !finite(m.gap) || !finite(m.avg) || m.avg<=0)
            return {unknown:true,reason:'지표 미확인'};
        return {eligible:true};
    }
    function review(rows) {
        const checked = rows.map(row=>({code:row.code, name:row.name, manual:row.manual, ...check(row)}));
        const compare = (a,b)=>b.manual.chg-a.manual.chg || b.manual.turnover-a.manual.turnover ||
            (a.code<b.code ? -1 : a.code>b.code ? 1 : 0);
        if (new Set(checked.map(r=>r.code)).size!==rows.length || checked.some(r=>r.unranked))
            return {status:'unknown', checked};
        const sorted = checked.filter(r=>r.unknown || r.eligible).sort(compare);
        if (!sorted.length) return {status:'none', checked};
        const lead = sorted[0];
        if (lead.unknown) return {status:'unknown', checked};
        const status = lead.manual.over15>=10 ? 'hold' : lead.manual.gap>=3-1e-8 ? 'caution' : 'ready';
        return {status,lead,checked};
    }
    function measureText(value, signed) {
        if(!finite(value))return '—';
        if(!signed && value<10 && value.toFixed(2)==='10.00')return '10% 미만';
        if(signed && value<3-1e-8 && value.toFixed(2)==='3.00')return '+3% 미만';
        return (signed && value>0?'+':'')+value.toFixed(2)+'%';
    }
    function firstPicks(day, now) {
        const phase=session(day,now), source=day?.rows||[];
        const {lead,status}=review(source);
        const result={phase,status,rows:[]};
        if(phase==='wait')return result;
        const shown=new Map();
        if(lead && phase!=='preview'){
            shown.set(lead.code,{code:lead.code,name:lead.name,price:lead.manual.price,chg:lead.manual.chg,
                manualStatus:status,score:null});
        }
        for(const r of source){
            if(r.picked!==true || !/^[0-9A-Z]{6}$/.test(r.code) || !finite(r.score))continue;
            const item=shown.get(r.code)||{code:r.code,name:r.name,price:r.price,chg:r.chg,manualStatus:null};
            item.score=r.score;
            shown.set(r.code,item);
        }
        result.rows=[...shown.values()];
        return result;
    }
    if (typeof document === 'undefined') {
        module.exports={review,session,target,measureText,firstPicks};
        return;
    }

    const root=document.getElementById('pink-manual');
    if (!root) return;
    const el=id=>document.getElementById('pm-'+id);
    const feed='https://raw.githubusercontent.com/parkseungbin1/binistock/main/data/pink_signals.json';
    const kst=()=>new Date(Date.now()+9*3600000).toISOString();
    const won=n=>finite(n)?Math.round(n).toLocaleString('ko-KR')+'원':'—';
    const pct=(n,signed=true)=>finite(n)?(signed && n>0?'+':'')+n.toFixed(2)+'%':'—';
    const node=(tag,cls,text)=>{
        const n=document.createElement(tag);
        if (cls) n.className=cls;
        if (text!==undefined) n.textContent=text;
        return n;
    };
    const labels={ready:'조건 통과',caution:'이격 주의',hold:'매수 보류',none:'해당 없음',unknown:'확인 보류'};
    const phases={wait:'정기 조회 대기',past:'지난 기록',preview:'마감 후 미리보기',closed:'장 마감'};
    const metric=(label,value,warn=false)=>{
        const box=node('div',warn?'pm-warn':'');
        box.append(node('dt','',label),node('dd','',value));return box;
    };
    function stock(r) {
        const title=node('a','pm-name',r.name || r.code);
        title.href='https://m.stock.naver.com/domestic/stock/'+r.code+'/total';
        title.target='_blank';title.rel='noopener noreferrer';
        return title;
    }
    function values(r,hero) {
        const m=r.manual||{}, grid=node('dl',hero?'pm-values pm-full':'pm-values');
        if(hero)grid.append(metric('신호가',won(m.price)),metric('당일 평균가',won(m.avg)));
        grid.append(metric('위쪽 매물 비중',measureText(m.over15,false), m.over15>=10),
                    metric('평균가 이격',measureText(m.gap,true), m.gap>=3-1e-8));
        return grid;
    }
    let current=null, busy=false, last=0, previous='';
    // 첫 화면과 분홍봉 탭이 같은 조회 결과와 같은 한국 시간을 쓴다.
    const first=document.getElementById('tp-pink');
    function drawFirst(now) {
        if(!first)return;
        const {phase,status,rows}=firstPicks(current,now);
        const live=phase==='live', preview=phase==='preview';
        first.dataset.phase=phase;
        const stamp=first.querySelector('#tpf-stamp'), box=first.querySelector('#tpf-rows');
        const when=current && phase!=='wait'?current.date.slice(5).replace('-','/')+' '+current.time.slice(0,5)+' · ':'';
        const stage=live?'정기 신호':phases[phase];
        const note=preview?' · 오늘 신호 아님':phase==='past'||phase==='closed'?' · 당시 기록':
            live&&rows.length&&status==='unknown'?' · 수동 순위 확인 보류':'';
        stamp.textContent=when+stage+note;
        box.replaceChildren();
        if(phase==='wait')return;
        if(!rows.length){
            box.append(node('p','tpf-empty',preview?'미리보기 통과 종목 없음':
                status==='unknown'?'수동 순위 확인 보류 · V5 통과 없음':'통과 종목 없음'));
        }
        for(const r of rows){
            const button=node('button','tpf-row');
            button.type='button';
            const info=node('span','tpf-info');
            info.append(node('strong','',r.name||r.code),node('small','',r.code));
            const flags=node('span','tpf-flags');
            if(r.manualStatus){
                flags.append(node('span',r.manualStatus==='ready'?'tpf-ok':'tpf-warning',
                    (live?'수동 1위':'당시 1위')+' · '+labels[r.manualStatus]));
            }
            if(r.score!==null)flags.append(node('span','tpf-score','V5 '+r.score+'점'));
            const quote=node('span','tpf-quote');
            quote.append(node('span','',won(r.price)),node('small',r.chg>0?'tpf-up':r.chg<0?'tpf-down':'',pct(r.chg)));
            button.append(info,flags,quote,node('span','tpf-arrow','›'));
            button.onclick=()=>{
                window.switchRecTrack('pink',null,true);
                // 실시간 자료가 정기판보다 최신이면 지난 날짜의 카드로 이동하지 않는다.
                const card=!r.manualStatus && current===seed &&
                    document.querySelector('.pk-main [data-pink-code="'+r.code+'"]');
                let dest=card||root;
                if(!card && !r.manualStatus && current!==seed){
                    const detail=Array.from(el('rows').children).find(n=>n.dataset.pinkCode===r.code);
                    if(detail){el('all').open=true;dest=detail;}
                }
                requestAnimationFrame(()=>{
                    dest.scrollIntoView({block:'center'});
                    dest.tabIndex=-1;
                    dest.focus({preventScroll:true});
                });
            };
            box.append(button);
        }
    }
    function draw() {
        const now=kst(),phase=session(current,now);
        previous=phase;
        const {lead,checked,status}=review(current?.rows||[]);
        const live=phase==='live';
        const stampText=current ? current.date.replaceAll('-','.')+' · '+current.time.slice(0,5)+' 조회' : '';
        el('time').textContent=stampText;
        root.dataset.state=live?status:'history';
        el('state').textContent=live?labels[status]:phases[phase];
        drawFirst(now);
        const content=el('feature');
        content.replaceChildren();
        if (lead && phase!=='preview' && phase!=='wait') {
            const m=lead.manual;
            const title=node('div','pm-line');
            title.append(node('span','pm-rank',live?'오늘 1위':'당시 1위'),stock(lead),
                         node('span','pm-code',lead.code),node('b',m.chg>=0?'pk-rise':'pk-fall',pct(m.chg)));
            const text=status==='hold'?'위쪽 매물 10% 이상 · 차순위도 보류':
                       status==='caution'?'장중 평균가보다 3% 이상 높습니다. 과열에 주의하세요.':
                       '위쪽 매물 10% 미만 · 평균가 이격 +3% 미만';
            content.append(title,values(lead,true),node('p','pm-explain',live?text:'당시 판정 · '+labels[status]+'　'+text));
            const info=node('p','pm-info','NXT 장전 확인 · 고점 대비 '+pct(m.high)+' · 15:'+m.at.slice(2)+' 봉');
            content.append(info);
        } else {
            const line=phase==='preview'?'장 마감 후 조회로 후보를 선정하지 않습니다. 지표는 15시 08분 전 시세 기준입니다.':
                phase==='wait'?'오늘의 정기 조회를 기다리고 있습니다.':
                status==='unknown'?'1위를 정할 자료가 부족합니다. 종목별 미확인 항목을 확인하세요.':
                !checked.length?'이번 조회에서 포착된 종목이 없습니다.':
                checked.every(r=>r.manual?.nxt===false)?'NXT 장전 거래가 있는 종목이 없어 후보를 정하지 않습니다.':'기본 조건을 모두 통과한 종목이 없습니다.';
            content.append(node('p','pm-explain',line));
        }
        const more=el('all'), rows=el('rows');
        rows.replaceChildren();more.hidden=!checked.length;
        el('count').textContent='검색 종목 지표 · '+checked.length+'개';
        for(const r of checked){
            const m=r.manual||{},line=node('div','pm-row'),desc=node('div','pm-desc');
            line.dataset.pinkCode=r.code;
            desc.append(/^[0-9A-Z]{6}$/.test(r.code)?stock(r):node('span','',r.name||'종목 미확인'));
            const reason=phase==='preview'?'참고':phase==='wait'?'대기':
                r.reason || (lead===r?(live?'1위 · ':'당시 1위 · ')+labels[status]:lead?'차순위':'순위 미확정');
            desc.append(node('span','',reason+' · '+won(m.price)+' '+pct(m.chg)));
            line.append(desc,values(r,false));rows.append(line);
        }
        if (phase==='preview' || (!lead && checked.length<=3)) more.open=true;
    }
    const valid=d=>d && /^\d{4}-\d{2}-\d{2}$/.test(d.date) && /^\d{2}:\d{2}:\d{2}$/.test(d.time)
        && Array.isArray(d.rows) && d.rows.every(r=>r && typeof r.code==='string');
    const seed=JSON.parse(document.getElementById('pink-manual-data').textContent);
    if (valid(seed)) current=seed;
    draw();

    // 정기판 빌드가 늦어도 이 영역만 공개 시세로 갱신한다. 이전 자료가 오늘 후보를 덮지 않는다.
    async function refresh(force=false) {
        if(document.hidden)return;
        const now=kst(), hm=now.slice(11,16);
        if(previous!==session(current,now))draw();
        if (busy || (!force && (hm<'15:08' || hm>='15:30' ||
            (!root.getClientRects().length && !first?.getClientRects().length)))
            || (!force && Date.now()-last<30000))return;
        busy=true;last=Date.now();
        const ctrl=new AbortController(),timer=setTimeout(()=>ctrl.abort(),6500);
        el('refresh').disabled=true;
        try{
            const res=await fetch(feed+'?v='+Math.floor(last/30000),{cache:'no-store',credentials:'omit',signal:ctrl.signal});
            if(!res.ok)throw Error();
            const day=(await res.json()).days?.[0];
            if(!valid(day)||day.date>now.slice(0,10)||(!day.preview && day.date===now.slice(0,10) &&
                (!stamp.test(day.time)||day.time>now.slice(11,19))))throw Error();
            if(!current || day.date>current.date || (day.date===current.date &&
                ((!day.preview && current.preview) || (Boolean(day.preview)===Boolean(current.preview) && day.time>current.time)))){
                current=day;draw();
            }
            el('feedback').textContent=force?'확인 '+kst().slice(11,16):'';
        }catch(_){el('feedback').textContent='갱신 실패 · 조회 날짜 확인';}
        finally{clearTimeout(timer);el('refresh').disabled=false;busy=false;}
    }
    el('refresh').onclick=()=>refresh(true);
    window.refreshPinkManual=refresh;
    document.addEventListener('visibilitychange',()=>refresh());
    window.addEventListener('pageshow',()=>refresh());
    setInterval(()=>refresh(),15000);

    el('buy').oninput=()=>{
        const value=el('buy').value.trim(),p=Number(value.replaceAll(',',''));
        el('goal').textContent=!value?'—':/^(?:\d{1,9}|\d{1,3}(?:,\d{3}){1,2})(?:\.\d{1,4})?$/.test(value)&&p>0
            ?won(target(p)):'단가 확인';
    };
})();
