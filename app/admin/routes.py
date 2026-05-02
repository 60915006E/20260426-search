from flask import render_template, request, session, redirect, url_for, current_app
from app.admin import bp
from app.auth.routes import admin_required
from app.db_manager import log_audit
import json
import os
from config import Config

@bp.route('/fields', methods=['GET', 'POST'])
@admin_required
def field_settings():
    """後台介面：針對四種類別資料動態決定哪些隱藏、哪些顯示。改為 JSON 驅動本機檔案"""
    if request.method == 'POST':
        try:
            with open(Config.FIELDS_CONFIG_PATH, 'r', encoding='utf-8') as f:
                fields_config = json.load(f)
                
            # 全部重設為 N
            for field in fields_config:
                field['SHOW_IN_LIST'] = 'N'
                field['SHOW_IN_DETAIL'] = 'N'
                
            # 根據提交資料更新
            for key, value in request.form.items():
                if value == 'on' and key.startswith('list_'):
                    config_id = key.replace('list_', '')
                    for field in fields_config:
                        if field['CONFIG_ID'] == config_id:
                            field['SHOW_IN_LIST'] = 'Y'
                elif value == 'on' and key.startswith('detail_'):
                    config_id = key.replace('detail_', '')
                    for field in fields_config:
                        if field['CONFIG_ID'] == config_id:
                            field['SHOW_IN_DETAIL'] = 'Y'
                            
            with open(Config.FIELDS_CONFIG_PATH, 'w', encoding='utf-8') as f:
                json.dump(fields_config, f, ensure_ascii=False, indent=2)
                    
            log_audit('Admin_Config', session['user_id'], request.remote_addr, 'fields_config.json', "管理員動態抽換了系統顯示的白名單查詢欄位")
            return redirect(url_for('admin.field_settings', msg="succ"))
        except Exception as e:
            current_app.logger.error(f"後台更新設定錯誤(JSON): {str(e)}")
            return "系統發生錯誤無法寫入安全設定", 500

    try:
        with open(Config.FIELDS_CONFIG_PATH, 'r', encoding='utf-8') as f:
            fields = json.load(f)
    except Exception as e:
        fields = []
        current_app.logger.error(f"無法讀取 fields_config.json: {str(e)}")
        
    msg = "變更已生效。防範 IDOR 架構已鎖定。" if request.args.get('msg') == 'succ' else ""
    return render_template('admin/fields.html', fields=fields, msg=msg)


@bp.route('/themes', methods=['GET', 'POST'])
@admin_required
def theme_settings():
    """管理員介面：提供管理員輸入標題與系統號列表，存檔為新的主題館 JSON"""
    if request.method == 'POST':
        theme_title = request.form.get('theme_title')
        theme_ids = request.form.get('theme_ids', '')
        theme_filename = request.form.get('theme_filename')
        
        if theme_title and theme_ids and theme_filename:
            # 允許逗號或斷行分隔
            id_list = [i.strip() for i in theme_ids.replace('\n', ',').split(',') if i.strip()]
            
            theme_data = {
                "title": theme_title,
                "sys_nos": id_list
            }
            
            if not theme_filename.endswith('.json'):
                theme_filename += '.json'
                
            file_path = os.path.join(Config.THEMES_DIR, theme_filename)
            
            try:
                with open(file_path, 'w', encoding='utf-8') as f:
                    json.dump(theme_data, f, ensure_ascii=False, indent=2)
                log_audit('Admin_Theme', session['user_id'], request.remote_addr, theme_filename, f"建立或更新主題館：{theme_title}")
                return redirect(url_for('admin.theme_settings', msg="succ"))
            except Exception as e:
                current_app.logger.error(f"寫入主題館檔案失敗: {str(e)}")
                return "寫入主題館檔案失敗", 500
                
    themes_list = []
    try:
        if os.path.exists(Config.THEMES_DIR):
            for f in os.listdir(Config.THEMES_DIR):
                if f.endswith('.json'):
                    themes_list.append(f)
    except Exception as e:
        current_app.logger.error(f"讀取主題館資料夾失敗: {str(e)}")
                
    msg = "主題館設定已存檔。" if request.args.get('msg') == 'succ' else ""
    return render_template('admin/themes.html', themes=themes_list, msg=msg)

@bp.route('/audit_logs', methods=['GET'])
@admin_required
def audit_logs_view():
    """管理員介面：稽核日誌查詢 (F-05)"""
    log_file_path = os.path.join(current_app.root_path, '..', 'logs', 'system_audit.log')
    logs = []
    
    # 搜尋條件
    q_user = request.args.get('user', '').strip()
    q_date = request.args.get('date', '').strip()
    
    try:
        if os.path.exists(log_file_path):
            with open(log_file_path, 'r', encoding='utf-8') as f:
                for line in f:
                    if not line.strip():
                        continue
                    if q_user and f"[{q_user}]" not in line and q_user not in line:
                        continue
                    if q_date and q_date not in line:
                        continue
                    logs.append(line.strip())
        logs.reverse() # 新的在前面
    except Exception as e:
        current_app.logger.error(f"讀取稽核日誌失敗: {str(e)}")
        
    return render_template('admin/audit_logs.html', logs=logs, q_user=q_user, q_date=q_date)

