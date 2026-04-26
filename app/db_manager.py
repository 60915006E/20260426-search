import oracledb
import json
import sqlite3
import logging
from flask import current_app, has_app_context
from config import Config

_fallback_logger = logging.getLogger(__name__)

# 強制使用 python-oracledb Thin Mode，並關閉 LOB 延遲提取
oracledb.defaults.fetch_lobs = False

def get_data_db_conn():
    """取得 DATA_DB 唯讀原始資料庫連線"""
    try:
        mode = getattr(Config, 'DATA_DB_MODE', 'ORACLE')
        if mode == 'SQLITE':
            conn = sqlite3.connect('local_data_test.db')
            conn.row_factory = sqlite3.Row
            return conn
        else:
            conn = oracledb.connect(Config.DATA_DB_URI)
            return conn
    except Exception as e:
        _msg = f"DATA_DB 連線失敗: {str(e)}"
        if has_app_context():
            current_app.logger.error(_msg)
        else:
            _fallback_logger.error(_msg)
        raise

def get_system_db_conn():
    """取得 SYSTEM_DB 快取寫入資料庫連線 (強制 SQLite)"""
    try:
        db_path = getattr(Config, 'SYSTEM_DB_URI', 'local_system.db')
        conn = sqlite3.connect(db_path)
        conn.row_factory = sqlite3.Row
        return conn
    except Exception as e:
        _msg = f"SYSTEM_DB 連線失敗 (啟動防呆): {str(e)}"
        if has_app_context():
            current_app.logger.warning(_msg)
        else:
            _fallback_logger.warning(_msg)
        return None

def execute_query(conn_func, query, params=None):
    """統一資料庫查詢，使用綁定變數防禦 SQLi"""
    conn = None
    cursor = None
    try:
        conn = conn_func()
        cursor = conn.cursor()
        
        # Sqlite 與 Oracle 對於 dict param 的支援皆為 :name
        if params:
            cursor.execute(query, params)
        else:
            cursor.execute(query)
            
        columns = [col[0] for col in cursor.description] if cursor.description else []
        
        if isinstance(conn, sqlite3.Connection):
            results = [dict(zip(columns, row)) for row in cursor.fetchall()]
        else:
            cursor.rowfactory = lambda *args: dict(zip(columns, args))
            results = cursor.fetchall()
            
        return results
    except Exception as e:
        error_msg = f"查詢發生錯誤: SQL=[{query}], Params=[{params}], Error=[{str(e)}]"
        if has_app_context():
            current_app.logger.error(error_msg)
        else:
            _fallback_logger.error(error_msg)
        
        # 若為 SYSTEM_DB 防呆機制，發生錯不中斷並回傳空值
        if getattr(conn_func, '__name__', '') == 'get_system_db_conn' or '<lambda>' in getattr(conn_func, '__name__', ''):
            return []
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
        if has_app_context():
            current_app.logger.error(error_msg)
        else:
            _fallback_logger.error(error_msg)
        if conn: conn.rollback()
        
        # SYSTEM_DB 錯誤防呆
        if getattr(conn_func, '__name__', '') == 'get_system_db_conn' or '<lambda>' in getattr(conn_func, '__name__', ''):
            return
        raise
    finally:
        if cursor: cursor.close()
        if conn: conn.close()

def log_audit(action_type, user_id, ip_address, target_id, details):
    """
    記錄任何登入、查詢、下載或管理行為。改由 logging_config 透過 File 日誌儲存。
    """
    from app.logging_config import log_audit_file
    try:
        log_audit_file(action_type, user_id, ip_address, target_id, details)
    except Exception as e:
        _msg = f"無法寫入稽核紀錄發生重大錯誤: {str(e)}"
        if has_app_context():
            current_app.logger.critical(_msg)
        else:
            _fallback_logger.critical(_msg)

def get_dynamic_fields(data_type, for_detail=False):
    """
    [後台動態渲染控制] 安全取得指定類別啟用的動態欄位白名單設定 (由 JSON 讀取)
    """
    try:
        with open(Config.FIELDS_CONFIG_PATH, 'r', encoding='utf-8') as f:
            fields_config = json.load(f)
            
        filtered = []
        for field in fields_config:
            if field['DATA_TYPE'] == data_type:
                # 判斷是 Detail 還是 List
                if for_detail and field.get('SHOW_IN_DETAIL') == 'Y':
                    filtered.append(field)
                elif not for_detail and field.get('SHOW_IN_LIST') == 'Y':
                    filtered.append(field)
                    
        # 依照 SORT_ORDER 預想順序排列
        filtered.sort(key=lambda x: int(x.get('SORT_ORDER', 99)))
        return filtered
    except Exception as e:
        _msg = f"取得動態欄位設定(JSON)發生錯誤: {str(e)}"
        if has_app_context():
            current_app.logger.error(_msg)
        else:
            _fallback_logger.error(_msg)
        return []
