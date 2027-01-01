// node --test scripts/test_pink_manual.cjs
const assert = require('node:assert/strict');
const test = require('node:test');
const {review, session, target, measureText, firstPicks, matchSignals, priorSignals, compareRanks, rankDates, homeSummary, planSources} = require('../src/pink_manual.js');
const row = (code, changes = {}) => ({code, name:code, picked:false, manual:{
    price:11000, turnover:3000000, chg:10, high:-10, over15:8, avg:10900,
    gap:100*(11000/10900-1), at:'1507', alert:false, nxt:true, ...changes
}});
const day = {date:'2027-01-04', time:'15:09:40',rows:[]};
const now='2027-01-04T15:10:00';
const feed={date:day.date,time:'15:09:55',items:{
    '000101':{condition:97,closing:92,swing:82,confirm:'closing'},
    '000102':{condition:71,breakout:83,pullback:0},
    '000103':{condition:89,swing:93,confirm:'swing'},
    '000104':{condition:85,closing:82},
    '000105':{condition:85,confirm:'closing'}}};
const history=[{date:'2026-12-29',time:'15:08',rows:[
    {code:'000101',pass:true,pink:3,cond:97,ai:null,double:true},
    {code:'000102',pass:true,pink:2,cond:88,ai:82,double:false},
    {code:'000103',pass:false,pink:1,cond:90,ai:80,double:true}]}];
const candidate=(code,changes={})=>({code,name:code,price:10000,chg:8,cap:5100,amt_eok:800,turn:16,
    flow:'외인만',th_ret:3,arr:'혼합',over15:9,k_alert:false,r5:11,picked:false,score:1,...changes});
