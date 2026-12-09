"""
설정 관리
"""
import os
from dotenv import load_dotenv

# .env 파일 로드
load_dotenv()


class Config:
    """기본 설정"""
    
    # 텔레그램 설정
    TELEGRAM_BOT_TOKEN = os.getenv('TELEGRAM_BOT_TOKEN', '')
    TELEGRAM_CHAT_ID = os.getenv('TELEGRAM_CHAT_ID', '')
    
    # 스케줄링 설정
    SCHEDULE_HOUR = int(os.getenv('SCHEDULE_HOUR', '7'))
    SCHEDULE_MINUTE = int(os.getenv('SCHEDULE_MINUTE', '0'))

    # 날씨 설정
    WEATHER_CITY = os.getenv('WEATHER_CITY', '서울')
    WEATHER_LATITUDE = float(os.getenv('WEATHER_LATITUDE', '37.5665'))
    WEATHER_LONGITUDE = float(os.getenv('WEATHER_LONGITUDE', '126.9780'))
    WEATHER_TIMEZONE = os.getenv('WEATHER_TIMEZONE', 'Asia/Seoul')
    
    # 로깅 설정
    LOG_LEVEL = os.getenv('LOG_LEVEL', 'INFO')
    LOG_FILE = os.getenv('LOG_FILE', 'economic_calendar.log')
    
    # 크롤링 관련
    USER_AGENT = os.getenv('USER_AGENT', 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36')
    
    # 데이터 조회 기간 (일)
    DATA_DAYS = int(os.getenv('DATA_DAYS', '7'))
    
    @classmethod
    def validate(cls):
        """필수 설정값 검증"""
        if not cls.TELEGRAM_BOT_TOKEN:
            raise ValueError("TELEGRAM_BOT_TOKEN이 설정되지 않았습니다")
        if not cls.TELEGRAM_CHAT_ID:
            raise ValueError("TELEGRAM_CHAT_ID가 설정되지 않았습니다")
        return True


class DevelopmentConfig(Config):
    """개발 환경 설정"""
    DEBUG = True
    LOG_LEVEL = 'DEBUG'


class ProductionConfig(Config):
    """운영 환경 설정"""
    DEBUG = False
    LOG_LEVEL = 'INFO'


def get_config(env='development'):
    """
    환경에 따른 설정 객체 반환
    
    Args:
        env (str): 환경 ('development' 또는 'production')
    
    Returns:
        Config: 설정 객체
    """
    if env == 'production':
        return ProductionConfig
    return DevelopmentConfig


# KRX 평일 휴장일 (주말 제외). 매매봇 kiwoom-auto-trader/config.py KRX_HOLIDAYS와 동일하게 유지
# 2027년은 우주항공청 월력요항 기준 확정분만 등록 — 05-03(노동절 대체)·07-19(제헌절 대체)는 KRX 공식 공고 확인 후 추가
KRX_HOLIDAYS = {
    '2026-12-25', '2026-12-31',
    '2027-01-01', '2027-02-08', '2027-02-09', '2027-03-01', '2027-05-05', '2027-05-13',
    '2027-08-16', '2027-09-14', '2027-09-15', '2027-09-16', '2027-10-04', '2027-10-11',
    '2027-12-27', '2027-12-31',
}


def is_krx_holiday(d) -> bool:
    """날짜(datetime/date 또는 'YYYY-MM-DD')가 KRX 평일 휴장일인지 판정"""
    try:
        key = d if isinstance(d, str) else d.strftime('%Y-%m-%d')
        return key[:10] in KRX_HOLIDAYS
    except Exception:
        return False
