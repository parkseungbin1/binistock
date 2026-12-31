"""화면 표시를 위한 공개 자료 및 원본 보존 계약."""
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.dashboard_view import attach_dashboard, build_comparisons


class DashboardViewTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.data = Path(folder.name)
        self.day = '2026-12-29'
        self.pink = {'date': self.day, 'time': '15:08:01', 'rows': [
            {'code': '0015S0', 'name': '가</script>나', 'score': 3, 'picked': True,
             'ret': 214, 'secret_field': '비공개'},
            {'code': '000020', 'name': '다', 'score': 2, 'picked': False, 'reason': '위험'},
        ]}
        self.closing = {'date': self.day, 'picks': [
            {'code': '000030', 'name': '라', 'score': 90, 'pnl': 2},
        ]}
        self.cond = {'date': self.day, 'picks': [
            {'code': '0015S0', 'name': '가', 'score': 97, 'is_double_confirmed': True},
            {'code': '000030', 'name': '라', 'score': 92, 'is_double_confirmed': False},
        ]}
        self.save('pink_signals', {'days': [self.pink]})
        self.save('betting_track_record', {'history': [self.closing]})
        self.save('condition_track_record', {'history': [self.cond]})

    def save(self, name, obj):
        (self.data / (name + '.json')).write_text(
            json.dumps(obj, ensure_ascii=False), encoding='utf-8')

    def test_codes_and_flags_without_lookahead(self):
        group, = build_comparisons(self.data)
        x, y, z = group['rows']
        self.assertEqual((x['code'], x['pink'], x['cond']), ('0015S0', 3, 97))
        self.assertIsNone(x['ai'])
        self.assertIs(x['double'], True)
        self.assertIs(y['pass'], False)
        self.assertEqual(y['why'], '위험')
        self.assertEqual((z['ai'], z['cond'], z['double']), (90, 92, False))
        self.assertIsNone(z['pass'])
        self.assertFalse({'ret', 'pnl', 'secret_field'} & set(x.keys() | z.keys()))

    def test_preview_or_different_date_never_joins(self):
        other = dict(self.pink, date='2026-12-28')
        self.save('pink_signals', {'days': [dict(self.pink, preview=True), other]})
        self.assertEqual(build_comparisons(self.data), [])

    def test_distinct_history_dates_and_empty_files(self):
        yesterday = {'date': '2026-12-28'}
        for name, key, v in [('pink_signals', 'days', self.pink),
                             ('condition_track_record', 'history', self.cond),
                             ('betting_track_record', 'history', self.closing)]:
            self.save(name, {key: [dict(v, **yesterday), v]})
        self.assertEqual([r['date'] for r in build_comparisons(self.data)],
                         [self.day, yesterday['date']])
        (self.data / 'pink_signals.json').write_text('{', encoding='utf-8')
        self.assertEqual(build_comparisons(self.data), [])
        with tempfile.TemporaryDirectory() as root:
            self.assertEqual(build_comparisons(Path(root)), [])

    def test_original_cards_and_scripts_are_not_rewritten(self):
        prefix = '<html><head></head><body><b data-code="0015S0">가</b><script>let t=1;</script>'
        doc = attach_dashboard(prefix + '</body></html>', self.data)
        self.assertTrue(doc.startswith(prefix))
        self.assertEqual(doc.count('id="dashboard-view"'), 1)
        self.assertIn('id="dashboard-design"', doc)
        self.assertNotIn('가</script>나', doc)
        self.assertNotIn('비공개', doc)
        for removed in ('__sandboxMemory', '__viewConfig', '__notice(', 'window.fetch=', 'fromPreview'):
            self.assertNotIn(removed, doc)
        self.assertTrue(doc.endswith('</body></html>'))

    def test_generated_page_and_refresh_use_same_view(self):
        page = (ROOT / 'generate_web.py').read_text(encoding='utf-8')
        live = (ROOT / 'src/live_view.js').read_text(encoding='utf-8')
        self.assertIn('html = attach_dashboard(html,', page)
        self.assertIn('dataset.view', live)
        self.assertIn('marketSnapshot', live)


if __name__ == '__main__':
    unittest.main()
