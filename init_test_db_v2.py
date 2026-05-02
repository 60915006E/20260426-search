import sqlite3
import random
import sys

def setup_mock_data_100():
    print("重新建立 local_data_test.db 測試資料...")
    data_conn = sqlite3.connect('local_data_test.db')
    data_cursor = data_conn.cursor()

    # == 技術報告 ==
    data_cursor.execute("DROP TABLE IF EXISTS VI_IRLIB_REPORT_MAIN")
    data_cursor.execute('''CREATE TABLE VI_IRLIB_REPORT_MAIN (
        OVC_RP_NO TEXT, OVN_RP_NAME TEXT, OVN_SUMMARY TEXT, OVN_RP_AUTHOR_LIST TEXT, 
        ODT_PUBLIC_DATE TEXT, OVC_SECRET_LV_CDE TEXT, OVC_YEAR TEXT, 
        OVN_RP_MAIN_AUTHOR_DEPT_NAME TEXT, OVC_RP_CAT_CDE TEXT, OVC_RP_CAT_NAME TEXT, 
        OVC_RP_TYPE_CDE TEXT, OVC_RP_TYPE_NAME TEXT, OVC_RP_CSI_NAME TEXT, 
        OVC_SECRET_LV_NAME TEXT, OVC_SECRET_ATTRIBUTE TEXT, OVC_TRADE_SECRET_CDE TEXT, 
        OVC_TRADE_SECRET_NAME TEXT, OVC_PROMOTE_CSI_NAME TEXT, OVC_TRAIN_CDE TEXT, 
        OVC_TRAIN_NAME TEXT, OVN_DESCRIPTION TEXT, OVN_APPLICATION TEXT, 
        OVN_RP_MAIN_AUTHOR TEXT, OVC_HOST_NAME TEXT, ODT_RP_FIN_DATE TEXT, 
        OVC_RP_PAGE TEXT, OVC_PUBLIC_TYPE_CDE TEXT,
        OVC_PUBLISH_UNIT TEXT, OVC_PUBLISH_DATE TEXT
    )''')
    data_cursor.execute("DROP TABLE IF EXISTS VI_IRLIB_RP_LIB_TITLE")
    data_cursor.execute('''CREATE TABLE VI_IRLIB_RP_LIB_TITLE (OVC_RP_NO TEXT, OVC_RP_LIB_TITLE TEXT)''')
    
    # 建立關聯的子表 (避免 SQLite 缺少表格造成的執行期錯誤)
    data_cursor.execute("DROP TABLE IF EXISTS VI_IRLIB_RP_OTHER_TITLE")
    data_cursor.execute("CREATE TABLE VI_IRLIB_RP_OTHER_TITLE (OVC_RP_NO TEXT, OVC_RP_OTHER_TITLE TEXT)")
    data_cursor.execute("DROP TABLE IF EXISTS VI_IRLIB_RP_OTHER_NAME")
    data_cursor.execute("CREATE TABLE VI_IRLIB_RP_OTHER_NAME (OVC_RP_NO TEXT, OVN_RP_OTHER_NAME TEXT)")
    data_cursor.execute("DROP TABLE IF EXISTS VI_IRLIB_RP_KEYWORD")
    data_cursor.execute("CREATE TABLE VI_IRLIB_RP_KEYWORD (OVC_RP_NO TEXT, OVN_RP_KEYWORD TEXT)")
    data_cursor.execute("DROP TABLE IF EXISTS VI_IRLIB_RP_PLAN")
    data_cursor.execute("CREATE TABLE VI_IRLIB_RP_PLAN (OVC_RP_NO TEXT, OVN_RP_PLAN_NAME TEXT, OVC_RP_PLAN_CDE TEXT)")

    report_data = []
    for i in range(1, 26):
        rp_no = f"R{i:03d}"
        report_data.append((
            rp_no, f"自動生成技術報告 {i}", f"這是關於第 {i} 代技術的研究報告", "羅作者", 
            f"2026-01-{i%28+1:02d}", "一般", "2026", "系統中心", "C01", "分類A", 
            "T01", "類型A", "CSI名稱", "一般", "屬性", "N", "否", 
            "推廣名稱", "TRAIN01", "訓練名", "描述", "應用", "羅主要作者", 
            "主機名", "2026-12-31", f"{i*10}頁", "Y",
            "出版單位", f"2026-01-{i%28+1:02d}"
        ))
    data_cursor.executemany("INSERT INTO VI_IRLIB_REPORT_MAIN VALUES (" + ",".join(["?"]*29) + ")", report_data)

    # == 史政 ==
    data_cursor.execute("DROP TABLE IF EXISTS VI_IRLIB_HISTORY_MAIN")
    data_cursor.execute('''CREATE TABLE VI_IRLIB_HISTORY_MAIN (
        OVC_HS_NO TEXT, OVN_HS_NAME TEXT, OVC_HS_SUMMARY TEXT, ODT_HS_EVENT_DATE TEXT, 
        OVC_HS_PULISH_YEAE TEXT, OVN_HA_UNIT_NAME TEXT, OVC_HS_CAT_CDE TEXT, 
        OVC_HS_CAT_NAME TEXT, OVC_HA_NO TEXT, OVN_HA_TYPE TEXT, ONB_HA_UNIT_NUM TEXT, 
        OVC_HA_LIB_MANAGE TEXT, OVN_HA_GET_INFO TEXT, OVC_GET_YEAR TEXT, 
        OVN_HA_BELONG TEXT, OVC_HA_SIZE TEXT, OVC_HA_ROUND TEXT, OVC_HA_SPECIAL_SIZE TEXT, 
        OVC_PUBLIC_TYPE_CDE TEXT
    )''')
    history_data = []
    for i in range(26, 51):
        hs_no = f"H{i:03d}"
        history_data.append((
            hs_no, f"建院百年史政 {i}", f"歷史紀錄 {i}", f"1990-05-{i%28+1:02d}", 
            "1990", "史政編譯室", "C02", "分類B", "HA001", "類型B", "10", 
            "管理單位", "取得資訊", "1990", "館藏", "大", "圓", "特殊", "Y"
        ))
    data_cursor.executemany("INSERT INTO VI_IRLIB_HISTORY_MAIN VALUES (" + ",".join(["?"]*19) + ")", history_data)

    # == 逸光報 ==
    data_cursor.execute("DROP TABLE IF EXISTS VI_IRLIB_PAPER_MAIN")
    data_cursor.execute('''CREATE TABLE VI_IRLIB_PAPER_MAIN (
        OVC_PAPER_ID TEXT, OVN_PAPER_NAME TEXT, OVN_PAPER_AUTHOR TEXT, 
        OVC_PUBLIC_TYPE_CDE TEXT
    )''')
    paper_data = []
    for i in range(51, 76):
        pid = f"N{i:03d}"
        paper_data.append((pid, f"逸光報第 {i} 期", "逸光編輯群", "Y"))
    data_cursor.executemany("INSERT INTO VI_IRLIB_PAPER_MAIN VALUES (" + ",".join(["?"]*4) + ")", paper_data)

    # == 史政照片 ==
    data_cursor.execute("DROP TABLE IF EXISTS VI_IRLIB_PHOTO_MAIN")
    data_cursor.execute('''CREATE TABLE VI_IRLIB_PHOTO_MAIN (
        OVC_TO_NO TEXT, OVC_TO_NAME TEXT, OVN_TO_SUMMARY TEXT, OVN_TO_PEOPLE TEXT, 
        ODT_TO_DATE TEXT, OVC_TO_APPLY_DEPT1_NAME TEXT, OVC_TO_APPLY_DEPT2_NAME TEXT, 
        OVN_TO_PLACE TEXT, OVC_TO_DEPT1_NAME TEXT, OVC_TO_DEPT2_NAME TEXT, 
        OVC_PUBLIC_TYPE_CDE TEXT
    )''')
    photo_data = []
    for i in range(76, 101):
        tno = f"P{i:03d}"
        photo_data.append((
            tno, f"院區風景照 {i}", f"院區各角落攝影紀錄 {i}", "林攝影師", 
            f"2023-08-{i%28+1:02d}", "公關處", "文書科", "院區", "公關室", "攝影組", "Y"
        ))
    data_cursor.executemany("INSERT INTO VI_IRLIB_PHOTO_MAIN VALUES (" + ",".join(["?"]*11) + ")", photo_data)

    # File Download 
    data_cursor.execute("DROP TABLE IF EXISTS VI_IRLIB_FILE")
    data_cursor.execute('''CREATE TABLE VI_IRLIB_FILE (OVC_SYS_NO TEXT, OVC_GUID TEXT)''')
    file_data = []
    for i in range(1, 101):
        prefix = 'R' if i <= 25 else ('H' if i <= 50 else ('N' if i <= 75 else 'P'))
        sysno = f"{prefix}{i if i > 25 else i:03d}"  # actually the i is already 1-25 etc
        file_data.append((sysno, f"GUID-{sysno}"))
    data_cursor.executemany("INSERT INTO VI_IRLIB_FILE VALUES (?, ?)", file_data)
    
    data_conn.commit()
    data_conn.close()
    print("Test local_data_test.db has been mocked with 100 entries.")

