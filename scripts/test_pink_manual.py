"""수동 검토는 정기 V5 분류, 봇의 카드, 이전 화면의 기록과 분리한다."""
import json
from pathlib import Path
import sys
import unittest
from bs4 import BeautifulSoup

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.pink_view import render, render_pink_sources
from src.today_picks import build_today_plan, render_today_box_html


class ManualSection(unittest.TestCase):
    def test_bar_history_is_display_only_and_tied_to_exact_signal(self):
        def pick(time='15:08:55', price=37000, **kwargs):
            item = dict(code='475150', name='가상', picked=True, score=3, price=price, **kwargs)
            day = dict(date='2026-12-29', time=time, rows=[item])
            doc = BeautifulSoup(render(dict(days=[day])), 'html.parser')
            self.assertIsNotNone(doc.select_one('dialog#pb-inspect'))
            return json.loads(doc.select_one('#pink-rank-data').string)[0]['rows'][0]
        row = pick()
        self.assertEqual(row['pinkBarHistory']['count'], 3)
        self.assertNotIn('pinkBarHistory', pick(time='15:08:54'))
        self.assertNotIn('pinkBarHistory', pick(price=36900))
        record = dict(row['pinkBarHistory'], qty=1, raw='비공개')
        self.assertEqual(pick(r5=5, pinkBarHistory=record)['pinkBarHistory'], row['pinkBarHistory'])
        for bad in (dict(code='000111'), dict(asof='2026-12-28'), dict(past=[['비공개']]),
                    dict(through='20261229'), dict(count=4)):
            result = pick(pinkBarHistory=dict(record, **bad))
            self.assertNotIn('pinkBarHistory', result)
            self.assertTrue(result['picked'])

    def test_today_rest_and_signal_labels(self):
        c = dict(code='000111',name='종목',score=90)
        plan=build_today_plan([c],[dict(c,score=93)],[],36)
        box=BeautifulSoup(render_today_box_html(plan,'갱신',today='2027-01-04'),'html.parser')
        row=box.select_one('.tp-row')
        self.assertEqual(row.get('data-tpkind'),'buy')
        self.assertEqual(row.get('data-tpsrc'),'closing condition')
        self.assertEqual(len(box.select('#tpf-mode')),1)
        self.assertEqual(len(box.select('#tp-pink #tpf-rows')),1)
        off=build_today_plan([],[],[],63,weekday=5,closing_ready=False)
        closed=BeautifulSoup(render_today_box_html(off,'갱신'),'html.parser')
        self.assertIn('주말 휴장',closed.select_one('#today-box').get_text())
        self.assertNotIn('확정됩니다',closed.select_one('.tp-cols').get_text())
        self.assertIn('95점',closed.select_one('.tp-off details').get_text())
        self.assertIsNotNone(closed.select_one('#tp-real-form'))
        self.assertIn('15:10',render_today_box_html(build_today_plan([],[],[],34,closing_ready=False),'갱신'))

    def test_regular_ranking_data_is_separate_and_public(self):
        row = dict(code='000111',name='가</script>나',picked=False,price=1000,score=1,
                   turn=23.6,r5=-2,arr='정배열',over15=12.7,th_ret=2.2,amt_eok=900,
                   flow='둘다',k_alert=False,cap=7800,chg=5,secret='비공개',qty=997733)
        regular = dict(date='2026-12-29',time='15:08:55',rows=[row])
        preview = dict(date='2026-12-30',time='16:07:22',preview=True,rows=[dict(row,score=4)])
        doc = BeautifulSoup(render(dict(days=[preview,regular])), 'html.parser')
        self.assertIsNotNone(doc.select_one('#pink-ranks'))
        self.assertEqual(len(doc.select('#pr-date')),1)
        days = json.loads(doc.select_one('#pink-rank-data').string)
        self.assertEqual([d['date'] for d in days], [regular['date']])
        r = days[0]['rows'][0]
        self.assertEqual((r['r5'], r['k_alert'], r['name']),(-2,False,'가</script>나'))
        self.assertFalse({'qty','secret','amount','seed'} & r.keys())
        self.assertFalse(doc.select('#pink-ranks .rec-card, #pink-ranks [data-code]'))
        self.assertIn('내 조건식',doc.get_text())
        self.assertIn('AI 종가',doc.get_text())
        self.assertIsNotNone(BeautifulSoup(render({}),'html.parser').select_one('#pink-ranks'))

    def test_pink_sources_allowlist_and_date(self):
        c = dict(code='000101', score=97, tags=['👑종가더블컨펌'], private='공개금지')
        def pack(closing_date='2027-01-04', hts_time='2027-01-04 15:05:30'):
            raw = render_pink_sources('2027-01-04 15:10:00 KST', closing_date, hts_time,
                [dict(c, score=90),dict(c, code='</script>')], [c], [dict(c, code='000102', score=0)],
                [dict(c, score=float('nan'))], [])
            self.assertNotIn('공개금지',raw)
            self.assertEqual(raw.count('</script>'),1)
            return json.loads(BeautifulSoup(raw,'html.parser').select_one('#pink-sources').string)
        p=pack()
        self.assertEqual(p,dict(date='2027-01-04',time='15:10:00',hts='15:05',items={
            '000101':dict(closing=90,condition=97,confirm='closing'),'000102':dict(swing=0)}))
        self.assertNotIn('closing',pack('2027-01-03')['items']['000101'])
        for when in ('',None,'2027-01-03 15:10:10','2027-01-04 17:10:11','미확인'):
            self.assertEqual(pack(hts_time=when)['items']['000101'],dict(closing=90))
        self.assertEqual(c['tags'],['👑종가더블컨펌'])

    def test_watch_does_not_make_a_new_buy(self):
        w=dict(code='000101',score=88,tags=['🌊스윙더블컨펌'])
        plan={'swing_rows':[dict(w,kind='blocked',status='미공개')]}
        html=render_pink_sources('2027-01-04 15:10:03 KST','2027-01-04','2027-01-04 15:09:51',
                                 [],[w],[w],[],[],plan)
        row=json.loads(BeautifulSoup(html,'html.parser').script.string)['items']['000101']
        self.assertEqual(row,dict(condition=88,swing=88,confirm='swing',watch=['스윙 관망']))
        self.assertNotIn('미공개',html)

    def test_today_priority_display_only(self):
        p=build_today_plan([dict(code='001234',name='종가',score=90)],[],[],30)
        page=BeautifulSoup(render_today_box_html(p,'확인',today='2027-01-04'),'html.parser')
        box=page.select_one('#today-box')
        lead=box.select_one('#tp-pink')
        self.assertIsNotNone(lead)
        self.assertIs(lead.find_next_sibling('div',class_='tp-cols'),box.select_one('.tp-cols'))
        self.assertFalse(lead.select('.tp-row, .rec-card, [data-tpcode], [data-code]'))
        self.assertEqual([e['data-tpcode'] for e in box.select('.tp-row')],['001234'])
        self.assertIn('분홍봉',lead.get_text())

    def test_shared_inputs_only_and_markup(self):
        trial=dict(nxt=True, alert=False,price=9800,chg=10.,high=-8.,over15=2.25,
                   gap=1.5,avg=9655.17,turnover=40000000,at='1507',private='미공개')
        day=dict(date='2026-12-30',time='15:09:40',rows=[
            dict(name='가</script>나',code='123456',picked=False,reason='기존 사유',manual=trial,seed=987654),
            dict(name='동행',code='000111',picked=True,score=2)])
        soup=BeautifulSoup(render(dict(days=[day])), 'html.parser')
        self.assertIsNotNone(soup.select_one('#pink-manual'))
        parsed=json.loads(soup.select_one('#pink-manual-data').string)
        self.assertEqual(parsed['rows'][0]['name'],'가</script>나')
        self.assertEqual(parsed['rows'][0]['manual']['gap'],1.5)
        self.assertEqual((parsed['rows'][1]['picked'],parsed['rows'][1]['score']),(True,2))
        self.assertNotIn('미공개', str(soup))
        self.assertNotIn('987654', str(soup))
        self.assertEqual(len(soup.select('.pk-main > .pk-stock')),2)
        self.assertEqual(len(soup.select('.pk-main > .pk-stock:not(.pk-out)')),1)
        self.assertFalse(soup.select('#pink-manual .rec-card, #pink-manual .rec-price'))
        self.assertIn('기존 사유',soup.get_text())
        self.assertIn('위쪽 매물',soup.get_text())
        self.assertIn('평균가 이격',soup.get_text())
        self.assertIn('2.25%',soup.get_text())
        self.assertIn('+1.50%',soup.get_text())

    def test_empty_and_past(self):
        self.assertIn('pink-manual',render({}))
        entry=dict(date='2026-12-30',time='16:07:22',preview=True,rows=[])
        doc=BeautifulSoup(render(dict(days=[entry])), 'html.parser')
        self.assertTrue(json.loads(doc.select_one('#pink-manual-data').string)['preview'])
        self.assertIn('미리보기',doc.get_text())

if __name__=='__main__':
    unittest.main()
