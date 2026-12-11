"""data/reminders.json 에서 오늘(한국 날짜) 날짜인 알림을 텔레그램으로 보냄. GitHub Actions(reminders.yml)가 매일 09시쯤 실행.
회사 PC에 윈도우 작업을 못 만들어서 2026-12-11 추가. 알림 추가 = reminders.json 에 {"date": "YYYY-MM-DD", "text": "..."} 한 줄."""
import json
import os
import sys
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
today = os.getenv('REMIND_DATE') or datetime.now(timezone(timedelta(hours=9))).strftime('%Y-%m-%d')
items = [r for r in json.loads((ROOT / 'data' / 'reminders.json').read_text(encoding='utf-8')) if r.get('date') == today]
token, chat = os.getenv('TELEGRAM_BOT_TOKEN', ''), os.getenv('TELEGRAM_CHAT_ID', '')
sys.stdout.reconfigure(encoding='utf-8')
print(f'{today}: 알림 {len(items)}개')
for r in items:
    if not (token and chat):
        print('[보내기 생략 — 토큰 없음]', r['text'][:80])
        continue
    data = urllib.parse.urlencode(dict(chat_id=chat, text=r['text'], parse_mode='HTML')).encode()
    with urllib.request.urlopen(f'https://api.telegram.org/bot{token}/sendMessage', data=data, timeout=15) as resp:
        print('sent', resp.status)