def setup_system_users():
    print("確保 local_system.db 表格健全...")
    import json
    sys_conn = sqlite3.connect('local_system.db')
    sys_cursor = sys_conn.cursor()
    sys_cursor.execute('''CREATE TABLE IF NOT EXISTS USERS (
        USER_ID TEXT PRIMARY KEY, USERNAME TEXT, PASSWORD TEXT, ROLE TEXT)''')
    sys_cursor.execute('''CREATE TABLE IF NOT EXISTS SEARCH_HISTORY (KEYWORD TEXT)''')
    sys_cursor.execute('''CREATE TABLE IF NOT EXISTS GLOBAL_SEARCH_INDEX (
         UNIQUE_ID TEXT, TYPE_SORT_ORDER INTEGER, DATA_TYPE TEXT,
         SYS_NO TEXT, TITLE TEXT, SUMMARY TEXT, AUTHOR TEXT,
         PUBLISH_DATE TEXT, YEAR TEXT, DEPT_NAME TEXT, SECRET_LV_CDE TEXT,
         SEARCH_TEXT TEXT, EXACT_DATA_JSON TEXT)''')
    sys_cursor.execute("TRUNCATE TABLE GLOBAL_SEARCH_INDEX" if False else "DELETE FROM GLOBAL_SEARCH_INDEX")
    
    global_data = []
    # Tech reports
    for i in range(1, 26):
        sysno = f"R{i:03d}"
        exact_json = json.dumps({"UNIQUE_ID": f"1_{sysno}", "DATA_TYPE": "技術報告", "SYS_NO": sysno, "TITLE": f"自動生成技術報告 {i}"}, ensure_ascii=False)
        global_data.append((f"1_{sysno}", 1, "技術報告", sysno, f"自動生成技術報告 {i}", f"這是關於第 {i} 代技術的研究報告", "羅作者", f"2026-01-{i%28+1:02d}", "2026", "系統中心", "一般", f"自動生成技術報告 {i} 羅作者", exact_json))
        
    # History
    for i in range(26, 51):
        sysno = f"H{i:03d}"
        exact_json = json.dumps({"UNIQUE_ID": f"2_{sysno}", "DATA_TYPE": "史政", "SYS_NO": sysno, "TITLE": f"建院百年史政 {i}"}, ensure_ascii=False)
        global_data.append((f"2_{sysno}", 2, "史政", sysno, f"建院百年史政 {i}", f"歷史紀錄 {i}", "", f"1990-05-{i%28+1:02d}", "1990", "史政編譯室", "一般", f"建院百年史政 {i}", exact_json))
        
    # Paper
    for i in range(51, 76):
        sysno = f"N{i:03d}"
        exact_json = json.dumps({"UNIQUE_ID": f"3_{sysno}", "DATA_TYPE": "逸光報", "SYS_NO": sysno, "TITLE": f"逸光報第 {i} 期"}, ensure_ascii=False)
        global_data.append((f"3_{sysno}", 3, "逸光報", sysno, f"逸光報第 {i} 期", "", "逸光編輯群", "", "", "", "一般", f"逸光報第 {i} 期", exact_json))
        
    # Photo
    for i in range(76, 101):
        sysno = f"P{i:03d}"
        exact_json = json.dumps({"UNIQUE_ID": f"4_{sysno}", "DATA_TYPE": "史政照片", "SYS_NO": sysno, "TITLE": f"院區風景照 {i}"}, ensure_ascii=False)
        global_data.append((f"4_{sysno}", 4, "史政照片", sysno, f"院區風景照 {i}", f"院區各角落攝影紀錄 {i}", "林攝影師", f"2023-08-{i%28+1:02d}", "", "公關處文書科", "一般", f"院區風景照 {i}", exact_json))
        
    sys_cursor.executemany("INSERT INTO GLOBAL_SEARCH_INDEX VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", global_data)
    sys_conn.commit()
    sys_conn.close()
    print("GLOBAL_SEARCH_INDEX mocked efficiently.")

if __name__ == '__main__':
    setup_mock_data_100()
    setup_system_users()
    print("All initialization completed successfully.")
