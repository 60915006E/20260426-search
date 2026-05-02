import urllib.parse
from io import BytesIO
import pandas as pd
import re
import sys
import os
import json
from collections import Counter
from flask import render_template, request, Response, abort, current_app, send_file, session, jsonify
from app.search import bp
from app.db_manager import execute_query, execute_update, get_system_db_conn, get_data_db_conn, log_audit
from app.auth.routes import login_required, admin_required, topicadmin_required
from config import Config
import traceback

@bp.context_processor
def inject_config():
    from app.config_manager import PortalConfigManager, COLUMN_MAP
    return {
        'portal_config': PortalConfigManager.load(),
        'COLUMN_MAP': COLUMN_MAP
    }

import time
import os

_global_stats_cache = {'data': {}, 'time': 0}
_active_users = {}

def get_footer_stats():
    global _global_stats_cache, _active_users
    now = time.time()
    
    # 統計上線人數 (15 分鐘內活動視為在線)
    from flask import session, current_app
    uid = session.get('user_id')
    if uid:
        _active_users[uid] = now
    
    # 清理超時的 user
    _active_users = {k: v for k, v in _active_users.items() if now - v < 900}
    
    if now - _global_stats_cache['time'] < 300 and _global_stats_cache['data']:
        _global_stats_cache['data']['online'] = len(_active_users)
        return _global_stats_cache['data']
        
    stats = {'full_text': 0, 'summary': 0, 'online': len(_active_users), 'visits': 0, 'searches': 0}
    prefix = getattr(current_app.config, 'DATA_DB_SCHEMA', '') if hasattr(current_app.config, 'DATA_DB_SCHEMA') else ''
    
    try:
        # 已公開全文
        sql_ft = f"""
            SELECT SUM(cnt) as TOTAL FROM (
                SELECT COUNT(1) as cnt FROM {prefix}VI_IRLIB_REPORT_MAIN WHERE OVC_PUBLIC_TYPE_CDE = 'Y' AND OVC_RP_NO IN (SELECT OVC_SYS_NO FROM {prefix}VI_IRLIB_FILE)
                UNION ALL
                SELECT COUNT(1) as cnt FROM {prefix}VI_IRLIB_HISTORY_MAIN WHERE OVC_PUBLIC_TYPE_CDE = 'Y' AND OVC_RP_NO IN (SELECT OVC_SYS_NO FROM {prefix}VI_IRLIB_FILE)
                UNION ALL
                SELECT COUNT(1) as cnt FROM {prefix}VI_IRLIB_PHOTO_MAIN WHERE OVC_PUBLIC_TYPE_CDE = 'Y' AND OVC_RP_NO IN (SELECT OVC_SYS_NO FROM {prefix}VI_IRLIB_FILE)
                UNION ALL
                SELECT COUNT(1) as cnt FROM {prefix}VI_IRLIB_PAPER_MAIN WHERE OVC_PUBLIC_TYPE_CDE = 'Y' AND OVC_RP_NO IN (SELECT OVC_SYS_NO FROM {prefix}VI_IRLIB_FILE)
            )
        """
        res_ft = execute_query(lambda: get_data_db_conn(), sql_ft)
        if res_ft and res_ft[0]:
            stats['full_text'] = res_ft[0].get('TOTAL', res_ft[0].get('total', 0)) or 0
    except Exception as e:
        current_app.logger.error(f"Full text stats error: {e}")

    try:
        # 書目與摘要
        sql_sum = f"""
            SELECT SUM(cnt) as TOTAL FROM (
                SELECT COUNT(1) as cnt FROM {prefix}VI_IRLIB_REPORT_MAIN WHERE OVC_PUBLIC_TYPE_CDE = 'Y'
                UNION ALL
                SELECT COUNT(1) as cnt FROM {prefix}VI_IRLIB_HISTORY_MAIN WHERE OVC_PUBLIC_TYPE_CDE = 'Y'
                UNION ALL
                SELECT COUNT(1) as cnt FROM {prefix}VI_IRLIB_PHOTO_MAIN WHERE OVC_PUBLIC_TYPE_CDE = 'Y'
                UNION ALL
                SELECT COUNT(1) as cnt FROM {prefix}VI_IRLIB_PAPER_MAIN WHERE OVC_PUBLIC_TYPE_CDE = 'Y'
            )
        """
        res_sum = execute_query(lambda: get_data_db_conn(), sql_sum)
        if res_sum and res_sum[0]:
            stats['summary'] = res_sum[0].get('TOTAL', res_sum[0].get('total', 0)) or 0
    except Exception as e:
        current_app.logger.error(f"Summary stats error: {e}")

    try:
        # 檢索次數
        sql_search = "SELECT COUNT(1) as TOTAL FROM SEARCH_HISTORY WHERE CREATED_AT >= '2026-01-01'"
        res_search = execute_query(lambda: get_system_db_conn(), sql_search)
        if res_search and res_search[0]:
            stats['searches'] = res_search[0].get('TOTAL', res_search[0].get('total', 0)) or 0
    except Exception as e:
        current_app.logger.error(f"Search stats error: {e}")

    # 訪客人次 (讀取 log)
    try:
        from config import Config
        log_file = os.path.join(Config.LOGS_DIR, 'system_audit.log')
        if os.path.exists(log_file):
            visits = 0
            with open(log_file, 'r', encoding='utf-8') as f:
                for line in f:
                    if '[Login]' in line and '登入成功' in line and '2026' in line:
                        visits += 1
            stats['visits'] = visits
    except Exception as e:
        current_app.logger.error(f"Visits stats error: {e}")

    _global_stats_cache['data'] = stats
    _global_stats_cache['time'] = now
    return stats

