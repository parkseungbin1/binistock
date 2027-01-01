// node --test scripts/test_pink_manual.cjs
const assert = require('node:assert/strict');
const test = require('node:test');
const {review, session, target, measureText, firstPicks} = require('../src/pink_manual.js');
const row = (code, changes = {}) => ({code, name:code, picked:false, manual:{
    price:11000, turnover:3000000, chg:10, high:-10, over15:8, avg:10900,
    gap:100*(11000/10900-1), at:'1507', alert:false, nxt:true, ...changes
}});
const day = {date:'2027-01-04', time:'15:09:40',rows:[]};
const now='2027-01-04T15:10:00';
test('첫 화면은 수동 1위와 V5 통과만 보여주고 겹치면 한 줄로 합친다',()=>{
    const a={...row('000101'),picked:true,score:2};
    const b={...row('000102',{chg:12}),picked:true,score:4};
    const other=row('000103',{chg:7});
    const list=firstPicks({...day,rows:[a,other,b]},now);
    assert.equal(list.phase,'live');
    assert.deepEqual(list.rows.map(r=>[r.code,r.manualStatus,r.score]),[['000102','ready',4],['000101',null,2]]);
    assert.equal(firstPicks({...day,rows:[a,{...b,picked:false}]},now).rows[0].score,null);
    assert.equal(a.picked,true);
});
test('보류·미리보기·장 마감·결측을 매수 예정으로 올리지 않는다',()=>{
    const a=row('000101',{over15:12}),b={...row('000102',{chg:8}),picked:true,score:3};
    const data={...day,rows:[a,b]};
    assert.equal(firstPicks(data,now).rows[0].manualStatus,'hold');
    const preview=firstPicks({...data,preview:true},now);
    assert.equal(preview.phase,'preview');
    assert.deepEqual(preview.rows.map(r=>r.code),['000102']);
    assert.equal(firstPicks(data,'2027-01-05T10:00:00').phase,'past');
    assert.equal(firstPicks(data,'2027-01-04T15:30:00').phase,'closed');
    assert.deepEqual(firstPicks(data,'2027-01-04T14:00:00').rows,[]);
    assert.deepEqual(firstPicks(null,now).rows,[]);
    assert.deepEqual(firstPicks(day,now).rows,[]);
    assert.deepEqual(firstPicks({...day,rows:[{code:'<img>',picked:true,score:3}]},now).rows,[]);
    assert.equal(firstPicks({...day,rows:[{code:'000111',name:'이전 형식',picked:true,score:4}]},now).rows[0].score,4);
});
test('V5 제외도 경쟁하며 1위가 보류돼도 차순위로 교체하지 않는다',()=>{
    const low = {...row('000101',{chg:8}),picked:true,score:5};
    const first = row('000102',{chg:12,over15:10});
    const result=review([low,first]);
    assert.equal(result.lead.code,'000102');
    assert.equal(result.status,'hold');
    assert.equal(review([low,row('000102',{chg:12,over15:9.99})]).status,'ready');
});
test('경보·상한 근접·NXT·고점은 순위 결정 전에 검사한다',()=>{
    const list=[row('000001',{alert:true,chg:28}),row('000002',{chg:29.5}),
        row('000003',{high:-4.9999,chg:19}),row('000004',{nxt:false,chg:17}),
        row('000005',{high:-5,chg:6,gap:3})];
    assert.equal(review(list).lead.code,'000005');
    assert.equal(review(list).status,'caution');
    assert.equal(review(list.slice(0,4)).status,'none');
    assert.equal(review([]).status,'none');
});
test('동률은 거래대금, 종목코드 순이며 수치 0도 유효하다',()=>{
    const list=[row('000111'),row('000222',{turnover:5000000}),row('000123',{turnover:5000000,over15:0,gap:0})];
    assert.equal(review(list).lead.code,'000123');
    assert.equal(review(list).status,'ready');
});
test('불명확한 상위 후보, 빈 시세, 잘못된 종목은 추천하지 않는다',()=>{
    const good=row('000002');
    for(const patch of [{nxt:null},{alert:null},{price:0},{avg:null},{over15:null},{gap:null},{high:null},{at:'1508'},{chg:NaN}]){
        assert.equal(review([good,row('000001',{chg:15,...patch})]).status,'unknown');
    }
    assert.equal(review([good,row('000003',{chg:7,alert:null})]).lead.code,good.code);
    assert.equal(review([good,good]).status,'unknown');
    assert.equal(review([{...good,code:'!'}]).status,'unknown');
    assert.equal(review([{name:'이전 형식',code:'000333'}]).status,'unknown');
});
test('오늘 장중·장 마감·과거·미리보기를 한국 시간으로 분리한다',()=>{
    assert.equal(session(day,'2027-01-04T15:09:00'),'wait');
    assert.equal(session(day,'2027-01-04T15:10:00'),'live');
    assert.equal(session(day,'2027-01-04T15:30:00'),'closed');
    assert.equal(session(day,'2027-01-05T15:10:00'),'past');
    assert.equal(session({...day,preview:true},'2027-01-04T15:10:00'),'preview');
    assert.equal(session({...day,time:'14:30:00'},'2027-01-04T15:10:00'),'wait');
});
test('주문 호가 올림은 4% 밑으로 내려가지 않는다',()=>{
    assert.equal(target(14090),14660);assert.equal(target(10000),10400);
    assert.equal(target(4990),5190);assert.equal(target(495000),515000);
});
test('표시 반올림으로 보류·주의 기준을 넘었다고 오인하지 않는다',()=>{
    assert.equal(measureText(9.999,false),'10% 미만');
    assert.equal(measureText(10,false),'10.00%');
    assert.equal(measureText(2.998,true),'+3% 미만');
    assert.equal(measureText(3,true),'+3.00%');
    assert.equal(measureText(-1.475,true),'-1.48%');
    assert.equal(measureText(null,false),'—');
});
test('외부 자료에 들어 있는 판정은 사용하지 않는다',()=>{
    assert.equal(review([{...row('000111',{alert:true}),eligible:true}]).status,'none');
    assert.equal(review([{...row('000111'),unknown:true,unranked:true}]).status,'ready');
});
