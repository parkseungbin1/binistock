import unittest
from unittest.mock import Mock
from dart_history import extract,collect,periods,Limit,query


def row(c, v, fs='CFS'):
    return dict(stock_code=c,corp_code='00'+c,account_nm='영업이익',fs_div=fs,thstrm_add_amount=v,
                thstrm_amount='7000',rcept_no='20251114000123',bsns_year='2025',reprt_code='11014')


class History(unittest.TestCase):
    def test_report_date(self):
        self.assertIn((2024,'11014'),periods)
        self.assertIn((2023,'11011'),periods)
        u='000123'
        result=extract([row(u,'22','OFS'),row(u,'-1,025'),row('000999','31')],{u:'00'+u},2025,'11014')
        self.assertEqual(result,{u:(-1025,'20251114','CFS')})
        self.assertEqual(extract([row(u,'0')],{u:'00'+u},2025,'11014')[u][0],0)
        self.assertFalse(extract([row(u,'1')],{u:'00'+u},2024,'11014'))

    def test_partial(self):
        codes={f'{n:06d}':f'{n:08d}' for n in range(118)}
        def fetch(batch,y,r):
            self.assertLessEqual(len(batch),100)
            if '000001' in batch:raise TimeoutError()
            return [row('000117','50')]
        j=collect(codes,fetch,[(2025,'11014')])
        self.assertEqual(j['000117|2025|11014'],50)
        self.assertEqual(j['_filed']['000117|2025|11014'],'20251114')
        self.assertNotIn('000001|2025|11014',j)
        self.assertTrue(j['_failed'])

    def test_no_retry_on_limit(self):
        m=Mock(return_value=Mock(status_code=200,json=lambda:{'status':'020'}))
        with self.assertRaises(Limit):
            query({'000111':'00000111'},2025,'11014','dummy',m)
        self.assertEqual(m.call_count,1)
if __name__=='__main__':unittest.main()
