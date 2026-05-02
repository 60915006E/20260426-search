import os
import json
import logging
from datetime import date, datetime
import oracledb
from app.db_manager import get_data_db_conn, get_system_db_conn

# 設定日誌格式
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger('sync_index')

class CustomJSONEncoder(json.JSONEncoder):
    """處理日期欄位轉 JSON 格式"""
    def default(self, obj):
        if isinstance(obj, (datetime, date)):
            return obj.isoformat()
        return super().default(obj)

def build_search_text(row):
    """將所有有值的欄位組成全文檢索字串標的"""
    values = []
    for val in row.values():
        if val:
            values.append(str(val))
    return " ".join(values)

def fetch_and_transform(conn, sql):
    """執行查詢並轉化為 bulk insert 需要的結構"""
    cursor = conn.cursor()
    try:
        cursor.execute(sql)
        columns = [col[0] for col in cursor.description]
        
        insert_data = []
        for row in cursor.fetchall():
            row_dict = dict(zip(columns, row))
            
            # 取出核心共用欄位
            unique_id = row_dict.get('UNIQUE_ID')
            sort_order = row_dict.get('TYPE_SORT_ORDER')
            data_type = row_dict.get('DATA_TYPE')
            sys_no = row_dict.get('SYS_NO')
            title = row_dict.get('TITLE')
            summary = row_dict.get('SUMMARY')
            author = row_dict.get('AUTHOR')
            publish_date = row_dict.get('PUBLISH_DATE')
            year = row_dict.get('YEAR')
            dept_name = row_dict.get('DEPT_NAME')
            secret_lv_cde = row_dict.get('SECRET_LV_CDE', '一般')
            
            # 使用 JSON 封裝所有欄位，便利前端呈現
            exact_data_json = json.dumps(row_dict, cls=CustomJSONEncoder, ensure_ascii=False)
            
            # 建立全文搜尋字串
            search_text = build_search_text(row_dict)
            
            insert_data.append((
                unique_id, sort_order, data_type, sys_no, title, summary, 
                author, publish_date, year, dept_name, secret_lv_cde, 
                search_text, exact_data_json
            ))
        return insert_data
    except Exception as e:
        logger.error(f"提取資料發生錯誤: SQL=[{sql[:50]}...], Error=[{str(e)}]")
        raise
    finally:
        cursor.close()

