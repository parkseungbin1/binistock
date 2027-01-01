/* 분홍봉 신호일 종가 매수 가정. 실계좌·주문 연동 없이 확정된 정규장 일봉만 비교한다. */
(() => {
    'use strict';
    const finite=Number.isFinite;
    function priceOf(value) {
        const s=String(value??'').trim();
        if (!/^(?:\d{1,9}|\d{1,3}(?:,\d{3}){1,2})(?:\.\d{1,4})?$/.test(s)) return null;
        const p=Number(s.replaceAll(',',''));
        return p>0?p:null;
    }
    function goal(p,pct) {
        if(!finite(p) || p<=0) return null;
        const u=Math.round(p*10000)*(100+pct),v=u/1000000;
        const tick=v<2000?1:v<5000?5:v<20000?10:v<50000?50:v<200000?100:v<500000?500:1000;
        return Math.ceil(u/(tick*1000000))*tick;
    }
    const sessionOpen=d=>d==='2027-01-04'?'10:00':'09:00';
    const pair=v=>Array.isArray(v) && v.length===2 && v.every(x=>Number.isSafeInteger(x)&&x>0) && v[0]<=v[1];
    function plan(signal,calendar,prices,now,own={}) {
        const day=now.slice(0,10),hm=now.slice(11,16);
        const i=calendar.indexOf(signal.date);
        const idx=calendar.filter(d=>d<=day).length-1;
        const last=calendar[idx]===day && hm<'15:35'?idx-1:idx;
        const read=n=>n>=0 && n<=last && pair(prices[calendar[n]])?prices[calendar[n]]:null;
        const ma=n=>{
            if(n<4)return null;
            const days=calendar.slice(n-4,n+1).map((d,j)=>read(n-4+j));
            return days.length===5 && days.every(Boolean)?days.reduce((s,q)=>s+q[0],0)/5:null;
        };
        const elapsed=idx-i, end=calendar[i+5]||null;
        const ended=!!end && (day>end || (day===end && hm>='15:30'));
        const closed=last>=i;
        const cost=read(i)?.[0]??null;
        const buy=priceOf(own.buy)??cost;
        const goal4=goal(buy,4),goal3=goal(buy,3);
        const first=read(i+1)?.[0]??null;
        const high=read(i+1)?.[1]??null;
        const done=own.done===true;
        const weak=finite(signal.gap) && signal.gap>=3-1e-8 && first!==null && buy!==null && first<buy && high<goal4;
        const noPre=calendar[i+1]==='2027-01-04';
        const confirmed=own.missed===true && (own.basis==null || own.basis===buy);
        const adjust=weak && (confirmed || noPre) && !done && !ended;
        const target=adjust?goal3:goal4;
        const at=Math.min(i+5,last);
        let missing=!end || i<0 || (closed && !buy);
        let broken=null,touch=null,exit=null;
        for(let n=i+1;n<=at;n++){
            const quote=read(n),avg=ma(n);
            if(!quote || !avg){missing=true;continue;}
            const limit=n===i+1?goal4:target;
            if(!touch && limit && quote[1]>=limit)touch=calendar[n];
            if(!broken && n<i+5 && quote[0]<avg){
                broken=calendar[n];exit=calendar[n+1]||null;
            }
        }
        const mean=ma(at);
        if(!mean || !read(at)) missing=true;
        const review=weak && !ended && !done && !touch && !broken && !missing;
        const passed=exit && (day>exit || (day===exit && hm>=sessionOpen(exit)));
        const status=done?'done':ended?'end':day===end?'last':
            broken?(passed?'passed':'break'):touch?'hit':missing?'missing':
            !closed?'wait':review?(adjust?'lower':'check'):'base';
        return {elapsed,end,ended,priceDate:read(at)?calendar[at]:null,close:read(at)?.[0]??null,
            buy,cost,first,high,ma:mean,broken,exit,touch,adjust,review,missing,status,
            next:calendar[i+2]||null,goal3,goal4,target,done,closed,noPre};
    }
    if (typeof document==='undefined') {
        module.exports={goal,priceOf,plan};
        return;
    }

    const root=document.getElementById('pink-exit');
    if(!root)return;
    const el=id=>document.getElementById('px-'+id);
    const data=JSON.parse(document.getElementById('pink-exit-data').textContent);
    const calendar=data.calendar||[];
    const clock=()=>new Date(Date.now()+32400000).toISOString();
    const md=d=>d?d.slice(5).replace('-','.'):'—';
    const won=p=>finite(p)?p.toLocaleString('ko-KR',{maximumFractionDigits:4})+'원':'—';
    const num=x=>!finite(x)?'미집계':x<3-1e-8 && x.toFixed(2)==='3.00'?'+3% 미만':(x>0?'+':'')+x.toFixed(2)+'%';
    const node=(tag,cls,text)=>{
        const a=document.createElement(tag);
        if(cls)a.className=cls;
        if(text!==undefined)a.textContent=text;
        return a;
    };
    function button(cls,text,fn) {
        const b=node('button',cls,text);
        b.type='button';b.onclick=fn;
        return b;
    }
    const prefix='binistock:pink-exit:1:';
    const key=s=>s.date+'-'+s.code;
    const memory=new Map();
    const statusNames={base:'+4% 유지',wait:'종가 대기',check:'+3% 검토',lower:'+3% 조정',
        break:'5일선 이탈',passed:'이탈 후 잔량 확인',hit:'목표가 도달',last:'오늘 기한',missing:'시세 확인',end:'기한 종료',done:'매도 완료'};
    const filters=[
        ['active','전체',x=>!x.p.ended&&!x.p.done],
        ['break','5일선 이탈',x=>!!x.p.broken&&!x.p.ended&&!x.p.done],
        ['lower','+3% 검토',x=>x.p.review],
        ['mine','내 종목',x=>!!x.own.buy&&!x.p.done&&!x.p.ended],
        ['past','종료',x=>x.p.done||x.p.ended]
    ];
    const priority={last:0,break:1,passed:2,lower:3,check:4,base:5,wait:6,missing:7,hit:8,end:9,done:10};
    let selected='active',all=false,priorClock='';
    function read(s) {
        const id=key(s);
        if(memory.has(id))return memory.get(id);
        try{
            const obj=JSON.parse(localStorage.getItem(prefix+id)||'{}');
            return {buy:priceOf(obj.buy),missed:obj.missed===true,basis:priceOf(obj.basis),done:obj.done===true};
        }catch(_){return {};}
    }
    function save(s,value,note) {
        const id=key(s);
        memory.set(id,value||{});
        try{
            if(value)localStorage.setItem(prefix+id,JSON.stringify(value));
            else localStorage.removeItem(prefix+id);
        }catch(_){note='저장 공간을 쓸 수 없어 이 화면에만 반영했습니다.';}
        el('feedback').textContent=note;
        if(value?.done || selected==='past' || (!value&&selected==='mine'))selected='active';
        draw();
        const card=document.getElementById('px-'+id);
        if(card)card.querySelector('summary')?.focus({preventScroll:true});
    }
    function metric(label,value,cls='') {
        const cell=node('div',cls);
        cell.append(node('dt','',label),node('dd','',value));
        return cell;
    }
    function describe(p) {
        switch(p.status){
            case 'break':return md(p.broken)+' 종가 이탈 · '+md(p.exit)+(p.exit==='2027-01-04'?' 정규장 10시 시가 기준':' 장전 후 잔량은 정규장 시가 기준');
            case 'passed':return md(p.broken)+' 종가 이탈 · '+md(p.exit)+' 시가 정리 시점 지남';
            case 'lower':return md(p.next)+'부터 +3% · '+(p.noPre?'첫날 장전 휴장, 정규장 미도달':'첫날 장전·정규장 미도달');
            case 'check':return '첫날 하락 · NXT 장전도 +4% 미도달이면 '+md(p.next)+'부터 +3%';
            case 'hit':return md(p.touch)+' 정규장 고가 기준 · 체결 여부 확인';
            case 'last':return '5일째 · 남은 수량은 오늘 종가 정리 기준';
            case 'missing':return '확정 일봉 부족 · 5일선이나 목표 조정 판정 보류';
            case 'wait':return '정규장 종가 확정 후 목표가 계산';
            case 'done':return '이 기기에서 매도 완료로 표시함';
            case 'end':return '신호일 기준 5거래일 지남';
            default:return '';
        }
    }
    function editor(x) {
        const {s,p,own}=x,id=key(s);
        const fold=node('details','px-edit');
        const link=node('summary','',own.buy?'단가 수정 · 상세':'매수가 입력 · 상세');
        link.setAttribute('aria-label',md(s.date)+' '+s.name+' '+link.textContent);
        const body=node('div','px-body');
        const meta=node('dl','px-extra');
        meta.append(metric('신호일 종가',won(p.cost)),metric('신호 평균가 이격',num(s.gap)),
            metric('첫날 종가',won(p.first)),metric('첫날 정규장 고가',won(p.high)));
        body.append(meta);
        if(!finite(s.gap))body.append(node('p','','신호 시점 이격이 없어 +3% 조정 여부는 미확인입니다.'));
        if(p.broken)body.append(node('p','px-breakline',md(p.broken)+' 종가가 5일선 아래로 내려갔습니다. '+md(p.exit)+' 정규장 시가가 정리 기준입니다.'));
        if(p.touch)body.append(node('p','',md(p.touch)+' 정규장 고가가 목표가에 닿았습니다. 실제 체결은 별도로 확인하세요.'));
        if(!p.done&&!p.ended){
            const line=node('div','px-form');
            const label=node('label','','실제 매수가(원)');
            const input=node('input');input.id='px-cost-'+id;input.setAttribute('inputmode','decimal');input.autocomplete='off';
            input.maxLength=17;input.placeholder=p.cost?p.cost.toLocaleString('ko-KR'):'단가 입력';
            label.htmlFor=input.id;
            if(own.buy)input.value=String(own.buy);
            label.append(input);
            const help=node('p','px-hint','신호일 종가 매수 기준 · 이 브라우저에만 저장');
            help.id='px-hint-'+id;help.setAttribute('role','status');input.setAttribute('aria-describedby',help.id);
            const submit=button('px-primary','내 종목 저장',()=>{
                const b=priceOf(input.value);
                if(!b){help.textContent='양수인 매수 단가를 입력하세요.';input.focus();return;}
                save(s,{buy:b,missed:b===p.buy&&p.adjust,basis:b,done:false},s.name+' 매수가 '+won(b)+' · 이 기기에 저장했습니다.');
            });
            input.onkeydown=e=>{if(e.key==='Enter'&&!e.isComposing){e.preventDefault();submit.click();}};
            line.append(label,submit);body.append(line,help);
            const alt=node('dl','px-extra px-alt');
            const calc=()=>{
                const b=input.value.trim()?priceOf(input.value):p.cost;
                alt.replaceChildren(...[4,3,5,2,1].map(rate=>metric('+'+rate+'%'+(rate<3||rate===5?' 비교':''),won(goal(b,rate)))));
            };
            input.oninput=calc;calc();body.append(alt);
        }
        const row=node('div','px-actions');
        row.append(button('px-link',p.done?'완료 취소':'매도 완료 표시',()=>save(s,{...own,done:!p.done},s.name+(p.done?' 완료 표시를 해제했습니다.':' 매도 완료로 표시했습니다. 주문은 전송되지 않습니다.'))));
        if(own.buy || own.done || own.missed)row.append(button('px-link','이 기기 기록 삭제',()=>save(s,null,s.name+' '+md(s.date)+' 기기 기록을 삭제했습니다.')));
        body.append(row);
        fold.append(link,body);
        return fold;
    }
    function card(x) {
        const {s,p,own}=x;
        const a=node('article','px-item');
        a.dataset.state=p.status;a.id='px-'+key(s);
        const strip=node('div','px-strip'),identity=node('div','px-identity');
        const name=node('a','px-name',s.name);
        name.href='https://m.stock.naver.com/domestic/stock/'+s.code+'/total';
        name.target='_blank';name.rel='noopener noreferrer';
        const head=node('div','px-namebox');
        head.append(name);
        if(own.buy)head.append(node('span','px-mine','내 종목'));
        identity.append(head,node('span','px-signal',md(s.date)+' 신호 · '+(s.picked?'V5 통과':'검색')+' · '+s.code));
        const badge=node('span','px-badge',statusNames[p.status]);
        const m=node('dl','px-values');
        m.append(metric(own.buy?'내 매수가':'매수가 가정',won(p.buy)),
            metric('+4% 목표가',won(p.goal4),!p.adjust?'px-goal':''),
            metric(p.adjust?'+3% 조정가':'+3% 참고가',won(p.goal3),p.adjust||p.review?'px-watch':''),
            metric('5일선',won(p.ma),p.broken?'px-low':''));
        strip.append(identity,badge,m);
        const timeline=node('div','px-time');
        timeline.append(node('b','',p.elapsed===0?'매수일':Math.min(5,p.elapsed)+'일째 / 5일'),
            node('span','','기한 '+md(p.end)),node('span','',p.priceDate?md(p.priceDate)+' 종가 '+won(p.close):'확정 종가 대기'));
        a.append(strip,timeline);
        const note=describe(p);
        if(note)a.append(node('p','px-reason',note));
        const bottom=node('div','px-bottom');
        if(p.review&&!p.noPre){
            bottom.append(button('px-confirm',p.adjust?'장전 확인 취소':'첫날 장전 +4% 미도달 확인',()=>{
                save(s,{...own,missed:!p.adjust,basis:p.buy},s.name+(p.adjust?' 장전 확인을 취소했습니다.':' '+md(p.next)+'부터 +3% 조정가 '+won(p.goal3)+' 기준입니다.'));
            }));
        }
        bottom.append(editor(x));
        a.append(bottom);
        return a;
    }
    function phase(now) {
        return now.slice(0,10)+'-'+['09:00','10:00','15:30','15:35'].filter(h=>h<=now.slice(11,16)).length;
    }
    function draw() {
        const now=clock(),today=now.slice(0,10);
        priorClock=phase(now);
        const stamp=data.asof;
        const list=el('list'),tabs=el('tabs');
        const expired=!calendar.length || today>calendar[calendar.length-1] || today<calendar[0];
        const open=new Set([...list.querySelectorAll('details[open]')].map(d=>d.closest('article').id));
        const rows=expired?[]:(data.signals||[]).filter(s=>s.date<=today&&calendar.includes(s.date)).map(s=>{
            const own=read(s);
            return {s,own,p:plan(s,calendar,data.prices?.[s.code]||{},now,own)};
        });
        const latest=calendar.filter(d=>d<today || (d===today && now.slice(11,16)>='15:35')).at(-1);
        const stale=expired || !stamp || stamp<latest;
        el('stamp').textContent=stale?'새 정기판 대기':md(stamp)+'까지 정규장 기준';
        tabs.replaceChildren();
        let shown=[];
        for(const [id,title,test] of filters){
            const items=rows.filter(test);
            if(id===selected)shown=items;
            const b=button('px-filter',title,()=>{
                selected=id;all=false;el('feedback').textContent='';draw();
                tabs.querySelector('[aria-pressed="true"]')?.focus({preventScroll:true});
            });
            b.dataset.filter=id;b.setAttribute('aria-pressed',String(selected===id));
            const relevant=rows.filter(x=>!x.p.ended&&!x.p.done);
            const unknown=relevant.length>0 && (id==='lower'?relevant.every(x=>!finite(x.s.gap)||x.p.missing):
                id==='break' && relevant.every(x=>x.p.missing));
            b.append(node('b','',unknown&&!items.length?'—':items.length));tabs.append(b);
        }
        shown.sort((a,b)=>Number(!!b.own.buy)-Number(!!a.own.buy)||priority[a.p.status]-priority[b.p.status]||
            b.s.date.localeCompare(a.s.date)||Number(b.s.picked)-Number(a.s.picked)||a.s.code.localeCompare(b.s.code));
        const info=el('info');
        const unmeasured=shown.filter(x=>!finite(x.s.gap)).length;
        const waiting=shown.filter(x=>x.p.missing).length;
        const notes=[selected==='past'?'최근 신호의 종료 기록':selected==='mine'?'이 브라우저에 저장한 매수가 기준':'정기 신호일 종가 가정 · 계좌 연동 없음'];
        if(waiting)notes.push('시세 미확인 '+waiting+'건');
        if(unmeasured)notes.push('이격 미집계 '+unmeasured+'건은 +3% 판정 제외');
        info.textContent=notes.join(' · ');
        list.replaceChildren();
        const first=Math.min(shown.length,Math.max(3,shown.filter(x=>x.own.buy||x.p.broken||x.p.review||x.p.status==='last').length));
        for(const x of shown.slice(0,all?shown.length:first)){
            const a=card(x);
            if(open.has(a.id))a.querySelector('details').open=true;
            list.append(a);
        }
        if(!shown.length){
            const empty=stale?'최신 정기판을 새로고침해 주세요.':selected==='mine'?'전체에서 매수가를 입력하고 내 종목으로 저장하세요.':
                selected==='lower'?'현재 확인된 +3% 조정 후보가 없습니다.':selected==='break'?'현재 확인된 5일선 이탈이 없습니다.':
                selected==='past'?'종료한 기록이 없습니다.':'최근 5거래일 안에 확인할 정기 신호가 없습니다.';
            list.append(node('p','px-empty',empty));
            if((selected==='lower'||selected==='break')&&rows.some(x=>x.p.missing||selected==='lower'&&!finite(x.s.gap))){
                info.textContent='자료가 부족한 종목은 전체에서 확인하세요.';
            }
        }
        const more=el('more');
        more.hidden=shown.length<=first;
        more.textContent=all?'접기':'나머지 '+(shown.length-first)+'건 보기';
    }
    const jump=el('jump');
    if(jump)jump.onclick=()=>{
        root.scrollIntoView({block:'start'});
        el('help').focus({preventScroll:true});
    };
    el('help').onclick=()=>{
        const guide=el('guide');
        guide.hidden=!guide.hidden;
        el('help').setAttribute('aria-expanded',String(!guide.hidden));
    };
    el('more').onclick=()=>{all=!all;draw();};
    const refresh=()=>{
        if(document.hidden || root.contains(document.activeElement)&&document.activeElement.matches('input'))return;
        if(priorClock!==phase(clock()))draw();
    };
    document.addEventListener('visibilitychange',refresh);
    window.addEventListener('pageshow',refresh);
    window.addEventListener('storage',e=>{
        if(e.key?.startsWith(prefix)){memory.clear();if(!root.querySelector('input:focus'))draw();}
    });
    setInterval(refresh,30000);
    draw();
})();