@bp.route('/users', methods=['GET', 'POST'])
@admin_required
def manage_users():
    from app.db_manager import execute_query, execute_update, get_system_db_conn
    from werkzeug.security import generate_password_hash

    if request.method == 'POST':
        action   = request.form.get('action')
        user_id  = request.form.get('user_id')
        username = request.form.get('username')
        password = request.form.get('password')
        role     = request.form.get('role', 'testuser')

        if action == 'add':
            hashed_pw = generate_password_hash(password, method='pbkdf2:sha256')
            execute_update(
                lambda: get_system_db_conn(),
                "INSERT INTO USERS (USER_ID, USERNAME, PASSWORD, ROLE) VALUES (:1, :2, :3, :4)",
                [user_id, username, hashed_pw, role]
            )
        elif action == 'reset':
            hashed_pw = generate_password_hash(password, method='pbkdf2:sha256')
            execute_update(
                lambda: get_system_db_conn(),
                "UPDATE USERS SET PASSWORD = :1 WHERE USER_ID = :2",
                [hashed_pw, user_id]
            )
        elif action == 'delete':
            execute_update(
                lambda: get_system_db_conn(),
                "DELETE FROM USERS WHERE USER_ID = :1",
                [user_id]
            )
        return redirect(url_for('admin.manage_users'))

    # ── Server-side pagination + search (Task 3) ──────────────────────────
    from config import Config as _Cfg
    PAGE_SIZE = 50
    try:
        page = max(1, int(request.args.get('page', 1)))
    except ValueError:
        page = 1
    offset = (page - 1) * PAGE_SIZE

    q_search = request.args.get('q', '').strip()
    db_mode  = getattr(_Cfg, 'DATA_DB_MODE', 'ORACLE')

    if q_search:
        like_val = f"%{q_search}%"
        where    = "WHERE USER_ID LIKE :1 OR USERNAME LIKE :2"
        base_params = [like_val, like_val]
    else:
        where       = ""
        base_params = []

    # Count total
    count_sql = f"SELECT COUNT(*) AS TOTAL FROM USERS {where}"
    count_res = execute_query(lambda: get_system_db_conn(), count_sql, base_params)
    total_users = (count_res[0].get('TOTAL', 0) or 0) if count_res else 0
    total_pages = max(1, (total_users + PAGE_SIZE - 1) // PAGE_SIZE)

    # Fetch page
    if db_mode == 'SQLITE':
        page_sql = (
            f"SELECT USER_ID, USERNAME, ROLE FROM USERS {where}"
            f" ORDER BY USER_ID LIMIT {PAGE_SIZE} OFFSET {offset}"
        )
    else:
        page_sql = (
            f"SELECT USER_ID, USERNAME, ROLE FROM USERS {where}"
            f" ORDER BY USER_ID"
            f" OFFSET {offset} ROWS FETCH NEXT {PAGE_SIZE} ROWS ONLY"
        )
    users = execute_query(lambda: get_system_db_conn(), page_sql, base_params)

    return render_template(
        'admin/users.html',
        users=users,
        page=page,
        total_pages=total_pages,
        total_users=total_users,
        q_search=q_search,
    )

@bp.route('/health', methods=['GET'])
@admin_required
def system_health():
    from app.db_manager import get_data_db_conn, get_system_db_conn, execute_query
    from datetime import datetime
    import os
    
    # Ping DATA_DB
    data_db_status = 'OK'
    try:
        conn = get_data_db_conn()
        cursor = conn.cursor()
        mode = getattr(Config, 'DATA_DB_MODE', 'ORACLE')
        cursor.execute("SELECT 1 FROM DUAL" if mode == 'ORACLE' else "SELECT 1")
        cursor.fetchone()
        conn.close()
    except Exception as e:
        data_db_status = f'Error: {str(e)}'
        
    # SYSTEM_DB 統計
    try:
        res_idx = execute_query(lambda: get_system_db_conn(), "SELECT COUNT(*) AS C FROM GLOBAL_SEARCH_INDEX", [])
        idx_count = res_idx[0]['C'] if res_idx else 0
        
        mode = getattr(Config, 'DATA_DB_MODE', 'ORACLE')
        if mode == 'SQLITE':
            hist_sql = "SELECT USER_ID, KEYWORD, CREATED_AT FROM SEARCH_HISTORY ORDER BY CREATED_AT DESC LIMIT 10"
        else:
            hist_sql = "SELECT USER_ID, KEYWORD, CREATED_AT FROM SEARCH_HISTORY ORDER BY CREATED_AT DESC FETCH FIRST 10 ROWS ONLY"
            
        recent_searches = execute_query(lambda: get_system_db_conn(), hist_sql, [])
    except Exception as e:
        current_app.logger.error(f"Health check stats error: {e}")
        idx_count = 0
        recent_searches = []
        
    last_sync = '未知'
    # 這裡假設 SQLite 資料庫路徑，若為 Oracle 則顯示資料庫模式
    if getattr(Config, 'DATA_DB_MODE', 'ORACLE') == 'SQLITE':
        db_path = getattr(Config, 'SYSTEM_DB_URI', 'local_system.db')
        if os.path.exists(db_path):
            last_sync = datetime.fromtimestamp(os.path.getmtime(db_path)).strftime('%Y-%m-%d %H:%M:%S')
    else:
        last_sync = 'Oracle 雲端同步模式'


    return render_template('admin/health.html', data_db_status=data_db_status, idx_count=idx_count, recent_searches=recent_searches, last_sync=last_sync)
