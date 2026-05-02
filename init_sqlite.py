import sqlite3
import os

def init_system_db():
    print("正在建立 local_system.db...")
    conn = sqlite3.connect('local_system.db')
    cursor = conn.cursor()
    # 建立 USERS 表
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS USERS (
        USER_ID TEXT PRIMARY KEY,
        USERNAME TEXT,
        PASSWORD TEXT,
        ROLE TEXT
    )
    ''')
    from werkzeug.security import generate_password_hash
    # 建立多個測試帳號，確保非 admin 也能測試登入與權限
    users = [
        ('admin', '系統管理員', 'admin123', 'ADMIN'),
        ('topicadmin', '主題館人員', 'topic123', 'TOPICADMIN'),
        ('testuser', '一般使用者', 'user123', 'TESTUSER')
    ]
    for uid, name, pw, role in users:
        hashed_pw = generate_password_hash(pw, method='pbkdf2:sha256')
        cursor.execute("REPLACE INTO USERS (USER_ID, USERNAME, PASSWORD, ROLE) VALUES (?, ?, ?, ?)", [uid, name, hashed_pw, role])
    
    # 建立 THEMES 表
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS THEMES (
        THEME_ID TEXT PRIMARY KEY,
        THEME_NAME TEXT
    )
    ''')
    cursor.execute("INSERT OR IGNORE INTO THEMES (THEME_ID, THEME_NAME) VALUES ('light', '亮色主題')")

    # 建立 DISPLAY_CONFIG 表
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS DISPLAY_CONFIG (
        CONFIG_ID TEXT PRIMARY KEY,
        CONFIG_VALUE TEXT
    )
    ''')
    cursor.execute("INSERT OR IGNORE INTO DISPLAY_CONFIG (CONFIG_ID, CONFIG_VALUE) VALUES ('show_avatar', 'Y')")
    
    # 建立 SEARCH_HISTORY 表以支援 F-02
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS SEARCH_HISTORY (
        ID INTEGER PRIMARY KEY AUTOINCREMENT,
        USER_ID TEXT,
        KEYWORD TEXT,
        CREATED_AT TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    ''')
    
    conn.commit()
    conn.close()
    print("local_system.db 建立完成")

def init_data_db():
    print("正在建立 local_data_test.db...")
    conn = sqlite3.connect('local_data_test.db')
    cursor = conn.cursor()
    
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS DATA_DB_DOCUMENTS (
        DOC_ID TEXT PRIMARY KEY,
        DOC_TITLE TEXT,
        DOC_AUTHOR TEXT,
        PUBLISH_YEAR TEXT,
        KEYWORDS TEXT,
        OVC_PUBLIC_TYPE_CDE TEXT,
        OVC_SECRET_LV_CDE TEXT,
        DOC_TYPE TEXT
    )
    ''')
    
    records = [
        ('DOC-2026-001', 'AI 模型開發準則', '研發一部', '2026', 'AI, 準則, 前瞻技術', 'Y', '一般', '技術報告'),
        ('DOC-2026-002', '第三代通訊標準手冊', '技術室', '2025', '通訊, 手冊', 'Y', '機密', '技術報告'),
        ('DOC-2026-003', '年度公文彙編', '行政室', '2026', '公文', 'Y', '一般', '行政文件')
    ]
    
    cursor.executemany('''
    INSERT OR IGNORE INTO DATA_DB_DOCUMENTS 
    (DOC_ID, DOC_TITLE, DOC_AUTHOR, PUBLISH_YEAR, KEYWORDS, OVC_PUBLIC_TYPE_CDE, OVC_SECRET_LV_CDE, DOC_TYPE) 
    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    ''', records)
    
    # 副表
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS DATA_DB_DOCUMENTS_EXT (
        DOC_ID TEXT,
        EXT_DATA TEXT
    )
    ''')
    cursor.execute("INSERT OR IGNORE INTO DATA_DB_DOCUMENTS_EXT (DOC_ID, EXT_DATA) VALUES ('DOC-2026-001', '額外資訊')")
    
    conn.commit()
    conn.close()
    print("local_data_test.db 建立完成")

if __name__ == '__main__':
    init_system_db()
    init_data_db()
    print("初始化腳本執行完畢！")
