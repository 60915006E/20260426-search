import json
import logging
from datetime import date, datetime
import oracledb
# 從新架構引入
from app.db_manager import get_data_db_conn, get_system_db_conn

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger('sync_index')

class CustomJSONEncoder(json.JSONEncoder):
    """處理日期欄位序列化"""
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
    """執行大表查詢並轉化為 bulk insert 需要的結構"""
    cursor = conn.cursor()
    try:
        cursor.execute(sql)
        columns = [col[0] for col in cursor.description]
        
        insert_data = []
        for row in cursor.fetchall():
            row_dict = dict(zip(columns, row))
            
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
            
            exact_data_json = json.dumps(row_dict, cls=CustomJSONEncoder, ensure_ascii=False)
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
    """主要同步邏輯：嚴格遵守 OVC_PUBLIC_TYPE_CDE = 'Y' 原則"""
    logger.info("開始執行【完全體】資料庫快取同步作業...")
    data_conn = None
    sys_conn = None
    
    # 這裡採用寫死的 Prefix 確保腳本可脫離 Flask Context 執行
    prefix = 'IRLIB.'
    
    try:
        data_conn = get_data_db_conn()
        sys_conn = get_system_db_conn()
        
        # 定義四大表查詢
        sql_report = f"""
        SELECT
            '1_' || A.OVC_RP_NO AS UNIQUE_ID, A.OVC_RP_NO AS SYS_NO, '技術報告' AS DATA_TYPE, 1 AS TYPE_SORT_ORDER,
            A.OVN_RP_NAME AS TITLE, A.OVN_SUMMARY AS SUMMARY, A.OVN_RP_AUTHOR_LIST AS AUTHOR, A.ODT_PUBLIC_DATE AS PUBLISH_DATE,
            A.OVC_SECRET_LV_CDE AS SECRET_LV_CDE, A.OVC_YEAR AS YEAR, A.OVN_RP_MAIN_AUTHOR_DEPT_NAME AS DEPT_NAME,
            (SELECT LISTAGG(OVC_RP_LIB_TITLE, ', ') WITHIN GROUP (ORDER BY OVC_RP_LIB_TITLE) FROM {prefix}VI_IRLIB_RP_LIB_TITLE WHERE OVC_RP_NO = A.OVC_RP_NO) AS RP_LIB_TITLE
        FROM {prefix}VI_IRLIB_REPORT_MAIN A
        WHERE A.OVC_PUBLIC_TYPE_CDE = 'Y'
        """
        
        sql_history = f"""
        SELECT 
            '2_' || OVC_HS_NO AS UNIQUE_ID, OVC_HS_NO AS SYS_NO, '史政' AS DATA_TYPE, 2 AS TYPE_SORT_ORDER,
            OVN_HS_NAME AS TITLE, OVC_HS_SUMMARY AS SUMMARY, NULL AS AUTHOR, ODT_HS_EVENT_DATE AS PUBLISH_DATE,
            '一般' AS SECRET_LV_CDE, OVC_HS_PULISH_YEAE AS YEAR, OVN_HA_UNIT_NAME AS DEPT_NAME
        FROM {prefix}VI_IRLIB_HISTORY_MAIN
        WHERE OVC_PUBLIC_TYPE_CDE = 'Y'
        """
        
        sql_paper = f"""
        SELECT 
            '3_' || OVC_PAPER_ID AS UNIQUE_ID, OVC_PAPER_ID AS SYS_NO, '逸光報' AS DATA_TYPE, 3 AS TYPE_SORT_ORDER,
            OVN_PAPER_NAME AS TITLE, NULL AS SUMMARY, OVN_PAPER_AUTHOR AS AUTHOR, NULL AS PUBLISH_DATE,
            '一般' AS SECRET_LV_CDE, NULL AS YEAR, NULL AS DEPT_NAME
        FROM {prefix}VI_IRLIB_PAPER_MAIN
        WHERE OVC_PUBLIC_TYPE_CDE = 'Y'
        """
        
        sql_photo = f"""
        SELECT 
            '4_' || OVC_TO_NO AS UNIQUE_ID, OVC_TO_NO AS SYS_NO, '史政照片' AS DATA_TYPE, 4 AS TYPE_SORT_ORDER,
            OVC_TO_NAME AS TITLE, OVN_TO_SUMMARY AS SUMMARY, OVN_TO_PEOPLE AS AUTHOR, ODT_TO_DATE AS PUBLISH_DATE,
            '一般' AS SECRET_LV_CDE, NULL AS YEAR, OVC_TO_APPLY_DEPT1_NAME || OVC_TO_APPLY_DEPT2_NAME AS DEPT_NAME
        FROM {prefix}VI_IRLIB_PHOTO_MAIN
        WHERE OVC_PUBLIC_TYPE_CDE = 'Y'
        """
        
        logger.info("提取技術報告...")
        report_data = fetch_and_transform(data_conn, sql_report)
        logger.info("提取史政...")
        history_data = fetch_and_transform(data_conn, sql_history)
        logger.info("提取逸光報...")
        paper_data = fetch_and_transform(data_conn, sql_paper)
        logger.info("提取史政照片...")
        photo_data = fetch_and_transform(data_conn, sql_photo)
        
        all_data = report_data + history_data + paper_data + photo_data
        
        # 清空與寫入快取
        sys_cursor = sys_conn.cursor()
        try:
            logger.info("清空 SYSTEM_DB 實體表 GLOBAL_SEARCH_INDEX...")
            sys_cursor.execute("TRUNCATE TABLE GLOBAL_SEARCH_INDEX")
            
            logger.info(f"準備寫入 {len(all_data)} 筆檢索索引...")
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
            logger.info("快取庫巨量同步寫入完成！")
            
        except Exception as e:
            sys_conn.rollback()
            logger.error(f"寫入 SYSTEM_DB GLOBAL_SEARCH_INDEX 發生錯誤: {str(e)}")
            raise
        finally:
            sys_cursor.close()
            
    except Exception as e:
        logger.error(f"排程崩潰: {str(e)}")
    finally:
        if data_conn: data_conn.close()
        if sys_conn: sys_conn.close()

if __name__ == '__main__':
    sync_data()
