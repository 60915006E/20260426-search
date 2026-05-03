import sqlite3
import os
import json

def setup_sqlite_dbs():
    # system db: GLOBAL_SEARCH_INDEX
    print("Setting up local_system.db...")
    sys_conn = sqlite3.connect('local_system.db')
    sys_cursor = sys_conn.cursor()
    sys_cursor.execute('''CREATE TABLE IF NOT EXISTS GLOBAL_SEARCH_INDEX (
        UNIQUE_ID TEXT, TYPE_SORT_ORDER INTEGER, DATA_TYPE TEXT,
        SYS_NO TEXT, TITLE TEXT, SUMMARY TEXT, AUTHOR TEXT,
        PUBLISH_DATE TEXT, YEAR TEXT, DEPT_NAME TEXT, SECRET_LV_CDE TEXT,
        SEARCH_TEXT TEXT, EXACT_DATA_JSON TEXT)''')
    sys_cursor.execute("DELETE FROM GLOBAL_SEARCH_INDEX")
    
    # 10 records
    mock_data = [
        # 技術報告
        ('1_R001', 1, '技術報告', 'R001', 'AI 模型開發準則', '關於人工智慧的發展', '張三', '2026-01-01', '2026', '研發部', '一般', 'AI 模型開發準則 關於人工智慧的發展 張三 研發部', '{}'),
        ('1_R002', 1, '技術報告', 'R002', '第三代通訊標準手冊', '區塊鏈技術應用', '李四', '2026-02-01', '2026', '研發部', '機密', '第三代通訊標準手冊 區塊鏈技術應用 李四 研發部', '{}'),
        ('1_R003', 1, '技術報告', 'R003', '6G通訊前瞻', '次世代通訊技術', '王五', '2026-03-01', '2026', '通訊部', '一般', '6G通訊前瞻 次世代通訊技術 王五 通訊部', '{}'),
        # 史政
        ('2_H001', 2, '史政', 'H001', '建國百年史', '這是一百年的歷史紀錄', '', '2011-10-10', '2011', '史政處', '一般', '建國百年史 這是一百年的歷史紀錄 史政處', '{}'),
        ('2_H002', 2, '史政', 'H002', '戰役紀錄', '重要戰役的紀實', '', '2000-01-01', '2000', '史政處', '一般', '戰役紀錄 重要戰役的紀實 史政處', '{}'),
        # 史政照片
        ('4_P001', 4, '史政照片', 'P001', '開國大典照片', '典禮實景', '陳攝影', '2020-05-01', '', '圖書處', '一般', '開國大典照片 典禮實景 陳攝影 圖書處', '{}'),
        ('4_P002', 4, '史政照片', 'P002', '五十周年慶典照片', '慶典實景', '林攝影', '2021-06-01', '', '圖書處', '一般', '五十周年慶典照片 慶典實景 林攝影 圖書處', '{}'),
        # 逸光報
        ('3_N001', 3, '逸光報', 'N001', '逸光報第100期', '', '逸光編輯群', '', '', '', '一般', '逸光報第100期 逸光編輯群', '{}'),
        ('3_N002', 3, '逸光報', 'N002', '逸光報第101期', '', '逸光編輯群', '', '', '', '一般', '逸光報第101期 逸光編輯群', '{}'),
        ('3_N003', 3, '逸光報', 'N003', '逸光報第102期', '', '逸光編輯群', '', '', '', '一般', '逸光報第102期 逸光編輯群', '{}'),
    ]
    sys_cursor.executemany("INSERT INTO GLOBAL_SEARCH_INDEX VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", mock_data)
    sys_conn.commit()
    sys_conn.close()

    # data db preserved as is
    print("Skipping local_data_test.db rewrite to preserve user's 100 records...")
    print("Test DBs setup complete.")

if __name__ == '__main__':
    setup_sqlite_dbs()
    
    # 順便執行原有的 init_sqlite.py 確保 USERS, THEMES 表格存在
    from init_sqlite import init_system_db
    init_system_db()

# Public entry-point for direct import (replaces subprocess call in Flask routes)
run_init_logic = setup_sqlite_dbs
