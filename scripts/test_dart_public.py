"""정기판에서 만든 공개용 흑자 판정과 실적 일정을 키 없는 임시 프로세스에서 재사용."""
import os
import sys
import unittest
import json
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import Mock, patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from src import dart_public as dp, recommender as rec, swing_filters as sf


class PublicTests(unittest.TestCase):
    def setUp(self):
        self.now=datetime(2026,12,30,15,20,tzinfo=rec.KST)
        self.codes={'000001':'00000012','000002':'00000013','000003':'00000014'}
        for p in [patch.dict(os.environ,DART_API_KEY='not-for-output'),
                  patch.object(rec,'_DART_CORP_CODE_MAP',self.codes),patch.object(rec,'_PROFIT_VERIFIED',{'000001':False}),
                  patch.object(rec,'_DART_UNIVERSE',list(self.codes)),patch.object(rec,'_SHARED_PROFIT',{}),
                  patch.object(sf,'_earn_cache',{'20261230_5':{'000002':['20260102']}})]:
            p.start()
            self.addCleanup(p.stop)

    @staticmethod
    def rows(c,amount):
        return [{'stock_code':c,'fs_div':'OFS','account_nm':'영업이익','thstrm_amount':'-5'},
                {'stock_code':c,'fs_div':'CFS','account_nm':'영업이익','thstrm_add_amount':amount}]
    @patch('requests.get')
    def test_later_report_and_round_trip(self,get):
        get.side_effect=[Mock(status_code=200,json=lambda:{'status':'000','list':self.rows('000002','1,200')}),
                         Mock(status_code=200,json=lambda:{'status':'000','list':self.rows('000003','0')})]
        data=dp.export(rec,self.now)
        self.assertEqual(get.call_count,2)
        self.assertNotIn('not-for-output',json.dumps(data))
        self.assertNotIn('1,200',json.dumps(data))
        self.assertEqual(data['positive'],{'000001':False,'000002':True,'000003':False})
        os.environ.pop('DART_API_KEY')
        sf._earn_cache.clear()
        rec._PROFIT_VERIFIED.clear()
        self.assertTrue(dp.install(rec,data,self.now+timedelta(minutes=10)))
        self.assertFalse(rec.is_swing_operating_profit_positive('000001',self.now))
        self.assertTrue(rec.is_swing_operating_profit_positive('000002',self.now))
        self.assertTrue(rec.profit_verified('000002'))
        self.assertTrue(rec.is_swing_operating_profit_positive('000004',self.now))
        self.assertIsNone(rec.profit_verified('000004'))
        self.assertEqual(sf.fetch_last_year_earnings('20261230'),{'000002':['20260102']})
        self.assertTrue(rec.is_swing_operating_profit_positive('000001',self.now+timedelta(days=1)))

    @patch('requests.get')
    def test_stale_future_partial_and_malformed(self,get):
        get.return_value=Mock(status_code=200,json=lambda:{'status':'020'})
        data=dp.export(rec,self.now)
        self.assertEqual(get.call_count,1)
        self.assertEqual(data['positive'],{'000001':False})
        for d in [-1,1]:
            self.assertFalse(dp.install(rec,data,self.now+timedelta(days=d)))
        self.assertFalse(dp.install(rec,data,self.now-timedelta(minutes=20)))
        for bad in (dict(data,positive={'000001':'false'}),dict(data,earnings={'000001':['secret']}),{},None):
            self.assertFalse(dp.install(rec,bad,self.now))
        self.assertFalse(rec._SHARED_PROFIT)

    @patch('requests.get')
    def test_local_failure_does_not_erase_confirmed_answer(self,get):
        get.side_effect=OSError('not-for-output')
        data=dp.export(rec,self.now)
        self.assertEqual(data['positive'],{'000001':False})
        self.assertNotIn('not-for-output',json.dumps(data))
        self.assertNotIn('000002',data['positive'])

    @patch('requests.get')
    def test_partial_timeout_and_multi_batch(self,get):
        for i in range(4,154):
            self.codes[f'{i:06d}']=f'{i+2000:08d}'
        rec._DART_UNIVERSE[:]=list(self.codes)
        def response(url,params,timeout):
            batch=params['corp_code'].split(',')
            self.assertLessEqual(len(batch),100)
            if self.codes['000002'] in batch:
                raise TimeoutError('public feed failure')
            rev={v:k for k,v in self.codes.items()}
            return Mock(status_code=200,json=lambda:{'status':'000','list':sum((self.rows(rev[c],'3') for c in batch),[])})
        get.side_effect=response
        data=dp.export(rec,self.now)
        self.assertIs(data['positive'].get('000153'),True)
        self.assertNotIn('000002',data['positive'])
        self.assertLessEqual(get.call_count,10)

if __name__=='__main__':
    unittest.main()
