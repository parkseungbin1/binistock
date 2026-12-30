"""분홍봉 표시 및 기존 봇 카드 분리 검사. 네트워크 호출 없음."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.pink_view import render


class TabTest(unittest.TestCase):
    def sample(self):
        days = [dict(date='2026-12-30', time='16:07:22', preview=True, count=252,
                     top=[[1,'A&B',7.803]], rows=[
                         dict(name='ABC <우>',code='123456',picked=True,score=2,price=5100,chg=6,
                              plus=['쌍끌이'], minus=['외인선물매도'], ff_day=-8773,
                              theme='엔터', th_rank=36, th_ret=4.84, th_all=5.78),
                         dict(name='대기', code='450080',picked=False,score=1,reason='기준 2점 미달')])]
        return dict(days=days)

    def test_display(self):
        html=render(self.sample())
        for item in ['ABC &lt;우&gt;', 'A&amp;B', '기준 2점 미달','V5 2점','8,773계약','36위','252개','본인 제외','미리보기','16:07']:
            self.assertIn(item, html)
        for item in ['<우>', 'class="rec-card ', 'class="rec-score-badge"', 'class="rec-code"', 'class="rec-price"']:
            self.assertNotIn(item, html)

    def test_empty_and_no_pick(self):
        self.assertIn('기록이 없습니다',render({}))
        state = self.sample()
        state['days'][0].update(rows=[],preview=False)
        self.assertIn('통과 종목 없음',render(state))
        self.assertIn('A&amp;B',render(state))

    def test_rejected_explanation(self):
        state = self.sample()
        state['days'][0]['rows'][1].update(miss=['공시없음','지수상승','고점돌파'],
                                          d_known=3, limit_notices=3, hi250=-55.12)
        html=render(state)
        for item in ['최근 7일 공시 있음', '지수 상승 조건 미달', '고점 돌파 조건 미달',
                     '주식선물 상승 제한폭 안내 3건 포함','-55.12%']:
            self.assertIn(item, html)

    def test_page_links(self):
        txt = (Path(__file__).resolve().parents[1]/'generate_web.py').read_text(encoding='utf-8')
        self.assertEqual(txt.count('data-track="pink" onclick='),2)
        self.assertIn('id="rec-pink-container"',txt)
        self.assertIn('#tab-pink',txt)
        self.assertIn("window.addEventListener('pageshow'", txt)
        self.assertIn("document.fonts.ready", txt)
        # 하단 메뉴 HTML이 스크립트 뒤에 있으므로 처음 탭 선택은 DOM 완성 후 실행한다.
        self.assertIn("document.addEventListener('DOMContentLoaded', openPinkLink", txt)

    def test_main_menu_order(self):
        import re
        txt = (Path(__file__).resolve().parents[1]/'generate_web.py').read_text(encoding='utf-8')
        for selector in ('<div class="nav-primary-grid">','<nav class="mobile-bottom-nav"'):
            menu = txt.split(selector,1)[1].split('</nav>',1)[0]
            self.assertEqual(re.findall('data-track="([^"]+)"',menu)[:3],['closing','swing','pink'])
        self.assertIn('tone-pink',txt)


if __name__ == '__main__':
    unittest.main()