def sync_data():
    """主要同步邏輯"""
    logger.info("開始執行快取資料庫同步作業...")
    data_conn = None
    sys_conn = None
    
    try:
        data_conn = get_data_db_conn()
        sys_conn = get_system_db_conn()
        
        # 定義四大表查詢 (必須具備 OVC_PUBLIC_TYPE_CDE = 'Y' 條件)
        sql_report = """
        SELECT
            '1_' || A.OVC_RP_NO AS UNIQUE_ID, A.OVC_RP_NO AS SYS_NO, '技術報告' AS DATA_TYPE, 1 AS TYPE_SORT_ORDER,
            A.OVN_RP_NAME AS TITLE, A.OVN_SUMMARY AS SUMMARY, A.OVN_RP_AUTHOR_LIST AS AUTHOR, A.ODT_PUBLIC_DATE AS PUBLISH_DATE,
            A.OVC_SECRET_LV_CDE AS SECRET_LV_CDE, A.OVC_YEAR AS YEAR, A.OVN_RP_MAIN_AUTHOR_DEPT_NAME AS DEPT_NAME,
            A.OVC_RP_CAT_CDE, A.OVC_RP_CAT_NAME, A.OVC_RP_TYPE_CDE, A.OVC_RP_TYPE_NAME, A.OVC_RP_CSI_NAME, A.OVC_SECRET_LV_NAME, 
            A.OVC_SECRET_ATTRIBUTE, A.OVC_TRADE_SECRET_CDE, A.OVC_TRADE_SECRET_NAME, A.OVC_PROMOTE_CSI_NAME, A.OVC_TRAIN_CDE, 
            A.OVC_TRAIN_NAME, A.OVN_DESCRIPTION, A.OVN_APPLICATION, A.OVN_RP_MAIN_AUTHOR, A.OVC_HOST_NAME, A.ODT_RP_FIN_DATE, A.OVC_RP_PAGE,
            (SELECT LISTAGG(OVC_RP_LIB_TITLE, ', ') WITHIN GROUP (ORDER BY OVC_RP_LIB_TITLE) FROM VI_IRLIB_RP_LIB_TITLE WHERE OVC_RP_NO = A.OVC_RP_NO) AS RP_LIB_TITLE,
            (SELECT LISTAGG(OVC_RP_OTHER_TITLE, ', ') WITHIN GROUP (ORDER BY OVC_RP_OTHER_TITLE) FROM VI_IRLIB_RP_OTHER_TITLE WHERE OVC_RP_NO = A.OVC_RP_NO) AS RP_OTHER_TITLE,
            (SELECT LISTAGG(OVN_RP_OTHER_NAME, ', ') WITHIN GROUP (ORDER BY OVN_RP_OTHER_NAME) FROM VI_IRLIB_RP_OTHER_NAME WHERE OVC_RP_NO = A.OVC_RP_NO) AS RP_OTHER_NAME,
            (SELECT LISTAGG(OVN_RP_KEYWORD, ', ') WITHIN GROUP (ORDER BY OVN_RP_KEYWORD) FROM VI_IRLIB_RP_KEYWORD WHERE OVC_RP_NO = A.OVC_RP_NO) AS RP_KEYWORD,
            (SELECT LISTAGG(OVN_RP_PLAN_NAME || '(' || OVC_RP_PLAN_CDE || ')', ', ') WITHIN GROUP (ORDER BY OVN_RP_PLAN_NAME) FROM VI_IRLIB_RP_PLAN WHERE OVC_RP_NO = A.OVC_RP_NO) AS RP_PLAN
        FROM VI_IRLIB_REPORT_MAIN A
        WHERE A.OVC_PUBLIC_TYPE_CDE = 'Y'
        """
        
        sql_history = """
        SELECT 
            '2_' || OVC_HS_NO AS UNIQUE_ID, OVC_HS_NO AS SYS_NO, '史政' AS DATA_TYPE, 2 AS TYPE_SORT_ORDER,
            OVN_HS_NAME AS TITLE, OVC_HS_SUMMARY AS SUMMARY, NULL AS AUTHOR, ODT_HS_EVENT_DATE AS PUBLISH_DATE,
            '一般' AS SECRET_LV_CDE, OVC_HS_PULISH_YEAE AS YEAR, OVN_HA_UNIT_NAME AS DEPT_NAME,
            OVC_HS_CAT_CDE, OVC_HS_CAT_NAME, OVC_HA_NO, OVN_HA_TYPE, ONB_HA_UNIT_NUM, OVC_HA_LIB_MANAGE, OVN_HA_GET_INFO, 
            OVC_GET_YEAR, OVN_HA_BELONG, OVC_HA_SIZE, OVC_HA_ROUND, OVC_HA_SPECIAL_SIZE
        FROM VI_IRLIB_HISTORY_MAIN
        WHERE OVC_PUBLIC_TYPE_CDE = 'Y'
        """
        
        sql_paper = """
        SELECT 
            '3_' || OVC_PAPER_ID AS UNIQUE_ID, OVC_PAPER_ID AS SYS_NO, '逸光報' AS DATA_TYPE, 3 AS TYPE_SORT_ORDER,
            OVN_PAPER_NAME AS TITLE, NULL AS SUMMARY, OVN_PAPER_AUTHOR AS AUTHOR, NULL AS PUBLISH_DATE,
            '一般' AS SECRET_LV_CDE, NULL AS YEAR, NULL AS DEPT_NAME
        FROM VI_IRLIB_PAPER_MAIN
        WHERE OVC_PUBLIC_TYPE_CDE = 'Y'
        """
        
        sql_photo = """
        SELECT 
            '4_' || OVC_TO_NO AS UNIQUE_ID, OVC_TO_NO AS SYS_NO, '史政照片' AS DATA_TYPE, 4 AS TYPE_SORT_ORDER,
            OVC_TO_NAME AS TITLE, OVN_TO_SUMMARY AS SUMMARY, OVN_TO_PEOPLE AS AUTHOR, ODT_TO_DATE AS PUBLISH_DATE,
            '一般' AS SECRET_LV_CDE, NULL AS YEAR, OVC_TO_APPLY_DEPT1_NAME || OVC_TO_APPLY_DEPT2_NAME AS DEPT_NAME,
            OVN_TO_PLACE, OVC_TO_DEPT1_NAME || OVC_TO_DEPT2_NAME AS TO_DEPT_NAME
        FROM VI_IRLIB_PHOTO_MAIN
        WHERE OVC_PUBLIC_TYPE_CDE = 'Y'
        """
        
        # 進行提取資料
        logger.info("提取技術報告...")
        report_data = fetch_and_transform(data_conn, sql_report)
        logger.info("提取史政...")
        history_data = fetch_and_transform(data_conn, sql_history)
        logger.info("提取逸光報...")
        paper_data = fetch_and_transform(data_conn, sql_paper)
        logger.info("提取史政照片...")
        photo_data = fetch_and_transform(data_conn, sql_photo)
        
        all_data = report_data + history_data + paper_data + photo_data
        
        # 開始清空與寫入快取
        sys_cursor = sys_conn.cursor()
        try:
            logger.info("清空 SYSTEM_DB 快取表 GLOBAL_SEARCH_INDEX...")
            # 使用 DELETE FROM 代替 TRUNCATE TABLE：後者為 Oracle/MySQL 語法，SQLite 不支援
            sys_cursor.execute("DELETE FROM GLOBAL_SEARCH_INDEX")
            
            logger.info(f"準備寫入 {len(all_data)} 筆檢索索引至 GLOBAL_SEARCH_INDEX...")
            insert_sql = """
            INSERT INTO GLOBAL_SEARCH_INDEX (
                UNIQUE_ID, TYPE_SORT_ORDER, DATA_TYPE, SYS_NO, TITLE, SUMMARY, 
                AUTHOR, PUBLISH_DATE, YEAR, DEPT_NAME, SECRET_LV_CDE, SEARCH_TEXT, EXACT_DATA_JSON
            ) VALUES (
                :1, :2, :3, :4, :5, :6, :7, :8, :9, :10, :11, :12, :13
            )
            """
            sys_cursor.executemany(insert_sql, all_data)
            sys_conn.commit()
            logger.info("同步寫入完成！")
            
        except Exception as e:
            sys_conn.rollback()
            logger.error(f"寫入 SYSTEM_DB 時發生錯誤: {str(e)}")
            raise
        finally:
            sys_cursor.close()
            
    except Exception as e:
        logger.error(f"排程作業整體發生異常: {str(e)}")
    finally:
        if data_conn: data_conn.close()
        if sys_conn: sys_conn.close()

if __name__ == '__main__':
    sync_data()