@bp.route('/')
@login_required
def index():
    try:
        log_audit('View', session.get('user_id'), request.remote_addr, 'Index', "瀏覽首頁")
        
        pop_sql = """
            SELECT KEYWORD FROM SEARCH_HISTORY 
            GROUP BY KEYWORD 
            ORDER BY COUNT(*) DESC 
            LIMIT 5
        """
        top_keywords = execute_query(lambda: get_system_db_conn(), pop_sql)
        
        newest_sql = """
            SELECT TITLE, SUMMARY, DATA_TYPE, SYS_NO, UNIQUE_ID, SECRET_LV_CDE, AUTHOR, DEPT_NAME, YEAR
            FROM GLOBAL_SEARCH_INDEX 
            ORDER BY PUBLISH_DATE DESC NULLS LAST 
            LIMIT 10
        """
        newest_items = execute_query(lambda: get_system_db_conn(), newest_sql)
        
        from app.theme_manager import ThemeManager
        themes = ThemeManager.load_all()
        # 最新建立的主題標記：簡單假設列表最後一個為最新，或者直接將全部傳入
        
        stats = get_footer_stats()
        
        return render_template('index.html', top_keywords=top_keywords, newest_items=newest_items, themes=themes, stats=stats)
    except Exception as e:
        current_app.logger.error(f"首頁載入失敗: {str(e)}")
        return "系統發生錯誤，無法載入首頁", 500


@bp.route('/browse')
@login_required
def browse():
    from config import Config
    prefix = getattr(Config, 'DATA_DB_SCHEMA', '') if hasattr(Config, 'DATA_DB_SCHEMA') else ''
    
    def get_stats(table, year_col, dept_col=None):
        # 核心鐵律：過濾 OVC_PUBLIC_TYPE_CDE = 'Y'
        year_sql = f"SELECT {year_col} as year, COUNT(*) as count FROM {prefix}{table} WHERE OVC_PUBLIC_TYPE_CDE = 'Y' GROUP BY {year_col} ORDER BY {year_col} DESC"
        year_stats = execute_query(lambda: get_data_db_conn(), year_sql)
        
        dept_stats = []
        if dept_col:
            dept_sql = f"SELECT {dept_col} as dept, COUNT(*) as count FROM {prefix}{table} WHERE OVC_PUBLIC_TYPE_CDE = 'Y' GROUP BY {dept_col} ORDER BY count DESC"
            dept_stats = execute_query(lambda: get_data_db_conn(), dept_sql)
            
        return {'years': year_stats, 'depts': dept_stats}

    def get_single_stats(table, col, label):
        sql = f"SELECT {col} as {label}, COUNT(*) as count FROM {prefix}{table} WHERE OVC_PUBLIC_TYPE_CDE = 'Y' GROUP BY {col} ORDER BY count DESC"
        return execute_query(lambda: get_data_db_conn(), sql)

    # 技術報告 stats
    tech_stats = get_stats('VI_IRLIB_REPORT_MAIN', 'OVC_YEAR', 'OVC_HOST_NAME')
    tech_stats['sec_levels'] = get_single_stats('VI_IRLIB_REPORT_MAIN', 'OVC_SECRET_LV_NAME', 'sec_lvl')
    
    # 史政 stats
    history_stats = get_stats('VI_IRLIB_HISTORY_MAIN', 'OVC_HS_PULISH_YEAE', 'OVN_HA_BELONG')
    history_stats['categories'] = get_single_stats('VI_IRLIB_HISTORY_MAIN', 'OVC_HS_CAT_NAME', 'cat_name')
    
    # 史政照片 stats
    photo_year_expr = "substr(ODT_TO_DATE, 1, 4)"
    photo_stats = get_stats('VI_IRLIB_PHOTO_MAIN', photo_year_expr, 'OVC_TO_APPLY_DEPT1_NAME')
    
    # 逸光報 stats
    paper_year_expr = "substr(ODT_PRI_DATE, 1, 4)"
    paper_stats = get_stats('VI_IRLIB_PAPER_MAIN', paper_year_expr)
    
    stats = {
        '技術報告': tech_stats,
        '史政': history_stats,
        '史政照片': photo_stats,
        '逸光報': paper_stats
    }
    
    return render_template('search_test/browse.html', stats=stats)
