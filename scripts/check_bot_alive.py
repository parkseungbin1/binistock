"""봇 꺼짐 알림 (2026-12-12). GitHub Actions(bot-alive.yml)가 평일 15:40쯤 실행.
봇은 15:25 매수 판단 뒤 data/live_buys.json 을 올림(살 종목이 없어도, 암호화). 바깥의 updated_at(평문 시각)이
오늘 날짜가 아니면 = 봇이 꺼졌거나 자동매매가 꺼진 것 → 텔레그램. 주말·KRX 휴장일은 건너뜀. 회사 PC 윈도우 작업 없이 동작."""
import ast
import json
import os
import re
import sys
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def krx_holidays(root=ROOT):
    """src/config.py 의 KRX_HOLIDAYS 를 읽기만 함 (dotenv 등 import 없이)"""
    m = re.search(r'KRX_HOLIDAYS\s*=\s*(\{[^}]*\})', (root / 'src' / 'config.py').read_text(encoding='utf-8'))
    return set(ast.literal_eval(m.group(1))) if m else set()


def check(today, buys_path, holidays):
    """(보낼 메시지 또는 None, 사유)"""
    d = datetime.strptime(today, '%Y-%m-%d')
    if d.weekday() >= 5:
        return None, '주말'
    if today in holidays:
        return None, '휴장일'
    last = ''
    try:
        last = str(json.loads(Path(buys_path).read_text(encoding='utf-8')).get('updated_at') or '')
    except FileNotFoundError:
        last = ''
    except Exception as e:
        last = f'읽기 실패({str(e)[:40]})'
    if last.startswith(today):
        return None, f'정상 ({last})'
    msg = ("🚨 <b>[봇 꺼짐 의심]</b> 오늘 15:25 매수 판단 기록이 없습니다.\n"
           f"• 마지막 기록: {last or '없음'}\n"
           "• 봇이 꺼졌거나, 자동매매가 꺼져 있거나, 업로드가 실패했습니다.\n"
           "• <b>보유 종목이 있으면 내일 07:50 전에 봇을 꼭 켜세요</b> (아침 익절·시초가 매도·손절 감시).\n"
           "• 늦게 켜도 장중이면 어제 종가베팅 종목은 켜자마자 시장가로 정리됩니다.")
    return msg, '기록 없음'


def main():
    today = os.getenv('ALIVE_DATE') or datetime.now(timezone(timedelta(hours=9))).strftime('%Y-%m-%d')
    msg, why = check(today, ROOT / 'data' / 'live_buys.json', krx_holidays())
    sys.stdout.reconfigure(encoding='utf-8')
    print(f'{today}: {why}')
    if not msg:
        return
    token, chat = os.getenv('TELEGRAM_BOT_TOKEN', ''), os.getenv('TELEGRAM_CHAT_ID', '')
    if not (token and chat):
        print('[보내기 생략 — 토큰 없음]', msg[:80])
        return
    data = urllib.parse.urlencode(dict(chat_id=chat, text=msg, parse_mode='HTML')).encode()
    with urllib.request.urlopen(f'https://api.telegram.org/bot{token}/sendMessage', data=data, timeout=15) as resp:
        print('sent', resp.status)


if __name__ == '__main__':
    main()
