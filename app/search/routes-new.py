import urllib.parse
from io import BytesIO
import pandas as pd
from flask import render_template, request, Response, abort, current_app, send_file, session
from app.search import bp
from app.db_manager import execute_query, execute_update, get_system_db_conn, get_data_db_conn, log_audit
from app.auth.routes import login_required

@bp.route('/')
@login_required
def index():
    try:
        log_audit('View', session.get('user_id'), request.remote_addr, 'Index', "進入系統首頁")
        
        # 首頁展示最新 10 筆 GLOBAL_SEARCH_INDEX 快取
        newest_sql = """
            SELECT TITLE, SUMMARY, DATA_TYPE, SYS_NO, UNIQUE_ID, SECERT_LV_CDE
            FROM GLOBAL_SEARCH_INDEX 
            ORDER BY PUBLISH_DATE DESC NULLS LAST 
            FETCH FIRST 10 ROWS ONLY
        """
        newest_items = execute_query(get_system_db_conn, newest_sql)
        
        return render_template('index-new.html', newest_items=newest_items)
    except Exception as e:
        current_app.logger.error(f"首頁載入失敗: {str(e)}")
        return "系統發生錯誤，無法載入首頁", 500

@bp.route('/search')
@login_required
def do_search():
    try:
        q = request.values.get('q', '').strip()
        data_types = request.values.getlist('data_types')
        allowed_types = ['技術報告', '史政', '史政照片', '逸光報']
        selected_types = [t for t in data_types if t in allowed_types]

        try:
            page = int(request.values.get('page', 1))
            if page < 1: page = 1
        except ValueError:
            page = 1
            
        if q:
            log_audit('Search', session.get('user_id'), request.remote_addr, q, "執行全域快取檢索")
        else:
            log_audit('Search', session.get('user_id'), request.remote_addr, None, "瀏覽全域快取清單")
            
        items_per_page = current_app.config.get('ITEMS_PER_PAGE', 50)
        offset = (page - 1) * items_per_page
        
        where_clause = "1=1"
        params = []
        if q:
            where_clause = "SEARCH_TEXT LIKE :1"
            params.append(f"%{q}%")
            
        if selected_types:
            t_binds = []
            for t in selected_types:
                idx = len(params) + 1
                t_binds.append(f":{idx}")
                params.append(t)
            where_clause += f" AND DATA_TYPE IN ({','.join(t_binds)})"
            
        count_sql = f"SELECT COUNT(*) AS TOTAL FROM GLOBAL_SEARCH_INDEX WHERE {where_clause}"
        count_res = execute_query(get_system_db_conn, count_sql, params)
        total_items = count_res[0].get('TOTAL', 0) if count_res else 0
        total_pages = (total_items + items_per_page - 1) // items_per_page
        
        search_sql = f"""
            SELECT UNIQUE_ID, DATA_TYPE, TYPE_SORT_ORDER, TITLE, SUMMARY, AUTHOR, PUBLISH_DATE, YEAR, DEPT_NAME, SECERT_LV_CDE, SYS_NO, EXACT_DATA_JSON
            FROM GLOBAL_SEARCH_INDEX 
            WHERE {where_clause}
            ORDER BY TYPE_SORT_ORDER ASC, SYS_NO DESC 
            OFFSET {offset} ROWS FETCH NEXT {items_per_page} ROWS ONLY
        """
        results = execute_query(get_system_db_conn, search_sql, params)
        
        start_page = max(1, page - 3)
        end_page = min(total_pages, page + 3)
        page_range = list(range(start_page, end_page + 1))
        
        return render_template(
            'unified_results.html', 
            results=results, 
            q=q, 
            selected_types=selected_types,
            page=page, 
            total_items=total_items, 
            total_pages=total_pages,
            page_range=page_range
        )
    except Exception as e:
        current_app.logger.error(f"聯合檢索失敗: {str(e)}")
        log_audit('Error', session.get('user_id'), request.remote_addr, q, f"檢索異常: {str(e)}")
        return "系統發生錯誤，無法執行搜尋", 500

