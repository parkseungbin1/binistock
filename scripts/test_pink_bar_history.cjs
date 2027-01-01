// node --test scripts/test_pink_bar_history.cjs
const test = require('node:test');
const assert = require('node:assert/strict');
const {barHistory, compareRanks, homeSummary} = require('../src/pink_manual.js');
const date = '2026-12-29';
const code = '475150';
const past = [['20250623','20250630',-17.021,8.511,20],['20260615','20260622',-17.912,2.5,12]];
const h = {code,asof:date,through:'20261228',one:1,count:2,seen:9,partial:false,onePartial:false,past,state:'양봉밀림패턴'};
const row = {code,name:'가상',score:3,picked:true,chg:10,price:13000,cap:9100,amt_eok:410,turn:4.5,r5:10,
    th_ret:3,arr:'정배열',flow:'둘다',k_alert:false};
const day = {date,time:'15:08:55',rows:[row]};
const get = (patch={}) => barHistory(day,{...row,pinkBarHistory:{...h,...patch}});
test('두 번부터만 경고하고 한 번과 자료 부족을 구별한다',()=>{
    assert.equal(get().warning,true);
    assert.equal(get().label,'양봉밀림패턴 2회');
    assert.match(get({partial:true}).label,/최소 2회/);
    assert.equal(get({state:'기준 미만',past:past.slice(1),count:1}).warning,false);
    assert.equal(get({state:'이력 부족',partial:true,past:[],one:0,count:0}).label,'이력 부족');
    assert.equal(barHistory(day,row).label,'갱신 대기');
});
test('시점 불일치, 잘못된 집계와 미리보기는 경고에 섞이지 않는다',()=>{
    for(const change of [{through:'20261229'},{code:'123456'},{asof:'2026-12-28'},{count:1},{past:null},
        {past:[past[0],past[0]]},{past:[past[0],['20260615','20261230',-18,1,2]]}]){
        assert.equal(get(change).label,'갱신 대기');
    }
    assert.equal(barHistory({...day,preview:true},{...row,pinkBarHistory:h}),null);
});
test('순위, 공통 선정, 첫 화면의 컨펌 수에 영향이 없다',()=>{
    const next = {...day, rows:[{...row,pinkBarHistory:h}]};
    const before = compareRanks(day.rows), after = compareRanks(next.rows);
    assert.deepEqual(before.common,after.common);
    for(const side of ['seven','v5'])assert.deepEqual(before[side].map(r=>r.code),after[side].map(r=>r.code));
    const home = d => homeSummary([d],null,'2026-12-29T16:00:00',{},[],date).rows;
    assert.deepEqual(home(day),home(next));
});
