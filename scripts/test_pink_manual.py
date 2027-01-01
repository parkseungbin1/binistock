"""수동 검토는 정기 V5 분류, 봇의 카드, 이전 화면의 기록과 분리한다."""
import json
from pathlib import Path
import sys
import unittest
from bs4 import BeautifulSoup

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.pink_view import render


class ManualSection(unittest.TestCase):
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
