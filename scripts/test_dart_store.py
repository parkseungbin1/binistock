"""OpenDART 결과 재사용과 실패 시 원래 필터 정책을 검증한다. 실제 요청 없음."""
import os
import sys
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import Mock, patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from src import dart_store as store, recommender as rec, swing_filters as sf


def response(status='000', amount='1,100'):
    r=Mock(status_code=200)
    r.json.return_value={'status':status,'list':[
        {'fs_div':'OFS','account_nm':'영업이익','thstrm_amount':'-2'},
        {'fs_div':'CFS','account_nm':'영업이익','thstrm_add_amount':amount,'thstrm_amount':'-1'}]}
    return r


class DartTests(unittest.TestCase):
    def test_profit_reason_follows_the_verified_result(self):
        for amount,ok,display in [(None,True,'미확인'),(12,True,'흑자 검증'),(0,False,'비흑자'),(-2,False,'비흑자')]:
            with self.subTest(amount=amount),patch.object(rec,'_fetch_dart_operating_profit',return_value=amount):
                self.assertEqual(rec.is_swing_operating_profit_positive('000001',self.day),ok)
                self.assertIn(display,rec._operating_profit_reason('000001'))
                if amount is None:
                    self.assertNotIn('흑자',rec._operating_profit_reason('000001'))

    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path=Path(tmp.name)/'test.sqlite3'
        env=patch.dict(os.environ,DART_API_KEY='test-not-a-real-api-key',BINISTOCK_DART_CACHE=str(self.path))
        env.start()
        self.addCleanup(env.stop)
        self.day=datetime(2026,12,30)
        sf._earn_cache.clear()
        self.addCleanup(sf._earn_cache.clear)
        codes=patch.object(rec,'_DART_CORP_CODE_MAP',{'000001':'00123456'})
        codes.start()
        self.addCleanup(codes.stop)

    @patch('requests.get')
    def test_success_persists_and_rolls_over(self, get):
        get.side_effect=[response(),response(amount='0'),response(amount='-20')]
        self.assertEqual(rec._fetch_dart_operating_profit('000001',self.day),1100)
        self.assertTrue(rec.is_swing_operating_profit_positive('000001',self.day))
        self.assertEqual(get.call_count,1)
        self.assertFalse(rec.is_swing_operating_profit_positive('000001',datetime(2026,12,31)))
        self.assertFalse(rec.is_swing_operating_profit_positive('000001',datetime(2026,8,16)))
        self.assertEqual(get.call_count,3)
        self.assertNotIn(b'test-not-a-real-api-key',self.path.read_bytes())

    @patch('requests.get')
    def test_failure_is_never_positive_evidence(self,get):
        get.side_effect=[OSError()]*3+[response(amount='-300')]
        self.assertTrue(rec.is_swing_operating_profit_positive('000001',self.day))
        self.assertIsNone(rec.profit_verified('000001'))
        self.assertFalse(rec.is_swing_operating_profit_positive('000001',self.day))
        self.assertFalse(rec.profit_verified('000001'))
        self.assertEqual(get.call_count,4)

    @patch('requests.get')
    def test_013_falls_back_and_retries_later(self,get):
        get.side_effect=[response('013'),response(),response(amount='-1')]
        with patch('time.time',return_value=100000):
            self.assertTrue(rec.is_swing_operating_profit_positive('000001',self.day))
            self.assertTrue(rec.is_swing_operating_profit_positive('000001',self.day))
            self.assertEqual(get.call_count,2)
        with patch('time.time',return_value=100000+1900):
            self.assertFalse(rec.is_swing_operating_profit_positive('000001',self.day))

    @patch('requests.get')
    def test_quota_stops_next_http_calls(self,get):
        get.return_value=response('020')
        for i in range(2):
            self.assertIsNone(rec._fetch_dart_operating_profit('000001',self.day))
        self.assertEqual(get.call_count,1)
        with patch.object(sf.closing_filters,'_get') as raw:
            with self.assertRaises(ValueError):
                sf.fetch_last_year_earnings('20261230')
            raw.assert_not_called()

    @patch('requests.get')
    def test_no_cache_keeps_original_path(self,get):
        os.environ.pop('BINISTOCK_DART_CACHE')
        get.return_value=response()
        for i in range(2):
            self.assertTrue(rec.is_swing_operating_profit_positive('000001',self.day))
        self.assertEqual(get.call_count,2)
        self.assertFalse(self.path.exists())

    @patch.object(sf.closing_filters,'_get')
    def test_earnings_full_pages_and_empty(self,raw):
        import json
        page=json.dumps({'status':'000','list':[{'report_nm':'잠정실적','stock_code':'000001','rcept_dt':'20251231'}],'total_page':2})
        raw.side_effect=[page,OSError(),page,'{"status":"000","total_page":2,"list":[]}','{"status":"013"}']
        with self.assertRaises(Exception):
            sf.fetch_last_year_earnings('20261230')
        for day,want in [('20261230',{'000001':['20251231']}),('20261231',{})]:
            for i in range(2):
                sf._earn_cache.clear()
                self.assertEqual(sf.fetch_last_year_earnings(day),want)
        self.assertEqual(raw.call_count,5)

    def test_calls_and_expiry(self):
        with patch.object(store,'MAX_CALLS',2):
            store.reserve()
            store.reserve()
            with self.assertRaises(ValueError):
                store.reserve()
        with patch('time.time',return_value=150):
            store.save('k',0,60)
            self.assertEqual(store.lookup('k'),(True,0))
        with patch('time.time',return_value=210):
            self.assertEqual(store.lookup('k'),(False,None))

if __name__=='__main__':
    unittest.main()