test('7조건은 V5 점수 밖에서도 독립 선정, V5는 발송 순서 보존, 교집합은 두 상위 명단만',()=>{
    const rows=[candidate('000101',{picked:true,score:4,turn:40}),candidate('000102',{picked:true,score:3}),
        candidate('000103',{score:0,th_ret:5}),candidate('000104',{th_ret:2.5})];
    const copy=JSON.stringify(rows);
    const a=compareRanks(rows);
    assert.deepEqual(a.seven.map(r=>r.code),['000103','000102']);
    assert.deepEqual(a.v5.map(r=>r.code),['000101','000102']);
    assert.deepEqual(a.common,['000102']);
    assert.match(a.reasons.get('000101'),/40%/);
    assert.match(a.reasons.get('000104'),/순위 밖/);
    assert.equal(JSON.stringify(rows),copy);
    assert.deepEqual(compareRanks([]).common,[]);
    assert.deepEqual(compareRanks(rows.slice(0,1)).seven,[]);
    assert.deepEqual(compareRanks([rows[1],rows[1]]).common,[]);
});
test('과거 일곱 조건의 경계와 자료 누락, 테마 동률은 당시 거래대금 오름차순',()=>{
    const ok=candidate('000001',{chg:29.49,th_ret:2,r5:49.999,turn:39.99,k_alert:false});
    assert.equal(compareRanks([ok]).seven.length,1);
    for(const bad of [{chg:29.5},{th_ret:1.99},{flow:'둘다아님'},{flow:null},{over15:10},{turn:40},
                     {r5:50},{k_alert:true},{k_alert:0},{k_alert:null},{r5:null},{r5:NaN},{price:0},{cap:2999}]){
        assert.equal(compareRanks([{...ok,...bad}]).seven.length,0,JSON.stringify(bad));
    }
    assert.equal(compareRanks([{...ok,arr:'정배열',over15:88}]).seven.length,1);
    const a=candidate('000002',{amt_eok:710,th_ret:2}), b=candidate('000003',{th_ret:7,r5:null,picked:true,score:5});
    assert.deepEqual(compareRanks([ok,a]).seven.map(r=>r.code),['000002','000001']);
    const absent=compareRanks([ok,a,b]);
    assert.equal(absent.pending,true);
    assert.equal(absent.seven.length,0);
    assert.equal(absent.v5.length,1);
    assert.equal(absent.common.length,0);
});
test('지난 정기 자료와 당일 갱신을 날짜별로 구분하고 미리보기와 미래 신호를 빼고 비교한다',()=>{
    const older={...day,date:'2026-12-29',time:'15:08:55'}, previous={...older,date:'2026-12-28',time:'15:07:32'};
    const preview={...day,preview:true,time:'16:12:00'}, future={...day,time:'15:15:30'};
    assert.deepEqual(rankDates([previous,older,future],preview,now),[older,previous]);
    assert.deepEqual(rankDates([older,preview],day,now),[day,older]);
    const recent={...day,time:'15:09:59',rows:[candidate('000001')]};
    assert.deepEqual(rankDates([day],recent,now),[recent]);
    assert.deepEqual(rankDates([recent],day,now),[recent]);
    assert.deepEqual(rankDates([],preview,now),[]);
    assert.deepEqual(rankDates([older],{...day,time:'15:07:00'},now),[older]);
});
test('더블컨펌은 기존 가점 태그를 따라 한 번만 표시하고 V5는 건드리지 않는다',()=>{
    const before=JSON.stringify([day,feed]);
    const hit=code=>matchSignals(day,code,now,feed,[]);
    assert.deepEqual(hit('000101'),{label:'4중 컨펌',double:true,pair:'내 조건식 + AI 종가',values:['분홍봉','내 조건식 97점','AI 종가 92점','AI 스윙 82점']});
    assert.equal(hit('000103').pair,'내 조건식 + AI 스윙');
    assert.deepEqual(hit('000102'),{label:'4중 컨펌',double:false,pair:'',values:['분홍봉','내 조건식 71점','돌파 83점','눌림 0점']});
    assert.equal(hit('000104').double,false);
    assert.equal(hit('000105').double,false);
    assert.equal(JSON.stringify([day,feed]),before);
});
test('이전 날짜, 갱신 전, 미래, 미리보기, 잘못된 코드에서 새로운 겹침을 만들지 않는다',()=>{
    const match=(d,s=feed,c='000101')=>matchSignals(d,c,now,s,history);
    for(const d of [{...day,preview:true},{...day,time:'15:11:00'},{...day,time:'15:07:57'}])assert.equal(match(d),null);
    for(const s of [{...feed,date:'2027-01-03'},{...feed,time:'15:08:01'},{...feed,time:'16:10:00'},{}])assert.equal(match(day,s),null);
    assert.equal(match(day,feed,'__proto__'),null);
    assert.equal(match(day,feed,'003000'),null);
});
test('지난 정기 기록은 저장된 표시를 따르고 미보관 점수와 탈락 종목은 추가하지 않는다',()=>{
    const d={...day,date:history[0].date,time:'15:08:43'};
    const hit=c=>matchSignals(d,c,now,feed,history);
    assert.deepEqual(hit('000101'),{label:'3중 컨펌',double:true,pair:'내 조건식 + AI 종가',values:['분홍봉','내 조건식 97점','AI 종가 점수 미보관']});
    assert.equal(hit('000102').label,'3중 컨펌');
    assert.deepEqual(matchSignals(d,'000102',now,feed,[{...history[0],rows:[{code:'000102',pink:3,cond:71,double:false}]}]),
        {label:'2중 컨펌',double:false,pair:'',values:['분홍봉','내 조건식 71점']});
    const confirmed=matchSignals(d,'000102',now,feed,[{...history[0],rows:[{code:'000102',pink:3,cond:97,ai:87,double:true}]}]);
    assert.equal(confirmed.label,'3중 컨펌');
    assert.equal(confirmed.values.filter(s=>s.includes('종가')).length,1);
    assert.equal(hit('000102').double,false);
    assert.equal(matchSignals({...d,preview:true},'000101',now,feed,history),null);
    assert.equal(matchSignals({...d,time:'15:09:36'},'000101',now,feed,history),null);
    assert.deepEqual(priorSignals({...day,preview:true},now,history).rows.map(r=>r.code),['000101','000102']);
    assert.equal(priorSignals(day,now,history),null);
    assert.equal(priorSignals(d,now,history),null);
    const preview={...d,preview:true,time:'16:07:00'};
    assert.equal(priorSignals(preview,d.date+'T15:29:00',history),null);
    assert.equal(priorSignals(preview,d.date+'T16:08:00',history).date,d.date);
    const watched={...feed,items:{'000100':{condition:70,watch:['종가 관망']}}};
    assert.deepEqual(matchSignals(day,'000100',now,watched,history).watch,['종가 관망']);
});
test('첫 화면은 7조건만 통과한 종목, 수동 1위와 V5를 종목별로 한 번씩 보여준다',()=>{
    const next={...day,rows:[candidate('000101',{picked:true,score:3,th_ret:7}),
        candidate('000102',{picked:true,score:2,turn:41}),candidate('000103',{th_ret:5}),
        {...candidate('000104',{turn:55}),manual:row('000104',{over15:13}).manual}]};
    next.rows.slice(0,3).forEach(r=>r.manual=row(r.code,{chg:4}).manual);
    const original=JSON.stringify(next);
    const view=homeSummary([],next,now,feed,[],day.date);
    assert.equal(view.phase,'live');
    assert.deepEqual(view.rows.map(r=>r.code),['000104','000101','000103','000102']);
    assert.equal(view.rows[0].manualStatus,'hold');
    assert.deepEqual(view.rows.map(r=>[r.seven,r.v5,r.common]),[[0,0,false],[1,1,true],[2,0,false],[0,2,false]]);
    assert.equal(view.rows[1].match.label,'4중 컨펌');
    assert.equal(view.rows[1].score,3);
    assert.equal(JSON.stringify(next),original);
});
test('마감 미리보기는 따로 접고 최신 정기 신호에만 3중·2중 및 출처를 표시한다',()=>{
    const past={date:history[0].date,time:'15:08:07',rows:[
        candidate('000101',{picked:true,score:3}),candidate('000102',{picked:true,turn:43,score:2})]};
    const preview={...day,date:'2026-12-30',preview:true,time:'15:45:00',rows:[candidate('000999',{picked:true,score:4})]};
    assert.equal(homeSummary([past],{...preview,date:day.date},now,feed,history,day.date).preview,null);
    const a=homeSummary([past],preview,now,feed,history,day.date);
    assert.equal(a.phase,'past');
    assert.equal(a.day.date,'2026-12-29');
    assert.equal(a.rows.length,2);
    assert.deepEqual(a.rows[0].match.values,['분홍봉','내 조건식 97점','AI 종가 점수 미보관']);
    assert.equal(a.rows[0].badge,'3중 컨펌');
    assert.equal(a.preview.rows[0].code,'000999');
    assert.equal(homeSummary([],preview,now,feed,history,day.date).rows.length,0);
    const only=homeSummary([past],preview,now,feed,[{...history[0],rows:[{code:'000101',pink:3,ai:null,cond:null}]}],day.date);
    assert.deepEqual(only.rows.map(r=>r.badge),['분홍봉 단독','대조 미확인']);
    assert.equal(homeSummary([past],null,now,feed,[],day.date).rows[0].badge,'대조 미확인');
});
test('실시간 빈 신호와 대조 전 명단은 과거 신호나 단독으로 오인하지 않는다',()=>{
    const signal={...day,rows:[candidate('000144',{picked:true,score:2})]};
    const show=s=>homeSummary([],signal,now,s,[],day.date).rows[0].badge;
    assert.equal(show({...feed,time:'15:08:07'}),'대조 대기');
    assert.equal(show({...feed,hts:'15:06',time:'15:10:00'}),'분홍봉 단독');
    assert.equal(show({...feed,hts:''}),'대조 대기');
    assert.equal(homeSummary([signal],{...day,time:'15:09:55'},now,feed,[],day.date).rows.length,0);
    assert.equal(homeSummary([],null,now,feed,[],day.date).phase,'wait');
    const pending={...signal,rows:[{...signal.rows[0],r5:undefined}]};
    const hold=homeSummary([],pending,now,feed,[],day.date);
    assert.equal(hold.pending,true);
    assert.deepEqual(hold.rows.map(r=>[r.v5,r.seven,r.common]),[[1,0,false]]);
});
test('자동 후보는 정기판과 날짜가 같은 출처만 합치고 분홍봉 순위를 두 번 세지 않는다',()=>{
    const d={...day,rows:[candidate('000104',{picked:true})]};
    const a=homeSummary([],d,now,feed,[],day.date);
    assert.deepEqual(planSources('000104','closing condition',day.date,feed,a,now),['분홍봉','내 조건식','AI 종가']);
    assert.deepEqual(planSources('000104','condition','2027-01-03',feed,a,now),['내 조건식']);
    assert.deepEqual(planSources('000104','closing',day.date,{...feed,time:'15:11:00'},a,now),['AI 종가']);
    assert.deepEqual(planSources('000104','closing',day.date,feed,{...a,phase:'past'},now),['내 조건식','AI 종가']);
    assert.deepEqual(planSources('000101','condition',day.date,feed,a,now),['내 조건식','AI 종가','AI 스윙']);
});
test('수동 우선 목록은 수동 1위와 V5 통과를 한 줄로 합친다',()=>{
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
