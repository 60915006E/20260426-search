import oracledb
import json
from flask import current_app
from config import Config

# 強制使用 python-oracledb Thin Mode，並關閉 LOB 延遲提取
oracledb.defaults.fetch_lobs = False

def get_data_db_conn():
    """取得 DATA_DB 唯讀原始資料庫連線"""
    try:
        conn = oracledb.connect(Config.DATA_DB_URI)
        return conn
    except Exception as e:
        if current_app:
            current_app.logger.error(f"DATA_DB 連線失敗: {str(e)}")
        raise

def get_system_db_conn():
    """取得 SYSTEM_DB 快取寫入資料庫連線"""
    try:
        conn = oracledb.connect(Config.SYSTEM_DB_URI)
        return conn
    except Exception as e:
        if current_app:
            current_app.logger.error(f"SYSTEM_DB 連線失敗: {str(e)}")
        raise

def execute_query(conn_func, query, params=None):
    """統一資料庫查詢，使用綁定變數防禦 SQLi"""
    conn = None
    cursor = None
    try:
        conn = conn_func()
        cursor = conn.cursor()
        if params:
            cursor.execute(query, params)
        else:
            cursor.execute(query)
            
        columns = [col[0] for col in cursor.description] if cursor.description else []
        cursor.rowfactory = lambda *args: dict(zip(columns, args))
        
        results = cursor.fetchall()
        return results
    except Exception as e:
        error_msg = f"查詢發生錯誤: SQL=[{query}], Params=[{params}], Error=[{str(e)}]"
        if current_app:
            current_app.logger.error(error_msg)
        raise
    finally:
        if cursor: cursor.close()
        if conn: conn.close()

def execute_update(conn_func, query, params=None):
    """統一更新操作，使用綁定變數"""
    conn = None
    cursor = None
    try:
        conn = conn_func()
        cursor = conn.cursor()
        if params:
            cursor.execute(query, params)
        else:
            cursor.execute(query)
        conn.commit()
    except Exception as e:
        error_msg = f"更新發生錯誤: SQL=[{query}], Params=[{params}], Error=[{str(e)}]"
        if current_app:
            current_app.logger.error(error_msg)
        if conn: conn.rollback()
        raise
    finally:
        if cursor: cursor.close()
        if conn: conn.close()

def log_audit(action_type, user_id, ip_address, target_id, details):
    """
    代理紀錄介面，真實轉介給 logging_config 透過 File 日誌儲存。
    """
    # Import 確保套件隔離
    from app.logging_config import log_audit_file
    try:
        log_audit_file(action_type, user_id, ip_address, target_id, details)
    except Exception as e:
        if current_app:
            current_app.logger.critical(f"無法寫入稽核發生重大錯誤: {str(e)}")

def get_dynamic_fields(data_type, for_detail=False):
    """
    [後台動態渲染控制] 安全取得指定類別啟用的動態欄位白名單設定
    在完全體中，從 SYSTEM_DB 的 DISPLAY_CONFIG 中抓取。
    """
    sql = "SELECT FIELD_NAME, FIELD_LABEL FROM DISPLAY_CONFIG WHERE DATA_TYPE = :1 "
    if for_detail:
        sql += "AND SHOW_IN_DETAIL = 'Y' "
    else:
        sql += "AND SHOW_IN_LIST = 'Y' "
    sql += "ORDER BY SORT_ORDER ASC"
    
    try:
        return execute_query(get_system_db_conn, sql, [data_type])
    except Exception as e:
        if current_app:
            current_app.logger.error(f"取得動態欄位設定發生異常: {str(e)}")
        return []
