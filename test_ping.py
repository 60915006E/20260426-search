import oracledb
import sys
from config import Config

def test_connection(db_uri, db_name="Database", schema=None):
    print(f"\n[{db_name}] 正在測試連線...")
    
    # 安全地印出連線字串 (隱藏密碼)
    try:
        credentials, host_info = db_uri.split('@')
        user = credentials.split('/')[0]
        print(f"👉 嘗試連線: {user}/********@{host_info}")
    except Exception:
        print("👉 嘗試連線: (無法解析的字串格式)")

    try:
        # 建立連線 (使用 python-oracledb Thin Mode)
        connection = oracledb.connect(db_uri)
        cursor = connection.cursor()

        # 1. 測試基礎連線與抓取版本
        cursor.execute("SELECT * FROM v$version WHERE rownum = 1")
        version_info = cursor.fetchone()
        print(f"✅ [{db_name}] 基礎連線成功！")
        if version_info:
            print(f"📌 資料庫版本: {version_info[0]}")

        # 2. 測試跨 Schema 表格讀取權限 (若有設定)
        if schema:
            print(f"\n🔍 正在檢查 Schema [{schema}] 的表格存取權限...")
            # 確保 schema_str 結尾有一個點，或者沒有
            schema_str = f"{schema}." if schema and not schema.endswith('.') else (schema if schema else '')
            try:
                # 測試讀取技術報告主表的一筆資料
                cursor.execute(f"SELECT COUNT(*) FROM {schema_str}VI_IRLIB_REPORT_MAIN WHERE ROWNUM = 1")
                cursor.fetchone()
                print(f"成功讀取 {schema_str}VI_IRLIB_REPORT_MAIN，跨 Schema 權限正常！")
            except oracledb.DatabaseError as e:
                error, = e.args
                print(f"連線成功，但無法存取 {schema} 的表格！")
                print(f"錯誤訊息: {error.message}")
                print("建議: 請確認 DATA_DB_SCHEMA 設定是否正確，或者你的帳號是否被授予 SELECT 權限。")

        cursor.close()
        connection.close()

    except oracledb.DatabaseError as e:
        error, = e.args
        print(f"[{db_name}] 連線失敗！")
        print(f"錯誤代碼: ORA-{error.code}")
        print(f"錯誤訊息: {error.message}")

        # 針對常見錯誤給予白話文診斷建議
        print("\n💡 診斷建議:")
        if error.code == 12170:
            print("- 【連線逾時】請檢查 IP 是否正確，以及內網防火牆是否有開放 1521 Port。")
        elif error.code == 12541:
            print("- 【沒有監聽器】資料庫伺服器可能有開機，但 Oracle Listener 服務沒啟動。請聯絡 DBA。")
        elif error.code == 1017:
            print("- 【帳密錯誤】請再次確認 config.py 中的帳號密碼是否輸入正確。")
        elif error.code == 12514:
            print("- 【服務名稱錯誤】請確認連線字串最後面的 Service Name (例如 orcl 或 XEPDB1) 是否寫對。")
        elif error.code == 28000:
            print("- 【帳號被鎖】你的 Oracle 帳號可能因為密碼錯太多次被鎖定了，請聯絡 DBA 解鎖。")
        else:
            print("- 請將這段紅色錯誤訊息截圖，交給網管或 DBA 協助排查。")
    except Exception as e:
        print(f"發生未知的 Python 錯誤: {str(e)}")

if __name__ == "__main__":
    print("========================================")
    print("Oracle 資料庫連線測試工具 (Thin Mode)")
    print("========================================")

    # 1. 測試 DATA_DB (主數據庫)
    data_uri = getattr(Config, 'DATA_DB_URI', None)
    data_schema = getattr(Config, 'DATA_DB_SCHEMA', 'IRLIB')
    
    if data_uri and 'localhost' not in data_uri:
        test_connection(data_uri, "DATA_DB (唯讀主庫)", schema=data_schema)
    else:
        print("偵測到 DATA_DB_URI 為預設值或未設定，請先至 config.py 修改內網真實 IP。")

    # 2. 測試 SYSTEM_DB (如果你已經請 DBA 開通權限的話)
    sys_uri = getattr(Config, 'SYSTEM_DB_URI', None)
    if sys_uri and 'localhost' not in sys_uri:
        test_connection(sys_uri, "SYSTEM_DB (設定庫)")
    else:
        print("\n SYSTEM_DB_URI 為預設值，自動跳過測試。")

    print("\n========================================")
    print("測試結束。如果全數打勾，請執行 python run.py 啟動系統！")