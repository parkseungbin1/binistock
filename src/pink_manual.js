/* 분홍봉 수동 검토와 첫 화면 요약. V5 결과는 표시만 하고 수동 순위에 반영하지 않는다. */
(() => {
    'use strict';
    const finite = Number.isFinite;
    const pct=(n,signed=true)=>finite(n)?(signed && n>0?'+':'')+n.toFixed(2)+'%':'—';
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
    function rankDates(days,latest,now) {
        const byDate=new Map();
        for(const d of [...days,latest]){
            if(!d || !/^\d{4}-\d\d-\d\d$/.test(d.date) || !/^\d\d:\d\d:\d\d$/.test(d.time) ||
               !Array.isArray(d.rows) || ['wait','preview'].includes(session(d,now)))continue;
            if(!byDate.has(d.date) || byDate.get(d.date).time<d.time)byDate.set(d.date,d);
        }
        return [...byDate.values()].sort((a,b)=>b.date.localeCompare(a.date)).slice(0,20);
    }
    function sevenRule(r){
        if(finite(r.cap)&&r.cap<3000)return '시총 3천억 원 미만';
        if(finite(r.chg)&&r.chg>=29.5)return '당일 +29.5% 이상';
        if(finite(r.th_ret)&&r.th_ret<2)return '테마 +2% 미만';
        if(r.flow==='둘다아님')return '외국인·기관 순매수 없음';
        if(['혼합','역배열','na'].includes(r.arr)&&finite(r.over15)&&r.over15>=10)
            return '비정배열 · 위쪽 매물 10% 이상';
        if(finite(r.turn)&&r.turn>=40)return '거래대금 / 시총 '+r.turn.toFixed(1)+'% · 40% 이상';
        if(finite(r.r5)&&r.r5>=50)return '5일 등락 '+pct(r.r5)+' · +50% 이상';
        if(r.k_alert===true)return '최근 7일 시장경보';
        // 원본 7조건은 테마·수급·시장경보 확인이 안 된 종목을 선정하지 않는다.
        if(!finite(r.th_ret))return '테마 미확인';
        if(!['둘다','외인만','기관만'].includes(r.flow))return '수급 미확인';
        if(r.k_alert!==false)return '시장경보 미확인';
        if(!finite(r.r5))return '보류 · 5일 등락 미확인';
        if(!finite(r.turn)||r.turn<0||!finite(r.amt_eok)||r.amt_eok<=0)return '보류 · 거래대금 미확인';
        if(!finite(r.price)||r.price<=0||!finite(r.chg)||!finite(r.cap))return '보류 · 시세 미확인';
        if(r.arr!=='정배열'&&(!finite(r.over15)||r.over15<0||r.over15>=10))return '보류 · 매물 또는 배열 미확인';
        return '';
    }
    function compareRanks(rows){
        const reasons=new Map(), validCode=r=>r&&/^[0-9A-Z]{6}$/.test(r.code);
        const invalid=!rows.every(validCode)||new Set(rows.map(r=>r.code)).size!==rows.length;
        if(invalid)return {seven:[],v5:[],common:[],reasons,pending:true,invalid:true};
        // 공개 파일은 발송한 V5 1·2위를 먼저 저장한다. 이후 정렬은 별도의 후보 배열에서만 한다.
        const v5=rows.filter(r=>r.picked===true).slice(0,2);
        const pool=[];
        let pending=false;
        for(const r of rows){
            const reason=sevenRule(r);
            if(reason)reasons.set(r.code,reason);
            else pool.push(r);
            if(reason.startsWith('보류'))pending=true;
        }
        pool.sort((a,b)=>b.th_ret-a.th_ret || a.amt_eok-b.amt_eok || a.code.localeCompare(b.code));
        const seven=pending?[]:pool.slice(0,2);
        for(const r of pool)if(!seven.includes(r))reasons.set(r.code,pending?'자료 확인 대기':'상위 2종목 순위 밖');
        return {seven,v5,common:seven.filter(r=>v5.includes(r)).map(r=>r.code),reasons,pending};
    }
    const fields={condition:'내 조건식',closing:'AI 종가',swing:'AI 스윙',breakout:'돌파',pullback:'눌림'};
    // 순위 비교와 같은 정기 시각·순서를 사용한다. 두 목록이 겹쳐도 매도표는 한 개다.
    function exitRanks(days,latest,now){
        const result=new Map();
        for(const day of rankDates(days,latest,now)){
            const a=compareRanks(day.rows);
            if(a.invalid)continue;
            for(const r of day.rows){
                const seven=a.seven.indexOf(r)+1,v5=a.v5.indexOf(r)+1;
                const kind=a.pending?'pending':seven&&v5?'both':seven?'seven':v5?'v5':'outside';
                result.set(day.date+'-'+r.code,{date:day.date,code:r.code,name:r.name||r.code,
                    picked:r.picked===true,kind,seven,v5});
            }
        }
        return result;
    }
    function signalText(entry,confirmed) {
        const values=['분홍봉'];
        // 지난 조건식 기록의 참 값은 저장 당시 AI 종가 포착을 뜻한다. 점수는 추정하지 않는다.
        for(const [k,name] of Object.entries(fields)){
            if(finite(entry[k]))values.push(name+' '+entry[k]+'점');
            else if(confirmed===true&&(k==='closing'||k==='condition'))values.push(name+' 점수 미보관');
        }
        if(values.length<2)return null;
        const pair=confirmed?'내 조건식 + '+(confirmed==='swing'?'AI 스윙':'AI 종가'):'';
        return {label:values.length+'중 컨펌',double:Boolean(confirmed),pair,values};
    }
    function stored(row) {
        return signalText({condition:row.cond,closing:row.ai},row.double===true);
    }
    function matchSignals(day,code,now,feed,history) {
        const phase=session(day,now);
        if(phase==='preview'||phase==='wait'||!/^[0-9A-Z]{6}$/.test(code)||!stamp.test(day.time))return null;
        if(phase==='past'||phase==='closed'){
            const saved=history.find(d=>d.date===day.date && d.time===day.time.slice(0,5));
            const row=saved?.rows.find(r=>r.code===code && finite(r.pink));
            if(row)return stored(row);
        }
        if(feed.date!==day.date || !stamp.test(feed.time) || feed.time<day.time ||
            (day.date===now.slice(0,10) && feed.time>now.slice(11,19)))return null;
        const item=feed.items?.[code];
        if(!item)return null;
        const confirm=finite(item.condition) && ['closing','swing'].includes(item.confirm) &&
            finite(item[item.confirm]) && item.confirm;
        const result=signalText(item,confirm);
        if(result && Array.isArray(item.watch))result.watch=item.watch;
        return result;
    }
    function priorSignals(day,now,history) {
        const phase=session(day,now);
        if(phase!=='preview' && phase!=='wait')return null;
        const past=history.find(d=>(d.date<now.slice(0,10) ||
            (phase==='preview' && d.date===now.slice(0,10) && now.slice(11,16)>='15:30')) && (!day || d.date<=day.date));
        if(!past)return null;
        const rows=past.rows.filter(r=>r.pass===true && stored(r));
        return rows.length?{date:past.date,rows}:null;
    }
    // 첫 화면은 탭의 날짜 선택과 독립적으로 가장 최근 정기 조회만 사용한다.
    function homeSummary(days,latest,now,feed,history,refDate) {
        const day=rankDates(days,latest,now)[0];
        const preview=latest?.preview && latest.date<=now.slice(0,10) &&
            (latest.date<now.slice(0,10)||latest.time<=now.slice(11,19)) ? latest : null;
        const phase=session(day,now);
        const out={day,phase,preview,rows:[],pending:false};
        if(!day)return out;
        const ranks=compareRanks(day.rows);
        out.pending=ranks.pending;
        if(ranks.invalid)return out;
        const same=latest && !latest.preview && latest.date===day.date && latest.time===day.time;
        const manual=firstPicks(same?latest:day,now);
        out.status=manual.status;
        const lead=manual.rows.find(r=>r.manualStatus);
        const codes=new Set([lead,...[0,1].flatMap(i=>[ranks.seven[i],ranks.v5[i]])].filter(Boolean).map(r=>r.code));
        const record=(phase==='past'||phase==='closed')&&history.find(h=>h.date===day.date && h.time===day.time.slice(0,5));
        const compared=feed.date===day.date && refDate===day.date && stamp.test(feed.time) && feed.time>=day.time &&
            (day.date<now.slice(0,10)||feed.time<=now.slice(11,19)) && feed.hts && feed.time>='15:10:00';
        for(const code of codes){
            const r=day.rows.find(item=>item.code===code);
            if(!r)continue;
            const primary=lead?.code===code?lead:null;
            const seven=ranks.seven.indexOf(r)+1, v5=ranks.v5.indexOf(r)+1;
            const match=matchSignals(day,code,now,feed,history);
            const archived=record && record.rows.some(item=>item.code===code && finite(item.pink));
            const badge=match?.label || (archived||compared?'분홍봉 단독':phase==='live'?'대조 대기':'대조 미확인');
            out.rows.push({code,name:r.name||code,seven,v5,common:ranks.common.includes(code),score:v5?r.score:null,
                price:primary?.price??r.price,chg:primary?.chg??r.chg,manualStatus:primary?.manualStatus,match,badge});
        }
        return out;
    }
    function planSources(code,base,date,feed,summary,now) {
        const keep=new Set(base.split(' '));
        const same=date===feed.date && date===now.slice(0,10) && stamp.test(feed.time) && feed.time<=now.slice(11,19);
        const item=same && feed.items?.[code];
        const found=summary.rows.find(r=>r.code===code);
        const pink=item && found?.match && ['live','closed'].includes(summary.phase) && summary.day?.date===date &&
            feed.time>=summary.day.time;
        const result=pink?['분홍봉']:[];
        for(const [key,label] of Object.entries(fields)){
            if(keep.has(key)||finite(item?.[key]))result.push(label);
        }
        return result;
    }
    // 과거 이력은 표시만 한다. 추천 순위와 신호 대조에는 넘기지 않는다.
    function barHistory(day,r){
        if(!day||day.preview||!r)return null;
        const pending={label:'갱신 대기',warning:false};
        const q=r.pinkBarHistory;
        if(!q||q.code!==r.code||q.asof!==day.date||typeof day.date!=='string')return pending;
        if(q.state==='이력 부족'&&!q.through)return {label:'이력 부족',warning:false};
        const stamp=s=>{
            if(typeof s!=='string'||!/^\d{8}$/.test(s))return NaN;
            const t=Date.UTC(+s.slice(0,4),+s.slice(4,6)-1,+s.slice(6));
            return new Date(t).toISOString().slice(0,10).replaceAll('-','')===s?t:NaN;
        };
        const now=stamp(day.date.replaceAll('-','')), age=now-stamp(q.through);
        if(!(age>0&&age<=14*86400000)||![q.count,q.one,q.seen].every(Number.isInteger)||
           q.one<0||q.one>q.count||q.count>q.seen||q.seen>550||
           typeof q.partial!=='boolean'||typeof q.onePartial!=='boolean'||(q.onePartial&&!q.partial)||
           !Array.isArray(q.past)||q.past.length!==q.count)return pending;
        const cut=years=>{
            const t=new Date(now), month=t.getUTCMonth();
            t.setUTCFullYear(t.getUTCFullYear()-years);
            if(t.getUTCMonth()!==month)t.setUTCDate(0);
            return t.getTime();
        };
        const year=cut(1), start=cut(2);
        let one=0,prev=0;
        for(const p of q.past){
            if(!Array.isArray(p)||p.length!==5||!p.slice(2).every(finite))return pending;
            const t=stamp(p[0]), low=stamp(p[1]);
            if(!(t>=start&&t>prev&&low>t&&p[1]<=q.through&&p[2]>=-100&&p[2]<=-10&&p[3]>=p[2]&&p[4]>=1))return pending;
            if(t>=year)one++;
            prev=t;
        }
        const warning=q.count>=2;
        if(q.one!==one||q.state!==(warning?'양봉밀림패턴':q.partial?'이력 부족':'기준 미만'))return pending;
        const count=(q.partial?'최소 ':'')+q.count+'회';
        return {warning,info:q,label:warning?'양봉밀림패턴 '+count:q.partial?'이력 부족':'양봉밀림 '+count};
    }
    if (typeof document === 'undefined') {
        module.exports={review,session,target,measureText,firstPicks,matchSignals,priorSignals,compareRanks,exitRanks,rankDates,homeSummary,planSources,barHistory};
        return;
    }

    const root=document.getElementById('pink-manual');
    if (!root) return;
    const el=id=>document.getElementById('pm-'+id);
    const feed='https://raw.githubusercontent.com/parkseungbin1/binistock/main/data/pink_signals.json';
    const kst=()=>new Date(Date.now()+9*3600000).toISOString();
    const won=n=>finite(n)?Math.round(n).toLocaleString('ko-KR')+'원':'—';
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
    const source=JSON.parse(document.getElementById('pink-sources')?.textContent||'{}');
    let history=[];
    function signalLine(match,brief=false){
        const line=node('span','ps-line');
        line.append(node('strong',match.values.length>=3?'ps-double':'ps-also',match.label));
        for(const text of match.values)line.append(node('span','ps-score',text));
        if(match.pair){
            line.title='조건식 더블컨펌 · '+match.pair;
            if(!brief && !match.values.some(s=>s.includes('미보관')))
                line.append(node('span','ps-pair','조건식 더블컨펌 · '+match.pair));
        }
        for(const text of match.watch||[])line.append(node('span','ps-watch',text));
        return line;
    }
    function addSignals(box,day,code,now){
        const hit=matchSignals(day,code,now,source,history);
        if(hit)box.append(signalLine(hit));
    }
    function showPrior(box,now){
        const past=priorSignals(current,now,history);
        if(!past)return;
        const fold=node('details','ps-past');
        const title='함께 포착된 종목 '+past.rows.length+'개';
        const summary=node('summary','',past.date.replaceAll('-','.')+' 정기 기록 · '+title);
        summary.setAttribute('aria-label',summary.textContent+' 상세');
        fold.append(summary);
        for(const r of past.rows){
            const line=node('div','ps-record');
            line.append(node('b','',(r.name||r.code)+(finite(r.pink)?' · V5 '+r.pink+'점':'')),signalLine(stored(r)));
            fold.append(line);
        }
        fold.append(node('p','ps-note','V5 통과 종목 기준입니다. 조건식 저장 당시 AI 종가에 함께 잡혔다면 종가 점수가 남지 않아도 한 곳으로 셉니다.'));
        box.append(fold);
    }
    const pr=id=>document.getElementById('pr-'+id);
    const snapshots=JSON.parse(document.getElementById('pink-rank-data')?.textContent||'[]');
    let savedDate='';
    window.getPinkExitRanks=now=>exitRanks(snapshots,current,now);
    function showHistory(day,r,status){
        const dialog=document.getElementById('pb-inspect');
        if(!dialog)return;
        const q=status.info;
        const stamp=s=>s.slice(0,4)+'.'+s.slice(4,6)+'.'+s.slice(6);
        const signed=n=>(n>0?'+':'')+n.toFixed(1)+'%';
        const head=node('div','pb-top');
        const title=node('h3','',r.name||r.code);
        title.id='pb-title';
        const close=node('button','pb-close','닫기');
        close.type='button';
        close.onclick=()=>dialog.close();
        head.append(title,close);
        dialog.replaceChildren(head,node('p','pb-sub',day.date+' 신호'+(q?' · '+stamp(q.through)+'까지 확인':'')));
        if(q){
            const counts=node('div','pb-counts');
            for(const [label,num,partial] of [['최근 1년',q.one,q.onePartial],['최근 2년',q.count,q.partial]]){
                const box=node('div','');
                box.append(node('span','',label),node('strong','',partial&&!num?'확인 부족':(partial?'최소 ':'')+num+'회'));
                counts.append(box);
            }
            const summary=q.seen?'확인한 분홍봉급 양봉 '+q.seen+'건 중 '+q.count+'건에서 10% 이상 밀렸습니다.':
                q.partial?'이력 부족으로 2년 전체를 판단할 수 없습니다.':'최근 2년 중 관찰을 마친 분홍봉급 양봉이 없습니다.';
            dialog.append(counts,node('p','pb-main',summary));
            if(q.partial)dialog.append(node('p','pb-note','상장 기간이나 시세 공백으로 확인 가능한 구간만 셌습니다.'));
            for(const [date,bottom,drop,high] of [...q.past].reverse()){
                const event=node('div','pb-event');
                event.append(node('b','',stamp(date)+' 양봉'),node('strong','',signed(drop)),
                    node('small','',stamp(bottom)+' 저가 · 같은 5일간 고가 '+signed(high)));
                dialog.append(event);
            }
        }else{
            dialog.append(node('p','pb-main',status.label==='이력 부족'?'판단할 일봉이 부족합니다.':'이 날짜의 경고 자료가 아직 없습니다.'));
        }
        const detail=node('details','pb-help');
        detail.append(node('summary','','분홍봉급 양봉을 찾는 기준'),
            node('p','','전일 종가 대비 +5% 이상, 시가 대비 +1% 이상이고 고가가 60일 지수이평선보다 높아야 합니다. 거래량은 직전 10일 평균의 5배 이상, 거래대금은 400억 원 이상, 추정 시가총액은 3천억 원 이상입니다.'),
            node('p','','정규장 수정 일봉으로 복원하고 당시 시총은 거래회전율로 추정합니다. 장중 실제 포착 기록과 다를 수 있습니다. 기간이 겹쳐도 양봉 날짜별로 셉니다.'));
        dialog.append(node('p','pb-note','양봉 종가 대비 다음 5거래일 저가가 10% 이상 하락한 사례가 2년간 2회 이상이면 경고합니다. 순위나 주문은 바뀌지 않습니다.'),detail);
        dialog.showModal();
        dialog.scrollTop=0;
    }
    function addHistory(box,day,r,mode='rank'){
        const status=barHistory(day,r);
        if(!status||(!status.warning&&(mode==='warning'||(mode==='rank'&&status.info&&!status.info.partial))))return;
        const button=node('button','pb-chip'+(status.warning?' pb-alert':''),status.label);
        button.type='button';
        button.dataset.barCode=r.code;
        button.setAttribute('aria-haspopup','dialog');
        button.setAttribute('aria-label',(r.name||r.code)+' · '+status.label+' · 근거 보기');
        button.onclick=()=>showHistory(day,r,status);
        box.append(button);
    }
    function fullSignal(day){
        return snapshots.find(d=>d.date===day?.date&&d.time===day.time&&!day.preview)||day;
    }
    function rankCell(r,i,isSeven,shared,day){
        const cell=node('div','pr-cell'+(shared?' pr-common':''));
        const top=node('div','pr-order');
        top.append(node('b','',i+'위'));
        if(shared)top.append(node('span','pr-both','✓ 공통'));
        cell.append(top);
        if(!r){
            cell.classList.add('pr-blank');
            cell.append(node('span','','선정 없음'));
            return cell;
        }
        cell.dataset.rankCode=r.code;
        cell.append(stock(r),node('span','pr-value',isSeven?'테마 '+pct(r.th_ret):'V5 '+(finite(r.score)?r.score+'점':'점수 미확인')));
        addHistory(cell,day,r);
        return cell;
    }
    function drawRanks(now){
        const picker=pr('date');
        if(!picker)return;
        const days=rankDates(snapshots,current,now);
        const d=days.find(day=>day.date===savedDate)||days[0];
        const grid=pr('grid'),signals=pr('signals'),reasons=pr('reasons');
        const watch=pr('watch');
        for(const box of [picker,grid,signals,reasons,watch])box.replaceChildren();
        pr('why').hidden=true;
        pr('count').textContent='';
        picker.hidden=!d;
        const exit=pr('exit');
        if(exit)exit.hidden=true;
        if(!d){
            pr('state').textContent=current?.preview?'미리보기 제외 · 정기 기록 없음':'정기 조회 대기';
            return;
        }
        for(const item of days)picker.add(new Option(item.date.replaceAll('-','.')+' · '+item.time.slice(0,5),item.date));
        picker.value=d.date;
        const a=compareRanks(d.rows);
        const state=session(d,now);
        const period=state==='live'?'오늘 정기 신호':state==='closed'?'오늘 장 마감':'지난 정기 기록';
        pr('state').textContent=period+(d.rows.some(r=>r.restored===true)?' · 5일 등락 복원':'');
        if(a.invalid){pr('count').textContent='종목코드 확인 필요';return;}
        pr('count').textContent=a.pending?'7조건 자료 미확인':'공통 선정 '+a.common.length+'개';
        grid.append(node('strong','pr-label','과거 7조건'),node('strong','pr-label','V5'));
        for(let i=0;i<2;i++){
            const old=a.seven[i],v=a.v5[i];
            if(i && !old && !v)break;
            if(a.pending)grid.append(node('div','pr-cell pr-blank',i?'—':'순위 확인 보류'));
            else grid.append(rankCell(old,i+1,true,a.common.includes(old?.code),d));
            grid.append(rankCell(v,i+1,false,a.common.includes(v?.code),d));
        }
        const shown=[...new Set([...a.seven,...a.v5])];
        for(const r of shown){
            const match=matchSignals(d,r.code,now,source,history);
            if(!match)continue;
            const line=node('div','pr-match');
            const parts=signalLine(match,true);
            line.append(node('b','',r.name||r.code),parts.firstElementChild,parts);
            signals.append(line);
        }
        for(const r of [...new Set([...shown,...d.rows])]){
            const seven=a.seven.indexOf(r),v5=a.v5.indexOf(r);
            const line=node('div','pr-reason');
            line.append(node('b','',r.name||r.code),
                node('span','','7조건 · '+(seven<0?a.reasons.get(r.code):seven+1+'위 · 테마 '+pct(r.th_ret))),
                node('span','','V5 · '+(v5<0?r.reason||'미선정':v5+1+'위 · '+(finite(r.score)?r.score+'점':'점수 미확인'))));
            addHistory(line,d,r,'all');
            reasons.append(line);
            if(!shown.includes(r)&&barHistory(d,r)?.warning){
                const extra=node('div','pb-extra');
                extra.append(node('span','',(a.pending?'그 외 포착 · ':'순위 밖 · ')+(r.name||r.code)));
                addHistory(extra,d,r);
                watch.append(extra);
            }
        }
        pr('more').textContent='종목별 순위와 제외 이유 · '+d.rows.length+'개';
        pr('why').hidden=!d.rows.length;
        if(exit && d.rows.length){
            exit.hidden=false;
            exit.textContent=d.date.slice(5).replace('-','.')+' 신호 · 날짜별 매도표 보기 ↓';
            exit.onclick=()=>document.dispatchEvent(new CustomEvent('pink-exit-day',{detail:d.date}));
        }
    }
    if(pr('date'))pr('date').onchange=()=>{
        const latest=rankDates(snapshots,current,kst())[0];
        savedDate=pr('date').value===latest?.date?'':pr('date').value;
        drawRanks(kst());
    };
    // 첫 화면과 분홍봉 탭이 같은 조회 결과와 같은 한국 시간을 쓴다.
    const first=document.getElementById('tp-pink');
    const homeDetail=first?.querySelector('.tpf-head button');
    if(homeDetail)homeDetail.onclick=()=>{
        savedDate='';
        drawRanks(kst());
        window.switchRecTrack('pink',null,true);
        const ranks=document.getElementById('pink-ranks');
        requestAnimationFrame(()=>(ranks && !ranks.hidden?ranks:root).scrollIntoView({block:'start'}));
    };
    function openHomeStock(day,r) {
        window.switchRecTrack('pink',null,true);
        let dest=root;
        const seedCard=day.date===seed?.date && day.time===seed.time &&
            document.querySelector('.pk-main [data-pink-code="'+r.code+'"]');
        if(!r.manualStatus && seedCard && (day.preview || r.v5)){
            dest=seedCard;
        }else if(day.preview || (!r.manualStatus && r.v5 && day.date===current?.date && day.time===current.time)){
            const detail=Array.from(el('rows').children).find(n=>n.dataset.pinkCode===r.code);
            if(detail){el('all').open=true;dest=detail;}
        }else if(!r.manualStatus){
            savedDate='';
            drawRanks(kst());
            dest=pr('grid')?.querySelector('[data-rank-code="'+r.code+'"]')||document.getElementById('pink-ranks')||root;
        }
        requestAnimationFrame(()=>{
            dest.scrollIntoView({block:'center'});
            dest.tabIndex=-1;
            dest.focus({preventScroll:true});
        });
    }
    function homeRow(day,r,live) {
        const button=node('button','tpf-row'+(r.common?' tpf-common':''));
        button.type='button';
        button.dataset.homeCode=r.code;
        const info=node('span','tpf-info');
        info.append(node('strong','',r.name||r.code),node('small','',r.code));
        if(r.badge){
            const tone=r.match?(r.match.values.length>=3?' tpf-many':' tpf-two'):'';
            info.append(node('span','tpf-badge'+tone,r.badge));
        }
        const status=barHistory(day,day.rows.find(item=>item.code===r.code));
        if(status?.warning)info.append(node('span','pb-alert',status.label));
        const flags=node('span','tpf-flags');
        if(r.common)flags.append(node('span','tpf-both','✓ 공통'));
        if(r.seven)flags.append(node('span','','7조건 '+r.seven+'위'));
        if(r.v5||day.preview)flags.append(node('span','','V5'+(r.v5?' '+r.v5+'위':'')+(finite(r.score)?' · '+r.score+'점':'')));
        const quote=node('span','tpf-quote');
        quote.append(node('span','',won(r.price)),node('small',r.chg>0?'tpf-up':r.chg<0?'tpf-down':'',pct(r.chg)));
        button.append(info,flags,quote,node('span','tpf-arrow','›'));
        if(r.manualStatus){
            flags.append(node('span',r.manualStatus==='ready'?'tpf-ok':'tpf-warning',
                (live?'수동 1위':'당시 수동 1위')+' · '+labels[r.manualStatus]));
        }
        if(r.match){
            const parts=signalLine(r.match,true);
            parts.firstElementChild.remove();
            button.append(parts);
        }
        button.onclick=()=>openHomeStock(day,r);
        return button;
    }
    function updatePlan(summary,now) {
        const parent=first.closest('#today-box');
        for(const row of parent.querySelectorAll('.tp-row[data-tpsrc]')){
            const names=planSources(row.dataset.tpcode,row.dataset.tpsrc,parent.dataset.today,source,summary,now);
            const from=row.querySelector('.tp-src');
            row.querySelector('.tp-confirm')?.remove();
            if(!from)continue;
            from.hidden=names.length>1;
            if(names.length<=1){
                if(names.length)from.textContent=names[0];
                continue;
            }
            const badge=node('span','tp-confirm');
            badge.append(node('b',names.length>=3?'tpf-many':'tpf-two',names.length+'중 컨펌'),
                node('span','',names.join(' + ')));
            row.append(badge);
        }
    }
    function drawFirst(now) {
        if(!first)return;
        const summary=homeSummary(snapshots,current,now,source,history,first.closest('#today-box').dataset.today);
        const {day,phase,rows,preview}=summary, live=phase==='live';
        first.dataset.phase=phase;
        const stamp=first.querySelector('#tpf-stamp'), box=first.querySelector('#tpf-rows');
        first.querySelector('#tpf-mode').textContent=live?'오늘 수동 검토':phase==='past'?'지난 정기 기록':
            phase==='closed'?'장 마감 기록':'정기 조회 대기';
        const when=d=>d.date.replaceAll('-','.')+' · '+d.time.slice(0,5);
        stamp.textContent=day?when(day)+(live?' 정기 신호':phase==='closed'?' · 매수 시간 종료':' · 오늘 후보 아님')+
            (day.rows.some(r=>r.restored)?' · 5일 등락 복원':''):'정기 신호를 확인한 뒤 후보를 표시합니다.';
        const expanded=box.querySelector('.tpf-preview')?.open;
        box.replaceChildren();
        if(summary.pending)box.append(node('p','tpf-empty','7조건 순위 확인 보류'));
        if(live && summary.status==='unknown')box.append(node('p','tpf-empty','수동 1위 자료 미확인'));
        if(day && !rows.length && !summary.pending)box.append(node('p','tpf-empty','이번 정기 조회에서 선정된 후보가 없습니다.'));
        for(const r of rows)box.append(homeRow(day,r,live));
        if(preview){
            const fold=node('details','tpf-preview');
            const sample=firstPicks(preview,now).rows;
            fold.open=Boolean(expanded);
            fold.append(node('summary','',preview.date.slice(5).replace('-','.')+' '+preview.time.slice(0,5)+' 마감 후 미리보기 · '+sample.length+'개'));
            fold.append(node('p','tpf-empty','장 마감 후 조회로 순위와 컨펌 수에서 제외합니다.'));
            for(const r of sample)fold.append(homeRow(preview,r,false));
            box.append(fold);
        }
        updatePlan(summary,now);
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
        drawRanks(now);
        drawFirst(now);
        el('prior').replaceChildren();
        showPrior(el('prior'),now);
        const content=el('feature');
        content.replaceChildren();
        const full=phase==='wait'||phase==='preview'?null:fullSignal(current);
        if (lead && phase!=='preview' && phase!=='wait') {
            const m=lead.manual;
            const title=node('div','pm-line');
            title.append(node('span','pm-rank',live?'오늘 1위':'당시 1위'),stock(lead),
                         node('span','pm-code',lead.code),node('b',m.chg>=0?'pk-rise':'pk-fall',pct(m.chg)));
            const text=status==='hold'?'위쪽 매물 10% 이상 · 차순위도 보류':
                       status==='caution'?'장중 평균가보다 3% 이상 높습니다. 과열에 주의하세요.':
                       '위쪽 매물 10% 미만 · 평균가 이격 +3% 미만';
            content.append(title);
            addHistory(content,full,full?.rows.find(r=>r.code===lead.code),'warning');
            addSignals(content,current,lead.code,now);
            content.append(values(lead,true),node('p','pm-explain',live?text:'당시 판정 · '+labels[status]+'　'+text));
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
            addHistory(desc,full,full?.rows.find(item=>item.code===r.code),'warning');
            addSignals(desc,current,r.code,now);
            line.append(desc,values(r,false));rows.append(line);
        }
        if (phase==='preview' || (!lead && checked.length<=3)) more.open=true;
        if(root.querySelector('.ps-line') && (phase==='live'||phase==='closed') && current.date===source.date &&
            stamp.test(source.time) && source.time>=current.time){
            content.append(node('p','pm-info','전략 대조 '+source.time.slice(0,5)+
                (source.hts?' · 내 조건식 '+source.hts:' · 내 조건식 미확인')+' · V5 추가 점수 없음'));
        }
    }
    const valid=d=>d && /^\d{4}-\d{2}-\d{2}$/.test(d.date) && /^\d{2}:\d{2}:\d{2}$/.test(d.time)
        && Array.isArray(d.rows) && d.rows.every(r=>r && typeof r.code==='string');
    const seed=JSON.parse(document.getElementById('pink-manual-data').textContent);
    if (valid(seed)) current=seed;
    draw();
    // 정기 기록과 V5 카드는 이 스크립트 뒤에서 생성된다. 갱신된 수동판과 정기판의 시각을 분리한다.
    function completePage(){
        history=JSON.parse(document.getElementById('dashboard-comparisons')?.textContent||'[]');
        draw();
        const now=kst();
        for(const card of document.querySelectorAll('.pk-main .pk-stock[data-pink-code]')){
            const d=fullSignal(seed);
            if(!['wait','preview'].includes(session(d,now))){
                addHistory(card,d,d.rows.find(r=>r.code===card.dataset.pinkCode),'warning');
            }
            const match=matchSignals(seed,card.dataset.pinkCode,now,source,history);
            if(match)card.querySelector('.pk-name')?.after(signalLine(match));
        }
    }
    if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',completePage,{once:true});
    else completePage();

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
                current=day;savedDate='';draw();
                document.dispatchEvent(new Event('pink-exit-refresh'));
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
