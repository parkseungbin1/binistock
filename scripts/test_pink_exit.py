"""분홍봉 매도 안내에 쓰이는 시세, 거래일, 공개 필드 검사."""
from datetime import datetime, timezone, timedelta
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from bs4 import BeautifulSoup

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src import pink_exit
from src.pink_view import render

KST = timezone(timedelta(hours=9))


def clock(s):
    return datetime.fromisoformat(s).replace(tzinfo=KST)


def day(date='2026-12-29', **extra):
    return dict(date=date, time='15:08:30', rows=[
        dict(code='059090', name='가</script>나', picked=False, account='숨김',
             manual={'at':'1507', 'gap':3.0, 'price':1030, 'avg':1000, 'private':'숨김'})], **extra)


class ExitPanel(unittest.TestCase):
    def test_dated_exit_modes_are_isolated_from_buy_cards(self):
        items = [day()]
        p = pink_exit.snapshot(items, clock('2027-01-02T14:00'))
        html = BeautifulSoup(render(dict(days=items), exit_data=p), 'html.parser')
        self.assertEqual([v.get('value') for v in html.select('#px-mode option')], ['base', 'nx', 'am', 'legacy'])
        self.assertEqual(len(html.select('#pink-exit select#px-date[aria-label]')), 1)
        self.assertEqual(len(html.select('#pr-exit[aria-controls="pink-exit"]')), 1)
        self.assertFalse(html.select('#pink-exit .rec-card, #pink-exit [data-code]'))
        self.assertNotIn('숨김', str(html.select_one('#pink-exit-data')))
        self.assertIn('09:30', html.select_one('#px-guide').get_text())


    def test_regular_days_holiday_and_empty_view(self):
        seed=pink_exit.snapshot([day(), day('2026-12-30',preview=True)], clock('2027-01-01T12:33'))
        self.assertEqual(seed['asof'],'2026-12-30')
        self.assertNotIn('2026-12-31',seed['calendar'])
        self.assertNotIn('2027-01-01',seed['calendar'])
        i=seed['calendar'].index('2026-12-29')
        self.assertEqual(seed['calendar'][i+1:i+6],['2026-12-30','2027-01-04','2027-01-05','2027-01-06','2027-01-07'])
        self.assertEqual([r['date']for r in seed['signals']],['2026-12-29'])
        self.assertIn('id="pink-exit"',render({}))
        doc=BeautifulSoup(render({'days':[day()]}, exit_data=seed),'html.parser')
        self.assertEqual(len(doc.select('#pink-exit')),1)
        self.assertEqual(len(doc.select('button#px-jump[aria-controls="pink-exit"]')),1)
        self.assertEqual(len(doc.select('.pk-main .pk-stock')),1)
        self.assertNotIn('숨김',str(doc))
        obj=json.loads(doc.select_one('#pink-exit-data').string)
        self.assertEqual(obj['signals'][0]['name'],'가</script>나')
        self.assertFalse(doc.select('#pink-exit .rec-card, #pink-exit .rec-price'))
        self.assertEqual(obj['signals'][0]['gap'],3.0)
        self.assertFalse(obj['prices'])

    def test_no_future_preview_duplicates_or_malformed_inputs(self):
        bad=day()
        bad['rows']+=[bad['rows'][0].copy(),{'code':'../ABC','picked':False}]
        ds=[bad,day('2026-12-30',preview=True),day('2027-01-05'),day('2026-12-26')]
        self.assertEqual(pink_exit.snapshot(ds,clock('2027-01-01T10:00'))['signals'],[])
        at=day('2026-12-30')
        self.assertFalse(pink_exit.snapshot([at],clock('2026-12-30T15:07'))['signals'])
        at['rows'][0]['manual']['at']='1508'
        seed=pink_exit.snapshot([at],clock('2026-12-30T15:10'))
        self.assertIsNone(seed['signals'][0]['gap'])
        self.assertEqual(seed['asof'],'2026-12-29')

    def test_quote_extract_closed_krx_only(self):
        stamp=lambda s:int(clock(s).timestamp())
        obj=dict(meta=dict(currency='KRW',symbol='059090.KQ',exchangeTimezoneName='Asia/Seoul',
                           regularMarketTime=stamp('2026-12-30T15:30')),
                 timestamp=[stamp('2026-12-29T09:00'),stamp('2026-12-30T09:00')],
                 indicators=dict(quote=[dict(high=[21050,20400],close=[20700,20350],volume=[355,678])]))
        self.assertEqual(pink_exit.daily(obj,'059090.KQ','2026-12-29'),{'2026-12-29':[20700,21050]})
        self.assertEqual(pink_exit.daily(obj,'059090.KQ','2026-12-30')['2026-12-30'],[20350,20400])
        self.assertFalse(pink_exit.daily(obj,'059090.KS','2026-12-30'))
        obj['meta']['regularMarketTime']=stamp('2026-12-30T15:20')
        self.assertNotIn('2026-12-30',pink_exit.daily(obj,'059090.KQ','2026-12-30'))
        obj['indicators']['quote'][0]['volume'][0]=0
        self.assertFalse(pink_exit.daily(obj,'059090.KQ','2026-12-30'))

    def test_persist_only_valid_prices_and_skip_buy_window(self):
        calls=[]
        def read(c,cutoff,deadline):
            calls.append(c)
            return {'2026-12-28':[19000,19100],'2026-12-29':[20700,21050],
                    '2026-12-30':[20350,20400],'2027-01-04':[25000,25100],'bad':[1,2]}
        with TemporaryDirectory() as path:
            f=Path(path)/'prices.json'
            ds=[day(),day('2026-12-28')]
            a=pink_exit.snapshot(ds,clock('2026-12-30T15:10'),reader=read,cache=f)
            self.assertFalse(a['prices'])
            self.assertFalse(calls)
            a=pink_exit.snapshot(ds,clock('2026-12-30T16:10'),reader=read,cache=f)
            self.assertEqual(calls,['059090'])
            self.assertEqual(sorted(a['prices']['059090']),['2026-12-28','2026-12-29','2026-12-30'])
            self.assertNotIn('매수',f.read_text(encoding='utf8'))
            self.assertNotIn('name',f.read_text(encoding='utf8'))
            def down(*_):
                raise OSError('연결 실패')
            b=pink_exit.snapshot(ds,clock('2027-01-04T16:00'),reader=down,cache=f)
            self.assertEqual(a['prices'],b['prices'])
            self.assertEqual(b['asof'],'2027-01-04')
            self.assertFalse(list(Path(path).glob('*.tmp')))


if __name__=='__main__':
    unittest.main()