@bp.route('/theme/<theme_id>')
@login_required
def theme_view(theme_id):
    """主題館功能：從 SYSTEM_DB 抽取 CLOB，再拿 ID 向 DATA_DB 取貨"""
    try:
        sql = "SELECT THEME_NAME, ID_LIST FROM THEME_PAVILION WHERE THEME_ID = :1"
        theme_res = execute_query(get_system_db_conn, sql, [theme_id])
        if not theme_res:
            abort(404, "找不到該主題館")
            
        theme_title = theme_res[0].get('THEME_NAME', '未命名主題')
        id_list_str = theme_res[0].get('ID_LIST', '')
        
        if hasattr(id_list_str, 'read'): # If it's a LOB object
            id_list_str = id_list_str.read()
            
        sys_nos = [i.strip() for i in id_list_str.split(',') if i.strip()]
        
        if not sys_nos:
            return render_template('theme-new.html', theme_title=theme_title, results=[], total_items=0, page_range=[1], page=1, total_pages=1)
            
        try:
            page = int(request.values.get('page', 1))
            if page < 1: page = 1
        except ValueError:
            page = 1
            
        data_types = request.values.getlist('data_types')
        allowed_types = ['技術報告', '史政', '史政照片', '逸光報']
        selected_types = [t for t in data_types if t in allowed_types]
        if not selected_types:
            selected_types = allowed_types  # 如果沒過濾且沒勾選，預設查全部支援的表
            
        items_per_page = current_app.config.get('ITEMS_PER_PAGE', 50)
        offset = (page - 1) * items_per_page
        
        bind_vars = [f":{i+1}" for i in range(len(sys_nos))]
        bind_clause = ",".join(bind_vars)
        params = sys_nos + ["Y"]  # OVC_PUBLIC_TYPE_CDE = 'Y'
        
        prefix = current_app.config.get('DATA_DB_SCHEMA', 'SARCHOWNER.')
        
        # 準備各資料類型的查詢 SQL
        data_tables = {
            '技術報告': f"SELECT '技術報告' AS DATA_TYPE, OVC_RP_NO AS SYS_NO, OVN_RP_NAME AS TITLE, OVN_SUMMARY AS SUMMARY, OVN_RP_MAIN_AUTHOR_DEPT_NAME AS DEPT_NAME, ODT_PUBLIC_DATE AS PUBLISH_DATE, OVC_SECERT_LV_CDE AS SECERT_LV_CDE FROM {prefix}TBIRLIB_REPORT_MAIN WHERE OVC_RP_NO IN ({bind_clause}) AND OVC_PUBLIC_TYPE_CDE = :public_cde",
            '史政': f"SELECT '史政' AS DATA_TYPE, OVC_HS_NO AS SYS_NO, OVN_HS_NAME AS TITLE, OVC_HS_SUMMARY AS SUMMARY, OVN_HA_UNIT_NAME AS DEPT_NAME, ODT_HS_EVENT_DATE AS PUBLISH_DATE, '一般' AS SECERT_LV_CDE FROM {prefix}TRIRLIB_HISTORY_MAIN WHERE OVC_HS_NO IN ({bind_clause}) AND OVC_PUBLIC_TYPE_CDE = :public_cde",
            '史政照片': f"SELECT '史政照片' AS DATA_TYPE, OVC_TO_NO AS SYS_NO, OVC_TO_NAME AS TITLE, OVN_TO_SUMMARY AS SUMMARY, OVC_TO_APPLY_DEPT1_NAME || OVC_TO_APPLY_DEPT2_NAME AS DEPT_NAME, ODT_TO_DATE AS PUBLISH_DATE, '一般' AS SECERT_LV_CDE FROM {prefix}TRIRLIB_PHOTO_MAIN WHERE OVC_TO_NO IN ({bind_clause}) AND OVC_PUBLIC_TYPE_CDE = :public_cde",
            '逸光報': f"SELECT '逸光報' AS DATA_TYPE, OVC_PAPER_ID AS SYS_NO, OVN_PAPER_NAME AS TITLE, NULL AS SUMMARY, NULL AS DEPT_NAME, NULL AS PUBLISH_DATE, '一般' AS SECERT_LV_CDE FROM {prefix}TRIRLIB_PAPER_MAIN WHERE OVC_PAPER_ID IN ({bind_clause}) AND OVC_PUBLIC_TYPE_CDE = :public_cde"
        }
        
        union_queries = []
        for stype in selected_types:
            if stype in data_tables:
                union_queries.append(data_tables[stype])
                
        if not union_queries:
            union_sql = "SELECT '無' AS DATA_TYPE FROM DUAL WHERE 1=0"
        else:
            union_sql = " UNION ALL ".join(union_queries)
            
        count_sql = f"""
            SELECT COUNT(*) AS TOTAL 
            FROM ({union_sql})
        """
        
        count_res = execute_query(get_data_db_conn, count_sql, params)
        total_items = count_res[0].get('TOTAL', 0) if count_res else 0
        total_pages = (total_items + items_per_page - 1) // items_per_page
        
        search_sql = f"""
            SELECT * FROM ({union_sql})
            ORDER BY PUBLISH_DATE DESC NULLS LAST 
            OFFSET {offset} ROWS FETCH NEXT {items_per_page} ROWS ONLY
        """
        results = execute_query(get_data_db_conn, search_sql, params)
        
        start_page = max(1, page - 3)
        end_page = min(total_pages, page + 3)
        page_range = list(range(start_page, end_page + 1))
        
        log_audit('View_Theme', session.get('user_id'), request.remote_addr, theme_id, f"瀏覽 DB 型態主題館: {theme_title}")
        
        return render_template(
            'theme.html', 
            theme_title=theme_title,
            results=results,
            selected_types=selected_types,
            page=page, 
            total_items=total_items, 
            total_pages=total_pages,
            page_range=page_range
        )
    except Exception as e:
        current_app.logger.error(f"查詢主題館失敗: {str(e)}")
        return "系統發生錯誤，無法載入資料庫內的主題館資料", 500