@bp.route('/search')
@login_required
def do_search():
    """
    Task02: 主要檢索功能入口。
    不再依賴 GLOBAL_SEARCH_INDEX，直接透過 build_search_sql 查詢 DATA_DB。
    支援分表分類（UNION ALL）、分頁、字雲、Facets。
    """
    from app.oracle_db import build_search_sql, execute_query as oracle_execute
    try:
        q = request.args.get('q', '').strip()
        try:
            page = int(request.args.get('page', 1))
            if page < 1:
                page = 1
        except ValueError:
            page = 1

        if q:
            insert_hist_sql = "INSERT INTO SEARCH_HISTORY (USER_ID, KEYWORD) VALUES (:1, :2)"
            execute_update(lambda: get_system_db_conn(), insert_hist_sql, [session.get('user_id'), q])
            log_audit('Search', session.get('user_id'), request.remote_addr, q, "執行關鍵字檢索")
        else:
            log_audit('Search', session.get('user_id'), request.remote_addr, None, "瀏覽全系統清單")

        # 處理分類瀏覽跳轉過來的年度或單位過濾
        year_filter = request.args.get('year')
        dept_filter = request.args.get('dept')
        sec_lvl_filter = request.args.get('sec_lvl')
        cat_name_filter = request.args.get('cat_name')
        
        browse_filters = []
        if year_filter:
            browse_filters.append({'category': '年度', 'operator': 'AND', 'value': year_filter})
        if dept_filter:
            browse_filters.append({'category': '單位', 'operator': 'AND', 'value': dept_filter})
        if sec_lvl_filter:
            browse_filters.append({'category': '機密等級', 'operator': 'AND', 'value': sec_lvl_filter})
        if cat_name_filter:
            browse_filters.append({'category': '類型', 'operator': 'AND', 'value': cat_name_filter})

        data_types = request.args.getlist('data_type') or request.args.getlist('data_types')
        sort_by = request.args.get('sort', 'relevance')
        items_per_page = current_app.config.get('ITEMS_PER_PAGE', 50)
        offset = (page - 1) * items_per_page

        # 建構 UNION ALL SQL（Task04）
        base_sql, param_dict = build_search_sql(
            keyword=q,
            advanced_filters=browse_filters if browse_filters else None,
            data_types=data_types if data_types else None,
        )

        # 計算總筆數：去除 ORDER BY 後包裝計數子查詢
        sql_without_order = base_sql.split(' ORDER BY ')[0]
        count_sql = f"SELECT COUNT(*) AS TOTAL FROM ({sql_without_order}) C"
        try:
            count_res = oracle_execute(count_sql, param_dict)
            total_items = count_res[0].get('TOTAL', 0) if count_res else 0
        except Exception:
            total_items = 0
        total_pages = max(1, (total_items + items_per_page - 1) // items_per_page)

        # 分頁：SQLite 用 LIMIT/OFFSET；Oracle 用 OFFSET...FETCH
        db_mode = current_app.config.get('DATA_DB_MODE', 'ORACLE')
        if db_mode == 'SQLITE':
            paged_sql = f"{base_sql} LIMIT {items_per_page} OFFSET {offset}"
        else:
            paged_sql = f"{base_sql} OFFSET {offset} ROWS FETCH NEXT {items_per_page} ROWS ONLY"

        results = oracle_execute(paged_sql, param_dict)

        start_page = max(1, page - 3)
        end_page = min(total_pages, page + 3)
        page_range = list(range(start_page, end_page + 1))

        # 字雲（Bigram）
        text_corpus = ""
        for item in results:
            text_corpus += " " + str(item.get('TITLE', '')) + " " + str(item.get('SUMMARY', ''))
        cleaned_text = re.sub(r'[^\u4e00-\u9fa5]+', '', text_corpus)
        bigrams = [cleaned_text[i:i+2] for i in range(len(cleaned_text)-1)]
        word_freq = Counter(bigrams).most_common(25)
        word_cloud = []
        if word_freq:
            max_freq = max(freq for _, freq in word_freq)
            min_freq = min(freq for _, freq in word_freq)
            for word, freq in word_freq:
                size = 1.2 if max_freq == min_freq else 0.8 + ((freq - min_freq) / (max_freq - min_freq)) * 1.0
                word_cloud.append({'word': word, 'size': f"{size}rem", 'freq': freq})

        # Facets：從當頁結果計算
        year_facets_raw = Counter(str(r.get('YEAR', ''))[:4] for r in results if r.get('YEAR'))
        dept_facets_raw = Counter(r.get('DEPT_NAME', '') for r in results if r.get('DEPT_NAME'))
        year_facets = [{'YEAR': k, 'C': v} for k, v in year_facets_raw.most_common(10)]
        dept_facets = [{'DEPT_NAME': k, 'C': v} for k, v in dept_facets_raw.most_common(10)]

        return render_template(
            'unified_results.html',
            results=results,
            q=q,
            year='',
            dept='',
            author='',
            sort=sort_by,
            selected_types=data_types,
            page=page,
            total_items=total_items,
            total_pages=total_pages,
            page_range=page_range,
            year_facets=year_facets,
            dept_facets=dept_facets,
            word_cloud=word_cloud,
        )
    except Exception as e:
        current_app.logger.error(f"關鍵字查詢失敗: {str(e)}\n{traceback.format_exc()}")
        log_audit('Error', session.get('user_id'), request.remote_addr, '', f"檢索異常: {str(e)}")
        return "系統發生錯誤，無法執行搜尋", 500



import os
import json
from config import Config

@bp.route('/theme/<theme_name>')
@login_required
def theme_view(theme_name):
    """主題館功能：從 ThemeManager 載入對應清單，再從 DATA_DB 利用 OFFSET/FETCH 抓回清單"""
    # 統一使用 ThemeManager 讀取，移除重複的 JSON 直接讀取無效代碼
    from app.theme_manager import ThemeManager
    theme = ThemeManager.load(theme_name)
    if not theme:
        abort(404, "找不到該主題館")

    theme_title = theme['title']
    sys_nos = theme['sys_nos']
    
    selected_types = request.args.getlist('data_types')
    
    page = request.args.get('page', 1, type=int)
    items_per_page = 10
    offset = (page - 1) * items_per_page
    
    try:
        from app.db_manager import execute_query, get_data_db_conn
        if not sys_nos:
            return render_template('theme.html', theme_title=theme_title, results=[], page=1, total_items=0, total_pages=0, selected_types=selected_types)
            
        bind_vars = [f":{i+1}" for i in range(len(sys_nos))]
        bind_clause = ", ".join(bind_vars)
        params = sys_nos.copy()
        
        prefix = current_app.config.get('DATA_DB_SCHEMA', 'IRLIB.')
        
        # 添加類別過濾條件（修正：正確將欄位與清單比對，而非固定字串）
        type_filter = ""
        if selected_types:
            type_binds = [f":{len(params)+i+1}" for i in range(len(selected_types))]
            type_filter = f" AND DATA_TYPE IN ({', '.join(type_binds)})"
            params.extend(selected_types)
        
        count_sql = f"""
            SELECT COUNT(*) AS TOTAL 
            FROM {prefix}VI_IRLIB_REPORT_MAIN 
            WHERE OVC_RP_NO IN ({bind_clause}){type_filter}
        """
        count_res = execute_query(lambda: get_data_db_conn(), count_sql, params)
        total_items = count_res[0].get('TOTAL', 0) if count_res else 0
        total_pages = (total_items + items_per_page - 1) // items_per_page
        
        db_mode = current_app.config.get('DATA_DB_MODE', 'ORACLE')
        if db_mode == 'SQLITE':
            pagination_clause = f"LIMIT {items_per_page} OFFSET {offset}"
        else:
            pagination_clause = f"OFFSET {offset} ROWS FETCH NEXT {items_per_page} ROWS ONLY"

        search_sql = f"""
            SELECT '技術報告' AS DATA_TYPE, OVC_RP_NO AS SYS_NO, OVC_PUBLISH_DATE AS PUBLISH_DATE, OVC_SECRET_LV_CDE AS SECRET_LV_CDE,
                   A.*
            FROM {prefix}VI_IRLIB_REPORT_MAIN A
            WHERE OVC_RP_NO IN ({bind_clause}){type_filter}
            ORDER BY OVC_PUBLISH_DATE DESC
            {pagination_clause}
        """
        results = execute_query(lambda: get_data_db_conn(), search_sql, params)
        
        # Mapping TITLE, SUMMARY, DEPT_NAME properly to handle both OVN and OVC naming formats securely
        for r in results:
            r['TITLE'] = r.get('OVN_RP_NAME') or r.get('OVC_RP_NAME', '無標题')
            r['SUMMARY'] = r.get('OVN_SUMMARY') or r.get('OVC_RP_SUMMARIES', '')
            r['DEPT_NAME'] = r.get('OVC_PUBLISH_UNIT', '')
        
        start_page = max(1, page - 3)
        end_page = min(total_pages, page + 3)
        page_range = list(range(start_page, end_page + 1))
        
        log_audit('View_Theme', session.get('user_id'), request.remote_addr, theme_name, f"瀏覽主題館: {theme_title} (第{page}頁)")
        
        return render_template(
            'theme.html', 
            theme_title=theme_title,
            results=results,
            page=page, 
            total_items=total_items, 
            total_pages=total_pages,
            page_range=page_range,
            selected_types=selected_types
        )
    except Exception as e:
        import traceback
        current_app.logger.error(f"查詢主題館失敗: {str(e)}\n{traceback.format_exc()}")
        return f"系統發生錯誤，無法載入資料庫內容: {str(e)}", 500

@bp.route('/advanced', methods=['GET'])
@login_required
def advanced_search():
    return render_template('search_test/advanced_search.html')

@bp.route('/results', methods=['GET', 'POST'])
@login_required
def results_view():
    """
    進階搜尋結果頁面。
    Task06: field[] 接收的是 8 種語意類型（標題/作者/...），
    轉換為 build_search_sql 所需的 'category' 格式。
    """
    from app.oracle_db import build_search_sql, execute_query as oracle_execute
    fields = request.form.getlist('field[]')      # 語意類型：標題/作者/...
    ops = request.form.getlist('operator[]')
    vals = request.form.getlist('value[]')
    keyword = request.form.get('keyword', '').strip() or request.args.get('keyword', '').strip()
    data_types = request.form.getlist('data_type') or request.args.getlist('data_type')

    # 將前端的 field[]='標題' 轉化為 advanced_filters 的 'category' 格式
    advanced_filters = []
    if fields and vals and len(fields) == len(vals):
        for i in range(len(fields)):
            if vals[i].strip():
                advanced_filters.append({
                    'category': fields[i],  # Task06: 使用 'category' key
                    'operator': ops[i] if i < len(ops) else 'AND',
                    'value': vals[i].strip()
                })

    try:
        sql, param_dict = build_search_sql(
            keyword=keyword,
            advanced_filters=advanced_filters,
            data_types=data_types if data_types else None,
        )
        records = oracle_execute(sql, param_dict)
    except Exception as e:
        current_app.logger.error(f"Search Query Failed: {str(e)}\n{traceback.format_exc()}")
        records = []
        error_msg = f"查詢時發生錯誤，請聯絡系統管理員。錯誤訊息: {str(e)}"
        return render_template('search_test/results.html', records=records, error_msg=error_msg)

    return render_template('search_test/results.html', records=records, keyword=keyword)


@bp.route('/api/mini_search', methods=['POST'])
@topicadmin_required
def api_mini_search():
    from app.oracle_db import build_search_sql
    from app.search_module import _safe_execute_test_query
    fields = request.form.getlist('field[]')
    ops = request.form.getlist('operator[]')
    vals = request.form.getlist('value[]')
    
    advanced_filters = []
    if fields and vals and len(fields) == len(vals):
        for i in range(len(fields)):
            if vals[i].strip():
                advanced_filters.append({
                    'field': fields[i],
                    'operator': ops[i] if i < len(ops) else 'AND',
                    'value': vals[i].strip()
                })
    try:
        sql, parameters = build_search_sql("", advanced_filters)
        records = _safe_execute_test_query(sql, parameters)
        
        # Format for JSON
        res_list = []
        for r in records[:50]:
            res_list.append({
                'OVC_RP_NO': r.get('OVC_RP_NO') or r.get('DOC_ID'),
                'TITLE': r.get('TITLE') or r.get('DOC_TITLE', '無標題'),
                'DEPT_NAME': r.get('DEPT_NAME') or r.get('DOC_AUTHOR', '')
            })
        return {"status": "success", "records": res_list}
    except Exception as e:
        return {"status": "error", "message": str(e)}, 500

@bp.route('/detail/<token>', methods=['GET'])
@login_required
def get_detail(token):
    from itsdangerous import URLSafeSerializer
    from itsdangerous.exc import BadSignature
    serializer = URLSafeSerializer(current_app.config['SECRET_KEY'], salt='permalink-salt')
    try:
        doc_id = serializer.loads(token)
    except BadSignature:
        abort(400, "無效或已損毀的連結 (防護 IDOR 存取)。")
        
    from config import Config
    from app.search_module import _safe_execute_test_query
    prefix = getattr(Config, 'DATA_DB_SCHEMA', 'IRLIB.') if hasattr(Config, 'DATA_DB_SCHEMA') else ''
    sql = f"""
        SELECT *
        FROM {prefix}VI_IRLIB_REPORT_MAIN 
        WHERE OVC_RP_NO = :doc_id 
          AND OVC_PUBLIC_TYPE_CDE = 'Y'
    """
    try:
        records = _safe_execute_test_query(sql, {'doc_id': doc_id})
        if not records:
            # TODO: 目前 get_detail 僅實作技術報告，若要支援其他三表詳目可於此處擴充查詢
            abort(404, description="找不到此公開文件或文件不存在。")
        record = records[0]
        
        # 針對技術報告，進一步查詢各子表內容，並以逗號分隔組合
        sub_tables = [
            ('VI_IRLIB_RP_AUTHOR', 'OVN_RP_AUTHOR', 'OVN_RP_AUTHOR'),
            ('VI_IRLIB_RP_LIB_TITLE', 'OVC_RP_LIB_TITLE', 'OVC_RP_LIB_TITLE'),
            ('VI_IRLIB_RP_OTHER_TITLE', 'OVC_RP_OTHER_TITLE', 'OVC_RP_OTHER_TITLE'),
            ('VI_IRLIB_RP_OTHER_NAME', 'OVN_RP_OTHER_NAME', 'OVN_RP_OTHER_NAME'),
            ('VI_IRLIB_RP_KEYWORD', 'OVN_RP_KEYWORD', 'OVN_RP_KEYWORD'),
        ]
        for tbl, field, rec_key in sub_tables:
            sub_sql = f"SELECT {field} FROM {prefix}{tbl} WHERE OVC_RP_NO = :doc_id"
            sub_res = _safe_execute_test_query(sub_sql, {'doc_id': doc_id})
            vals = [r[field] for r in sub_res if r.get(field)]
            if vals:
                record[rec_key] = ', '.join(vals)
                
        # 針對 VI_IRLIB_RP_PLAN 處理 (有兩個欄位)
        plan_sql = f"SELECT OVN_RP_PLAN_NAME, OVC_RP_PLAN_CDE FROM {prefix}VI_IRLIB_RP_PLAN WHERE OVC_RP_NO = :doc_id"
        plan_res = _safe_execute_test_query(plan_sql, {'doc_id': doc_id})
        plan_names = [r['OVN_RP_PLAN_NAME'] for r in plan_res if r.get('OVN_RP_PLAN_NAME')]
        plan_cdes = [r['OVC_RP_PLAN_CDE'] for r in plan_res if r.get('OVC_RP_PLAN_CDE')]
        if plan_names: record['OVN_RP_PLAN_NAME'] = ', '.join(plan_names)
        if plan_cdes: record['OVC_RP_PLAN_CDE'] = ', '.join(plan_cdes)
        
        # 相關文件：以相同 OVC_PUBLISH_UNIT 或 OVC_RP_CAT_NAME 查詢前 5 筆
        dept_name = record.get('OVC_PUBLISH_UNIT') or record.get('OVN_RP_MAIN_AUTHOR_DEPT_NAME')
        cat_name = record.get('OVC_RP_CAT_NAME')
        
        sys_conn_func = lambda: get_system_db_conn()
        related_sql = """
            SELECT SYS_NO, TITLE, DATA_TYPE 
            FROM GLOBAL_SEARCH_INDEX 
            WHERE SYS_NO != :1 AND (DEPT_NAME = :2 OR SEARCH_TEXT LIKE :3)
            LIMIT 5
        """
        related_docs = execute_query(sys_conn_func, related_sql, [doc_id, dept_name, f"%{cat_name}%" if cat_name else ""])
        
        # 產生永久網址 (簽署的 Token) 依然可用
        permalink_token = token
        
    except Exception as e:
        current_app.logger.error(f"Detail Query Failed: {str(e)}\n{traceback.format_exc()}")
        abort(500, description="系統內部錯誤。")

    return render_template('search_test/detail.html', record=record, related_docs=related_docs, permalink_token=permalink_token)

@bp.route('/share/<token>')
def permalink_view(token):
    return get_detail(token)

@bp.route('/api/suggestions')
@login_required
def autocomplete_suggestions():
    q = request.args.get('q', '').strip()
    user_id = session.get('user_id')
    if not q:
        return jsonify([])
    sql = """
        SELECT KEYWORD FROM SEARCH_HISTORY 
        WHERE USER_ID = :1 AND KEYWORD LIKE :2
        GROUP BY KEYWORD 
        ORDER BY COUNT(*) DESC LIMIT 5
    """
    results = execute_query(lambda: get_system_db_conn(), sql, [user_id, f"%{q}%"])
    return jsonify([r.get('KEYWORD') for r in results])

@bp.route('/api/saved_searches', methods=['GET', 'POST'])
@login_required
def saved_searches():
    user_id = session.get('user_id')
    if request.method == 'POST':
        data = request.json
        name = data.get('name')
        conditions = json.dumps(data.get('conditions', {}), ensure_ascii=False)
        from app.db_manager import execute_update
        execute_update(lambda: get_system_db_conn(), 
                       "INSERT INTO SAVED_SEARCHES (USER_ID, SEARCH_NAME, CONDITIONS_JSON) VALUES (:1, :2, :3)", 
                       [user_id, name, conditions])
        return jsonify({"status": "success"})
    
    # GET
    sql = "SELECT ROWID, SEARCH_NAME, CONDITIONS_JSON, CREATED_AT FROM SAVED_SEARCHES WHERE USER_ID = :1 ORDER BY CREATED_AT DESC"
    results = execute_query(lambda: get_system_db_conn(), sql, [user_id])
    res = []
    for r in results:
        res.append({
            "id": r.get('ROWID'),
            "name": r.get('SEARCH_NAME'),
            "conditions": json.loads(r.get('CONDITIONS_JSON', '{}')),
            "created_at": r.get('CREATED_AT')
        })
    return jsonify(res)

@bp.route('/api/saved_searches/<int:sid>', methods=['DELETE'])
@login_required
def delete_saved_search(sid):
    user_id = session.get('user_id')
    from app.db_manager import execute_update
    execute_update(lambda: get_system_db_conn(), "DELETE FROM SAVED_SEARCHES WHERE ROWID = :1 AND USER_ID = :2", [sid, user_id])
    return jsonify({"status": "success"})



@bp.route('/theme_admin', methods=['GET'])
@topicadmin_required
def theme_admin():
    from app.theme_manager import ThemeManager
    themes = ThemeManager.load_all()
    return render_template('theme_admin.html', themes=themes)

@bp.route('/theme_admin/edit/<theme_name>', methods=['GET'])
@topicadmin_required
def theme_edit(theme_name):
    from app.theme_manager import ThemeManager
    theme = ThemeManager.load(theme_name)
    if not theme:
        # 新增模式
        theme = {"title": "", "sys_nos": []}
    return render_template('theme_edit.html', theme_name=theme_name, theme=theme)

@bp.route('/api/theme/save', methods=['POST'])
@topicadmin_required
def api_theme_save():
    from app.theme_manager import ThemeManager
    data = request.json
    theme_name = data.get('theme_name')
    title = data.get('title')
    sys_nos = data.get('sys_nos', [])
    if not theme_name or not title:
        return {"status": "error", "message": "主題名稱與代號為必填。"}, 400
    ThemeManager.update_theme(theme_name, title, sys_nos)
    return {"status": "success", "message": "主題館儲存成功。"}

@bp.route('/download/<data_type>/<sys_no>')
@login_required
def file_download(data_type, sys_no):
    try:
        # 嚴防白名單繞過與 IDOR
        allowed_types = ['技術報告', '史政', '史政照片', '逸光報']
        if data_type not in allowed_types:
            log_audit('IDOR_Blocked', session.get('user_id'), request.remote_addr, sys_no, f"未授權或無效之資料類別存取 ({data_type})")
            abort(400, "無效的資料類型請求")

        log_audit('Download_Attempt', session.get('user_id'), request.remote_addr, sys_no, f"嘗試下載 {data_type}")
        
        # 依規則：DATA_DB 主表檢核，且必須補上 OVC_PUBLIC_TYPE_CDE = 'Y' 作為公開之鐵律
        prefix = current_app.config.get('DATA_DB_SCHEMA', 'IRLIB.')
        
        if data_type == '技術報告':
            check_sql = f"""
                SELECT OVC_SECRET_LV_CDE FROM {prefix}VI_IRLIB_REPORT_MAIN 
                WHERE OVC_RP_NO = :1 AND OVC_PUBLIC_TYPE_CDE = 'Y'
            """
            chk_res = execute_query(lambda: get_data_db_conn(), check_sql, [sys_no])
            
            # 若身份為 USER，只能載一般 (ADMIN 亦遵守此鐵律，以防洩密，除非後續擴充設定)
            if not chk_res or chk_res[0].get('OVC_SECRET_LV_CDE') != '一般':
                log_audit('Download_Blocked', session.get('user_id'), request.remote_addr, sys_no, "極度機密或未公開屬性，拒絕下載")
                abort(403, "權限不足：非「一般」密等之技術報告或未公開資料禁止下載")
        
        # 尋找檔案 ID (OVC_GUID)
        file_sql = f"SELECT OVC_GUID FROM {prefix}VI_IRLIB_FILE WHERE OVC_SYS_NO = :1"
        file_res = execute_query(lambda: get_data_db_conn(), file_sql, [sys_no])
        
        if not file_res:
             log_audit('Download_Failed', session.get('user_id'), request.remote_addr, sys_no, "無法尋獲資料表內之實體指標")
             return "檔案清單中查無此檔案紀錄", 404
             
        guid = file_res[0]['OVC_GUID']
        log_audit('Download_Success', session.get('user_id'), request.remote_addr, guid, "檔案通過權限檢核順利下載")
        
        mock_content = b"Mocked File BIN Data for Validated Download Request."
        return Response(
            mock_content, 
            mimetype="application/octet-stream", 
            headers={"Content-Disposition": f"attachment;filename=secure_download_{sys_no}.bin"}
        )
        
    except Exception as e:
        current_app.logger.error(f"檔案下載失敗 ({sys_no}): {str(e)}")
        return "檔案下載伺服器發生異常", 500

@bp.route('/export')
@login_required
def export_data():
    try:
        q = request.args.get('q', '').strip()
        fmt = request.args.get('format', 'excel').lower()
        log_audit('Export_Attempt', session.get('user_id'), request.remote_addr, q, f"嘗試匯出全表 {fmt}")
        
        where_clause = "1=1"
        params = []
        if q:
            where_clause = "SEARCH_TEXT LIKE :1"
            params.append(f"%{q}%")
            
        search_sql = f"""
            SELECT DATA_TYPE, SYS_NO, TITLE, SUMMARY, AUTHOR, PUBLISH_DATE, YEAR, DEPT_NAME, SECRET_LV_CDE
            FROM GLOBAL_SEARCH_INDEX 
            WHERE {where_clause}
            ORDER BY TYPE_SORT_ORDER ASC, SYS_NO DESC 
        """
        results = execute_query(lambda: get_system_db_conn(), search_sql, params)
        
        if not results:
            return "查無資料可供匯出 Excel", 404
            
        df = pd.DataFrame(results)
        df.rename(columns={
            'DATA_TYPE': '資料類型', 'SYS_NO': '系統識別碼', 'TITLE': '標題',
            'SUMMARY': '摘要', 'AUTHOR': '作者/相關人員', 'PUBLISH_DATE': '發布/發生日期',
            'YEAR': '年度', 'DEPT_NAME': '單位名稱', 'SECRET_LV_CDE': '機密等級'
        }, inplace=True)
        
        safe_q = "".join([c for c in q if c.isalnum()])
        base_name = f"export_{safe_q if safe_q else 'all'}"
        
        output = BytesIO()
        if fmt == 'csv':
            df.to_csv(output, index=False, encoding='utf-8-sig')
            filename = f"{base_name}.csv"
            mimetype = 'text/csv'
        elif fmt == 'txt':
            # 書目格式 txt 輸出
            txt_content = ""
            for idx, row in df.iterrows():
                for col in df.columns:
                    txt_content += f"{col}: {row[col]}\n"
                txt_content += "="*50 + "\n"
            output.write(txt_content.encode('utf-8'))
            filename = f"{base_name}.txt"
            mimetype = 'text/plain'
        else: # default excel
            with pd.ExcelWriter(output, engine='openpyxl') as writer:
                df.to_excel(writer, index=False, sheet_name='防滲透系統機密匯出')
            filename = f"{base_name}.xlsx"
            mimetype = 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
            
        output.seek(0)
        
        log_audit('Export_Success', session.get('user_id'), request.remote_addr, filename, f"成功匯出 {len(results)} 筆")
        
        return send_file(
            output, 
            as_attachment=True, 
            download_name=filename, 
            mimetype=mimetype
        )
        
    except Exception as e:
        current_app.logger.error(f"匯出發生錯誤: {str(e)}")
        log_audit('Export_Error', session.get('user_id'), request.remote_addr, q, f"匯出錯誤: {str(e)}")
        return "匯出時發生系統防呆攔截或異常狀況", 500

@bp.route('/api/trigger_sync', methods=['POST'])
@admin_required
def trigger_sync_index():
    import subprocess
    try:
        # 使用 sys.executable 而非硬編碼路徑，確保 Windows/Linux 相容
        script_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'init_test_db.py')
        result = subprocess.run([sys.executable, script_path], capture_output=True, text=True, check=True)
        return jsonify({"status": "success", "message": "快取同步與重建成功！", "output": result.stdout})
    except subprocess.CalledProcessError as e:
        return jsonify({"status": "error", "message": f"快取同步失敗：{e.stderr}"}), 500
    except Exception as e:
        return jsonify({"status": "error", "message": f"快取同步失敗：{str(e)}"}), 500

@bp.route('/api/suggestions')
@login_required
def api_suggestions():
    q = request.args.get('q', '').strip()
    if not q:
        return jsonify([])
    try:
        # 從歷史紀錄中找出類似的關鍵字 (SQLite 語法)
        sql = "SELECT DISTINCT KEYWORD FROM SEARCH_HISTORY WHERE KEYWORD LIKE :1 LIMIT 10"
        results = execute_query(lambda: get_system_db_conn(), sql, [f"%{q}%"])
        suggestions = [r['KEYWORD'] for r in results]
        return jsonify(suggestions)
    except Exception as e:
        current_app.logger.error(f"Suggestions error: {e}")
        return jsonify([])
