// node --test scripts/test_pink_exit.cjs
const test=require('node:test');
const assert=require('node:assert/strict');
const {plan,goal,priceOf}=require('../src/pink_exit.js');
const calendar=['2026-12-11','2026-12-14','2026-12-15','2026-12-16','2026-12-17',
    '2026-12-18','2026-12-21','2026-12-22','2026-12-23','2026-12-24','2026-12-28','2026-12-29'];
const m={date:calendar[4],code:'059090',name:'미코',gap:4.00273};
const series=Object.fromEntries(calendar.slice(0,10).map((d,i)=>[d,[
    [19150,19660],[19460,20150],[19430,19680],[21350,21900],[25400,25850],
    [25300,25550],[23800,25300],[22800,23900],[22200,23100],[22900,24650]
][i]]));
function simulate(i,hm='16:00',o={},sig=m,prices=series){
    return plan(sig,calendar,prices,calendar[i]+'T'+hm+':00',o);
}
test('매수가와 호가 단위별 올림. 사용자 입력에 대해서만 소수 단가를 허용한다',()=>{
    assert.equal(priceOf('25,400.25'),25400.25);
    for(const bad of ['-100','1,2,3','NaN','1e4',0,undefined,Infinity,'99999999999'])assert.equal(priceOf(bad),null);
    assert.deepEqual([1,2,3,4].map(t=>goal(25400,t)),[25700,25950,26200,26450]);
    assert.equal(goal(4990,4),5190);
    assert.equal(goal(122000,4),126900);
    assert.equal(goal(25000,4),26000);
    assert.equal(goal(25000.01,4),26050);
});
test('매수 당일은 0일이고 첫날 마감 전에는 이격 주의만으로 목표가를 내리지 않는다',()=>{
    let x=simulate(4,'15:20');
    assert.equal(x.buy,null);assert.equal(x.elapsed,0);
    x=simulate(4);assert.equal(x.buy,25400);assert.equal(x.end,'2026-12-24');
    x=simulate(5,'11:00');assert.equal(x.elapsed,1);
    assert.equal(x.priceDate,m.date);assert.equal(x.first,null);assert.equal(x.adjust,false);
    x=simulate(5,'15:30');assert.equal(x.adjust,false);
});
test('미코. 첫날 종가 하락과 미도달, 장전 확인 후 둘째 날부터 적용한다',()=>{
    const pending=simulate(5);
    assert.equal(pending.review,true);assert.equal(pending.adjust,false);
    assert.equal(pending.next,'2026-12-21');assert.equal(pending.target,26450);
    const yes=simulate(6,'08:00',{missed:true});
    assert.equal(yes.adjust,true);assert.equal(yes.target,26200);
    assert.equal(yes.first,25300);assert.equal(yes.elapsed,2);
    assert.equal(simulate(6,'08:00',{missed:true},{...m,gap:3}).adjust,true);
    for(const gap of [null,2.999,undefined])assert.equal(simulate(6,'08:00',{missed:true},{...m,gap}).review,false);
    for(const q of [[25400,25550],[25300,26450]])assert.equal(simulate(6,'08:00',{missed:true},m,{...series,[calendar[5]]:q}).review,false);
    assert.equal(simulate(6,'08:00',{buy:25000,missed:true}).review,false);
    assert.equal(simulate(6,'08:00',{buy:25000}).goal4,26000);
});
test('종가 5일선 이탈일과 다음 시가, 기한. 장중 저가나 미완성 일봉을 쓰지 않는다',()=>{
    assert.equal(simulate(7,'15:15').broken,null);
    const x=simulate(7);
    assert.equal(x.ma,23730);assert.equal(x.broken,'2026-12-22');assert.equal(x.exit,'2026-12-23');
    assert.equal(simulate(8,'08:30',{missed:true}).status,'break');
    assert.equal(simulate(8,'10:00',{missed:true}).status,'passed');
    assert.equal(simulate(9,'14:00').status,'last');
    assert.equal(simulate(9,'15:31').ended,true);
    assert.equal(simulate(10,'09:00').ended,true);
    assert.equal(simulate(9,'10:00').broken,calendar[7]);
    assert.equal(simulate(8,'08:00',{done:true}).status,'done');
    const stable=Object.fromEntries(calendar.map(d=>[d,[25400,25500]]));
    assert.equal(simulate(7,'15:45',{},m,stable).broken,null);
    assert.equal(simulate(7,'15:45',{},m,{...stable,[calendar[7]]:[25399,25500]}).broken,calendar[7]);
});
test('장후 수치와 결측은 대체하지 않고 목표가와 기한만 보존한다',()=>{
    const prices={...series};delete prices[calendar[5]];
    const x=simulate(7,'16:00',{missed:true},m,prices);
    assert.equal(x.adjust,false);assert.equal(x.broken,null);assert.equal(x.ma,null);
    assert.equal(x.goal4,26450);assert.equal(x.missing,true);
    const late=simulate(7,'16:00',{},m,{...series,[calendar[7]]:[0,0]});
    assert.equal(late.broken,null);assert.equal(late.missing,true);assert.equal(late.ma,null);
    assert.equal(plan(m,calendar.slice(0,7),series,calendar[6]+'T16:30:00',{}).end,null);
    assert.equal(simulate(6,'08:00',{buy:25400,missed:true},m,{}).review,false);
});
test('첫날 목표 도달·장전 확인·5일선 이탈은 다른 상태다',()=>{
    const hit=simulate(6,'08:00',{},m,{...series,[calendar[5]]:[25300,26500]});
    assert.equal(hit.touch,calendar[5]);assert.equal(hit.status,'hit');assert.equal(hit.review,false);
    assert.equal(simulate(6,'08:00').status,'check');
    assert.equal(simulate(6,'08:00',{missed:true}).status,'lower');
    assert.equal(simulate(7,'16:00',{missed:true}).status,'break');
    assert.equal(simulate(6,'08:00',{done:true,missed:true}).adjust,false);
});