@bp.route('/download/<data_type>/<sys_no>')
@login_required
def file_download(data_type, sys_no):
    try:
        allowed_types = ['技術報告', '史政', '史政照片', '逸光報']
        if data_type not in allowed_types:
            log_audit('IDOR_Blocked', session.get('user_id'), request.remote_addr, sys_no, f"無效資料存取 ({data_type})")
            abort(400, "無效的資料類型請求")

        log_audit('Download_Attempt', session.get('user_id'), request.remote_addr, sys_no, f"嘗試下載 {data_type}")
        prefix = current_app.config.get('DATA_DB_SCHEMA', 'SARCHOWNER.')
        
        # 嚴守資安鐵律：技術報告必須檢查 「一般」 密等與 「公開」 Y
        if data_type == '技術報告':
            check_sql = f"""
                SELECT OVC_SECERT_LV_CDE FROM {prefix}TBIRLIB_REPORT_MAIN 
                WHERE OVC_RP_NO = :1 AND OVC_PUBLIC_TYPE_CDE = 'Y'
            """
            chk_res = execute_query(get_data_db_conn, check_sql, [sys_no])
            
            if not chk_res or chk_res[0].get('OVC_SECERT_LV_CDE') != '一般':
                log_audit('Download_Blocked', session.get('user_id'), request.remote_addr, sys_no, "阻擋極度機密或未公開屬性檔案之下載")
                abort(403, "權限不足：非「一般」密等之技術報告或未公開資料禁止下載")
        
        # 尋找檔案指標
        file_sql = f"SELECT OVC_GUID FROM {prefix}TBIRLIB_FILE WHERE OVC_SYS_NO = :1"
        file_res = execute_query(get_data_db_conn, file_sql, [sys_no])
        
        if not file_res:
             log_audit('Download_Failed', session.get('user_id'), request.remote_addr, sys_no, "無對應檔案指摽")
             return "檔案清單中查無此檔案", 404
             
        guid = file_res[0]['OVC_GUID']
        log_audit('Download_Success', session.get('user_id'), request.remote_addr, guid, "檔案通過終極鐵律檢核下載中")
        
        mock_content = b"Mocked File BIN Data for Validated Download Request. (From System DB Architecture)"
        return Response(
            mock_content, 
            mimetype="application/octet-stream", 
            headers={"Content-Disposition": f"attachment;filename=validated_secure_download_{sys_no}.bin"}
        )
        
    except Exception as e:
        current_app.logger.error(f"檔案下載異常 ({sys_no}): {str(e)}")
        return "檔案下載安全檢核系統通訊異常", 500
