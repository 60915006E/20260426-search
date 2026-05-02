import os
from datetime import timedelta

class Config:
    # 唯讀原始資料庫 (DATA_DB) 連線字串
    DATA_DB_URI = os.environ.get('DATA_DB_URI', 'data_user/password@localhost:1521/XEPDB1')
    
    # SYSTEM_DB 寫入與快取庫
    SYSTEM_DB_URI = os.environ.get('SYSTEM_DB_URI', 'sys_user/password@localhost:1521/XEPDB1')
    
    # DATA_DB Schema 首碼 (含尾部點號)
    DATA_DB_SCHEMA = os.environ.get('DATA_DB_SCHEMA', 'IRLIB.')
    
    # Flask Session 核心
    SECRET_KEY = os.environ.get('SECRET_KEY', 'strict-offline-secret-key-system-db')
    
    # Session 安全防護：禁絕 Javascript 拿取，防止滲透側錄
    SESSION_COOKIE_HTTPONLY = True 
    SESSION_COOKIE_SECURE = os.environ.get('HTTPS_MODE', 'False').lower() == 'true'
    PERMANENT_SESSION_LIFETIME = timedelta(minutes=30)
    
    # 清單分頁筆數
    ITEMS_PER_PAGE = 50
    
    # 日誌存放地 (取代 DB Log)
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))
    LOGS_DIR = os.path.join(BASE_DIR, 'logs')