test('SKC와 이격 주의 +3%가 겹쳐도 5일선 이탈을 먼저 안내한다',()=>{
    const days=['10','13','14','15','16','17','20','21','22','23'].map(d=>'2026-04-'+d);
    const quotes=[[96100,98600],[96000,96000],[96800,98000],[99800,101100],[122000,122000],
        [113700,117000],[108900,113800],[110300,110300],[114900,117400],[111600,116100]];
    const s={code:'011790',date:days[4],gap:3.80,name:'SKC'};
    const a=plan(s,days,Object.fromEntries(days.map((d,i)=>[d,quotes[i]])),days[7]+'T16:00:00',{missed:true});
    assert.equal(a.status,'break');assert.equal(a.broken,days[7]);assert.equal(a.exit,days[8]);
    assert.equal(a.ma,110940);assert.equal(a.end,days[9]);assert.equal(a.review,false);
});
test('매수일 저가나 매수 전 이탈을 적용하지 않고 휴장일에는 일차가 늘지 않는다',()=>{
    const x=plan(m,calendar,series,'2026-12-19T08:00:00',{missed:true});
    assert.equal(x.elapsed,1);assert.equal(x.priceDate,calendar[5]);
    assert.equal(x.next,calendar[6]);assert.equal(x.goal3,26200);
    const prices={...series,[calendar[4]]:[18000,25850]};
    assert.equal(simulate(4,'16:00',{},m,prices).broken,null);
});

