from pathlib import Path
import sys
import unittest
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from src.pink_view import build_top_theme


class TopThemeView(unittest.TestCase):
    def test_card_isolated_and_escaped(self):
        data=dict(date='2026-12-30',count=1,hits=1,top=[[1,'A',1]],rows=[{'name':'</script><script>oops'}])
        s=build_top_theme(data)
        self.assertIn('pink-top-panel',s)
        self.assertNotIn('</script><script>oops',s)
        self.assertNotIn('class="rec-card',s)
        self.assertIn('signals/pink_top10.json',s)
        self.assertIn('textContent',s)
        self.assertNotIn('innerHTML',s)

    def test_link_and_fallback(self):
        source=(ROOT/'generate_web.py').read_text(encoding='utf-8')
        self.assertIn('#tab-pink-top10',source)
        self.assertIn('build_top_theme()',source)
        self.assertIn('상위 테마',build_top_theme({}))
        self.assertIn('5분봉',build_top_theme({}))


if __name__=='__main__':
    unittest.main()
