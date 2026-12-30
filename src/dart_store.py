"""집 PC의 읽기 전용 추천에 쓰는 OpenDART 결과 저장소. 환경변수가 없으면 원래 조회 경로."""
from contextlib import closing, contextmanager
from datetime import datetime, timedelta, timezone
import json
import os
import sqlite3
import time

MAX_CALLS = 500  # 10분 조회 프로세스만의 일일 상한. 정기판과 봇의 조회 여유를 둔다.
KST = timezone(timedelta(hours=9))


def enabled():
    return bool(os.environ.get('BINISTOCK_DART_CACHE'))


@contextmanager
def _db():
    with closing(sqlite3.connect(os.environ['BINISTOCK_DART_CACHE'], timeout=2)) as db:
        with db:
            db.execute('CREATE TABLE IF NOT EXISTS results (id TEXT PRIMARY KEY, value TEXT, expires REAL)')
            db.execute('CREATE TABLE IF NOT EXISTS calls (day TEXT PRIMARY KEY, used INTEGER)')
            yield db


def lookup(key):
    if enabled():
        try:
            with _db() as db:
                row = db.execute('SELECT value FROM results WHERE id=? AND expires>?', (key, time.time())).fetchone()
                if row:
                    return True, json.loads(row[0])
        except (ValueError, sqlite3.Error):
            pass
    return False, None


def save(key, value, ttl):
    if enabled():
        try:
            with _db() as db:
                now = time.time()
                db.execute('DELETE FROM results WHERE expires<=?', (now,))
                db.execute('INSERT OR REPLACE INTO results VALUES(?,?,?)', (key, json.dumps(value), now + ttl))
        except sqlite3.Error:
            pass  # 방금 받은 정상 응답은 그대로 쓸 수 있다.


def reserve(stop=False):
    """요청 직전 한 번씩 계산. 기록 실패 또는 한도 도달 시 새 요청을 보류한다."""
    if not enabled():
        return
    day = datetime.now(KST).strftime('%Y%m%d')
    try:
        with _db() as db:
            db.execute('INSERT OR IGNORE INTO calls VALUES(?,0)', (day,))
            if stop:
                db.execute('UPDATE calls SET used=? WHERE day=?', (MAX_CALLS,day))
            elif db.execute('UPDATE calls SET used=used+1 WHERE day=? AND used<?', (day,MAX_CALLS)).rowcount != 1:
                raise ValueError('OpenDART 일일 조회 보류')
    except sqlite3.Error:
        raise ValueError('OpenDART 조회 횟수 기록 불가') from None


def check_limit(status):
    if enabled() and str(status) in ('020', '429'):
        reserve(stop=True)
        raise ValueError('OpenDART 한도 도달')
