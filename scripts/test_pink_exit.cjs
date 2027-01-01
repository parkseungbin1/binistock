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
