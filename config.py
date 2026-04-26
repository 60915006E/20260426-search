import os
from datetime import timedelta

class Config:
    # 資料庫切換模式 ('ORACLE' 或是 'SQLITE')
    DATA_DB_MODE = os.environ.get('DATA_DB_MODE', 'SQLITE')

    # 唯讀原始資料庫 (DATA_DB) 連線字串
    if os.environ.get('DATA_DB_MODE', 'SQLITE') == 'SQLITE':
        DATA_DB_URI = os.environ.get('DATA_DB_URI', 'local_data_test.db')
    else:
        DATA_DB_URI = os.environ.get('DATA_DB_URI', 'data_user/password@localhost:1521/XEPDB1')
    
    # 寫入快取資料庫 (SYSTEM_DB) 連線字串 (強制為本地 SQLite)
    SYSTEM_DB_URI = os.environ.get('SYSTEM_DB_URI', 'local_system.db')
    
    # Flask Session 所需的 Secret Key (必須設置防範竄改 Session)
    SECRET_KEY = os.environ.get('SECRET_KEY', 'default-offline-secret-key-system-db')
    
    # Session 安全性強化 (因應滲透測試要求)
    # 強制 Cookie 只能透過 HTTP 傳輸，無法被 Client-side JavaScript 讀取 (防 XSS)
    SESSION_COOKIE_HTTPONLY = True 
    # 若在 production 環境部署了 HTTPS，應開啟此項；本機測試時可暫設 False
    SESSION_COOKIE_SECURE = os.environ.get('HTTPS_MODE', 'False').lower() == 'true'
    # 防堵長時間 Session Hijacking，設定 30 分鐘自動過期
    PERMANENT_SESSION_LIFETIME = timedelta(minutes=30)
    
    # 設定分頁大小
    ITEMS_PER_PAGE = 50
    
    # DATA_DB Schema 首碼 (含尾部點號)
    if os.environ.get('DATA_DB_MODE', 'SQLITE') == 'SQLITE':
        DATA_DB_SCHEMA = ''
    else:
        DATA_DB_SCHEMA = os.environ.get('DATA_DB_SCHEMA', 'SARCHOWNER.')
    
    # 專案相對路徑設定
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))
    THEMES_DIR = os.path.join(BASE_DIR, 'data', 'themes')
    LOGS_DIR = os.path.join(BASE_DIR, 'logs')
    FIELDS_CONFIG_PATH = os.path.join(BASE_DIR, 'app', 'fields_config.json')