const {sellDays}=require('../src/pink_exit.js');
const {exitRanks}=require('../src/pink_manual.js');
function schedule(i,hm,kind='both',style='base',prices=series,own={}){
    return sellDays(m,calendar,prices,calendar[i]+'T'+hm+':00',own,kind,style);
}
test('두 목록의 같은 정기 신호만 공통으로 묶고 미리보기·미확정 순위를 분리한다',()=>{
    const z=(code,picked,th_ret,turn=10)=>({code,picked,th_ret,turn,name:code,price:25400,chg:7,
        cap:6400,amt_eok:670,r5:14,arr:'정배열',over15:4,k_alert:false,flow:'기관만'});
    const rows=[z('000001',true,6),z('000002',true,2,42),z('000003',false,4),z('000004',false,2,51)];
    const t={date:'2026-12-17',time:'15:08:00',rows};
    const a=exitRanks([t,{...t,date:'2026-12-18',preview:true}],null,'2026-12-20T12:00:00');
    assert.deepEqual([...a.values()].map(s=>s.kind),['both','v5','seven','outside']);
    assert.equal(a.get('2026-12-17-000001').seven,1);
    assert.equal(a.get('2026-12-17-000001').v5,1);
    assert.equal(exitRanks([t],null,'2026-12-17T15:07:59').size,0);
    const unknown={...t,rows:[{...rows[0],r5:null}]};
    assert.equal(exitRanks([unknown],null,'2026-12-20T12:00:00').get('2026-12-17-000001').kind,'pending');
    assert.equal(exitRanks([{...t,rows:[rows[0],rows[0]]}],null,'2026-12-20T12:00:00').size,0);
});
test('공통 종목은 첫날 +4%, 이후 전날 종가 약세에만 +2%, 회복한 날은 +4%',()=>{
    const quotes={...series,[calendar[6]]:[25400,25900]};
    const x=schedule(6,'08:20','both','base',quotes);
    assert.deepEqual(x.days.map(d=>d.date),calendar.slice(5,10));
    assert.equal(x.focus,1);
    assert.deepEqual(x.days.map(d=>d.rate),[4,2,null,null,null]);
    assert.equal(x.days[1].price,25950);
    assert.equal(x.days[1].pre,2);
    assert.equal(x.days[1].previous,25300);
    assert.equal(schedule(6,'15:35','both','base',quotes).days[2].rate,4);
    assert.equal(schedule(6,'10:12','seven').days[1].rate,2);
    assert.equal(schedule(6,'10:12','v5').days[1].rate,3);
    assert.equal(schedule(6,'10:12','outside').days[1].rate,4);
    assert.equal(schedule(6,'10:12','pending').days[1].rate,null);
});
test('미래 일봉·미확정 종가·시세 누락으로 목표를 낮추지 않으며 실제 매수가로 다시 계산한다',()=>{
    const a=schedule(5,'15:34');
    assert.equal(a.days[1].rate,null);assert.equal(a.days[1].previous,null);
    assert.equal(schedule(5,'15:35').days[1].rate,2);
    assert.equal(schedule(6,'08:30','both','base',{...series,[calendar[5]]:null}).days[1].rate,null);
    const b=schedule(6,'08:30','both','base',series,{buy:'25,200'});
    assert.equal(b.days[1].rate,4);assert.equal(b.days[1].price,26250);
    assert.equal(schedule(4,'15:21').days[0].price,null);
    assert.equal(schedule(4,'15:21').days[0].rate,4);
    assert.equal(schedule(9,'15:35').finished,true);
    assert.equal(schedule(6,'10:12','both','base',series,{done:true}).finished,true);
});
test('장전 10%와 정규장 목표를 구분하고 09시 30분 당시 가격은 자동 단정하지 않는다',()=>{
    const x=schedule(6,'09:29','both','nx'),y=x.days[1];
    assert.equal(y.pre,10);assert.equal(y.prePrice,27950);
    assert.equal(y.rate,4);assert.equal(y.price,26450);
    assert.equal(y.ifWeak,3);assert.equal(y.weakPrice,26200);
    assert.equal(y.after,'check');
    assert.equal(schedule(6,'09:30','both','nx').days[1].after,'check');
    const a=schedule(6,'09:29','both','am').days[1];
    assert.deepEqual([a.pre,a.rate,a.price,a.after],[10,3,26200,'stop']);
});
test('연초 지연 개장·휴장일·종료일과 달력 부족을 구분한다',()=>{
    const cal=['2026-12-21','2026-12-22','2026-12-23','2026-12-24','2026-12-28','2026-12-29','2026-12-30','2027-01-04','2027-01-05','2027-01-06','2027-01-07'];
    const ss={...m,date:cal[5]},q=Object.fromEntries(cal.map(d=>[d,[25000,25400]]));
    const a=sellDays(ss,cal,q,'2027-01-02T10:00:00',{},'both','nx');
    assert.equal(a.focus,1);assert.equal(a.days[1].pre,null);assert.equal(a.days[1].after,'late');
    assert.equal(a.days[1].rate,4);assert.equal(a.days[1].ifWeak,null);
    assert.equal(sellDays(ss,cal,q,'2027-01-04T10:30:00',{},'both','am').days[1].rate,null);
    assert.equal(sellDays(m,cal,q,'2027-01-04T10:00:00',{},'both','base').days.length,0);
    assert.equal(sellDays(ss,cal.slice(0,8),q,'2027-01-02T10:00:00',{},'both','base').days.length,2);
});

test('선택일 전일까지의 5일선과 기본 정규장 도달 기록만 남기고 오전 체결을 추측하지 않는다',()=>{
    const q={...series,[calendar[5]]:[25300,26450]};
    const x=schedule(7,'11:00','both','base',q);
    assert.equal(x.touch,calendar[5]);
    assert.equal(x.days[0].ma,(19150+19460+19430+21350+25400)/5);
    assert.equal(x.days[1].ma,(19460+19430+21350+25400+25300)/5);
    assert.equal(x.days[3].ma,null);
    assert.equal(schedule(5,'15:34','both','base',q).touch,null);
    assert.equal(schedule(8,'11:00','both','am',q).touch,null);
    assert.equal(schedule(8,'11:00','both','nx',q).touch,null);
});
test('휴장 다음 지연 개장일은 오전 모의에 사용하지 않는다',()=>{
    for(const day of ['2026-01-02','2026-11-19']){
        const cal=['2025-12-30',day];
        const a=sellDays({...m,date:cal[0]},cal,{},day+'T08:30:00',{buy:12000},'both','am');
        assert.equal(a.days[0].late,true);
        assert.equal(a.days[0].pre,null);
        assert.equal(a.days[0].rate,null);
    }
});
