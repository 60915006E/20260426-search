from flask import render_template, request, session, redirect, url_for, current_app
from app.admin import bp
from app.auth.routes import admin_required
from app.db_manager import log_audit, execute_update, execute_query, get_system_db_conn
import uuid

@bp.route('/fields', methods=['GET', 'POST'])
@admin_required
def field_settings():
    """管理動態欄位顯示狀態，寫入 SYSTEM_DB.DISPLAY_CONFIG"""
    if request.method == 'POST':
        try:
            # 全部重設為 N
            sql_reset = "UPDATE DISPLAY_CONFIG SET SHOW_IN_LIST='N', SHOW_IN_DETAIL='N'"
            execute_update(get_system_db_conn, sql_reset)
            
            # 從表單接收 'on' 狀態後，還原為 'Y'
            for key, value in request.form.items():
                if value == 'on' and key.startswith('list_'):
                    config_id = key.replace('list_', '')
                    update_sql = "UPDATE DISPLAY_CONFIG SET SHOW_IN_LIST = 'Y' WHERE CONFIG_ID = :1"
                    execute_update(get_system_db_conn, update_sql, [config_id])
                elif value == 'on' and key.startswith('detail_'):
                    config_id = key.replace('detail_', '')
                    update_sql = "UPDATE DISPLAY_CONFIG SET SHOW_IN_DETAIL = 'Y' WHERE CONFIG_ID = :1"
                    execute_update(get_system_db_conn, update_sql, [config_id])
                    
            log_audit('Admin_Config', session['user_id'], request.remote_addr, 'DISPLAY_CONFIG', "管理員動態抽換了系統顯示欄位")
            return redirect(url_for('admin.field_settings', msg="succ"))
        except Exception as e:
            current_app.logger.error(f"寫入 DISPLAY_CONFIG 錯誤: {str(e)}")
            return "系統發生錯誤無法寫入欄位控制庫", 500

    sql = "SELECT CONFIG_ID, DATA_TYPE, FIELD_NAME, FIELD_LABEL, SHOW_IN_LIST, SHOW_IN_DETAIL FROM DISPLAY_CONFIG ORDER BY DATA_TYPE, SORT_ORDER"
    fields = execute_query(get_system_db_conn, sql)
    
    msg = "資料庫變更已生效。" if request.args.get('msg') == 'succ' else ""
    return render_template('admin/fields.html', fields=fields, msg=msg)

@bp.route('/themes', methods=['GET', 'POST'])
@admin_required
def theme_settings():
    """管理主題館，寫入 SYSTEM_DB.THEME_PAVILION 避免實體 JSON"""
    if request.method == 'POST':
        theme_title = request.form.get('theme_title')
        theme_ids = request.form.get('theme_ids', '')
        
        if theme_title and theme_ids:
            # 正規化 ID (過濾空白並組合回逗號分隔字串存入 CLOB)
            id_list_arr = [i.strip() for i in theme_ids.replace('\n', ',').split(',') if i.strip()]
            id_list_str = ','.join(id_list_arr)
            
            theme_id = "THM_" + str(uuid.uuid4())[:8]
            
            sql = "INSERT INTO THEME_PAVILION (THEME_ID, THEME_NAME, ID_LIST) VALUES (:1, :2, :3)"
            try:
                execute_update(get_system_db_conn, sql, [theme_id, theme_title, id_list_str])
                log_audit('Admin_Theme', session['user_id'], request.remote_addr, theme_id, f"新增主題館：{theme_title} ({len(id_list_arr)}筆資料)")
                return redirect(url_for('admin.theme_settings', msg="succ"))
            except Exception as e:
                current_app.logger.error(f"寫入 THEME_PAVILION 失敗: {str(e)}")
                return "寫入主題館失敗", 500

    # 列出現有 DB 中的所有主題
    sql = "SELECT THEME_ID, THEME_NAME FROM THEME_PAVILION ORDER BY THEME_NAME"
    themes_data = execute_query(get_system_db_conn, sql)
                
    msg = "主題館設定已經記錄至 SYSTEM_DB。" if request.args.get('msg') == 'succ' else ""
    return render_template('admin/themes-new.html', themes_data=themes_data, msg=msg)
