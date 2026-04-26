from flask import Blueprint, render_template, request, jsonify, abort, session, redirect, url_for
from app.oracle_db import execute_query, build_search_sql
import traceback
import logging
import sys
from app.auth.routes import admin_required

# 建立 Blueprint，與系統原有架構完全獨立
search_test_bp = Blueprint('search_test', __name__, template_folder='templates', url_prefix='/search_test')

@search_test_bp.before_request
def require_login():
    """確保測試模組也適用於統一的登入安全邊界"""
    if 'user_id' not in session:
        return redirect(url_for('auth.login'))

# 獨立記錄檔 (測試模組專用)
logger = logging.getLogger('search_module')
logger.setLevel(logging.ERROR)

@search_test_bp.route('/', methods=['GET'])
def index():
    """
    搜尋測試模組首頁 - 提供基礎關鍵字搜尋介面
    """
    return render_template('search_test/index.html')

@search_test_bp.route('/advanced', methods=['GET'])
def advanced_search():
    """
    進階搜尋頁面 - 提供特定欄位 (標題、作者、年份) 搜尋
    """
    return render_template('search_test/advanced_search.html')

@search_test_bp.route('/results', methods=['GET', 'POST'])
def results():
    """
    搜尋結果列表頁面
    處理來自 index 或 advanced_search 的表單提交，查詢 Oracle DB 並回傳結果。
    """
    # 判斷是否為進階動態搜尋
    fields = request.form.getlist('field[]')
    ops = request.form.getlist('operator[]')
    vals = request.form.getlist('value[]')
    
    keyword = request.form.get('keyword', '').strip() or request.args.get('keyword', '').strip()
    
    advanced_filters = []
    # 如果是由動態 JS 送出的進階請求
    if fields and vals and len(fields) == len(vals):
        for i in range(len(fields)):
            if vals[i].strip():
                advanced_filters.append({
                    'field': fields[i],
                    'operator': ops[i] if i < len(ops) else 'AND',
                    'value': vals[i].strip()
                })
        
    try:
        # 重大資安法則：SQL 第一步永遠必須包含 OVC_PUBLIC_TYPE_CDE = 'Y'
        sql, parameters = build_search_sql(keyword, advanced_filters)
        
        records = _safe_execute_test_query(sql, parameters)
        
    except Exception as e:
        logger.error(f"Search Query Failed: {str(e)}\n{traceback.format_exc()}")
        records = []
        error_msg = f"查詢時發生錯誤，請聯絡系統管理員。錯誤訊息: {str(e)}"
        return render_template('search_test/results.html', records=records, error_msg=error_msg)

    return render_template('search_test/results.html', records=records, keyword=keyword)

@search_test_bp.route('/detail/<token>', methods=['GET'])
def get_detail(token):
    """
    單筆書目詳細資料頁面
    模擬檔案下載攔截機制
    """
    # 資安防呆鐵律：嚴格攔截機密文件
    # 若為「技術報告」，必須額外查詢主表確認 OVC_SECERT_LV_CDE = '一般' 始可下載，否則回傳 HTTP 403。
    # 這裡同樣必須遵守 OVC_PUBLIC_TYPE_CDE = 'Y'
    from itsdangerous import URLSafeSerializer
    from itsdangerous.exc import BadSignature
    from flask import current_app
    serializer = URLSafeSerializer(current_app.config['SECRET_KEY'], salt='permalink-salt')
    try:
        doc_id = serializer.loads(token)
    except BadSignature:
        abort(400, "無效或已損毀的連結。")

    from config import Config
    prefix = getattr(Config, 'DATA_DB_SCHEMA', 'SARCHOWNER.') if hasattr(Config, 'DATA_DB_SCHEMA') else ''
    
    sql = f"""
        SELECT *
        FROM {prefix}TBIRLIB_REPORT_MAIN 
        WHERE OVC_RP_NO = :doc_id 

          AND OVC_PUBLIC_TYPE_CDE = 'Y'
    """
    
    try:
        records = _safe_execute_test_query(sql, {'doc_id': doc_id})
        
        if not records:
            abort(404, description="找不到此公開文件或文件不存在。")
            
        record = records[0]
        
        # 針對技術報告，進一步查詢各子表內容，並以逗號分隔組合
        sub_tables = [
            ('TBIRLIB_RP_AUTHOR', 'OVN_RP_AUTHOR', 'OVN_RP_AUTHOR'),
            ('TBIRLIB_RP_LIB_TITLE', 'OVC_RP_LIB_TITLE', 'OVC_RP_LIB_TITLE'),
            ('TBIRLIB_RP_OTHER_TITLE', 'OVC_RP_OTHER_TITLE', 'OVC_RP_OTHER_TITLE'),
            ('TBIRLIB_RP_OTHER_NAME', 'OVN_RP_OTHER_NAME', 'OVN_RP_OTHER_NAME'),
            ('TBIRLIB_RP_KEYWORD', 'OVN_RP_KEYWORD', 'OVN_RP_KEYWORD'),
        ]
        for tbl, field, rec_key in sub_tables:
            sub_sql = f"SELECT {field} FROM {prefix}{tbl} WHERE OVC_RP_NO = :doc_id"
            sub_res = _safe_execute_test_query(sub_sql, {'doc_id': doc_id})
            vals = [r[field] for r in sub_res if r.get(field)]
            if vals:
                record[rec_key] = ', '.join(vals)
                
        # 針對 TBIRLIB_RP_PLAN 處理 (有兩個欄位)
        plan_sql = f"SELECT OVN_RP_PLAN_NAME, OVC_RP_PLAN_CDE FROM {prefix}TBIRLIB_RP_PLAN WHERE OVC_RP_NO = :doc_id"
        plan_res = _safe_execute_test_query(plan_sql, {'doc_id': doc_id})
        plan_names = [r['OVN_RP_PLAN_NAME'] for r in plan_res if r.get('OVN_RP_PLAN_NAME')]
        plan_cdes = [r['OVC_RP_PLAN_CDE'] for r in plan_res if r.get('OVC_RP_PLAN_CDE')]
        if plan_names: record['OVN_RP_PLAN_NAME'] = ', '.join(plan_names)
        if plan_cdes: record['OVC_RP_PLAN_CDE'] = ', '.join(plan_cdes)
        
    except Exception as e:
        logger.error(f"Detail Query Failed: {str(e)}\n{traceback.format_exc()}")
        abort(500, description="系統內部錯誤。")

    return render_template('search_test/detail.html', record=record)

@search_test_bp.route('/api/download/<doc_id>', methods=['GET'])
def api_download(doc_id):
    """
    此為模擬下載 API，示範強制檔案下載攔截機制。
    """
    from config import Config
    prefix = getattr(Config, 'DATA_DB_SCHEMA', 'SARCHOWNER.') if hasattr(Config, 'DATA_DB_SCHEMA') else ''
    
    sql = f"""
        SELECT '技術報告' AS DOC_TYPE, OVC_SECERT_LV_CDE, OVC_PUBLIC_TYPE_CDE 
        FROM {prefix}TBIRLIB_REPORT_MAIN 
        WHERE OVC_RP_NO = :doc_id 
          AND OVC_PUBLIC_TYPE_CDE = 'Y'
    """
    try:
        records = _safe_execute_test_query(sql, {'doc_id': doc_id})
        if not records:
            abort(404, description="找不到此文件。")
            
        record = records[0]
        
        # 關鍵攔截邏輯：是否為技術報告且非屬一般機密
        if record.get('DOC_TYPE') == '技術報告' and record.get('OVC_SECERT_LV_CDE') != '一般':
            abort(403, description="無權限下載此機敏等級之技術報告。")
            
        # 若無上述阻擋，則同意下載
        return jsonify({"status": "success", "message": "檔案開始下載..."})
        
    except Exception as e:
        logger.error(f"Download Failed: {str(e)}")
        abort(500, description="系統錯誤")

@search_test_bp.route('/admin', methods=['GET'])
@admin_required
def test_admin():
    """
    測試模組專用後台控制頁面，不涉及真實系統登入機制。
    """
    from app.config_manager import PortalConfigManager, COLUMN_MAP
    from app.db_manager import execute_query, get_system_db_conn
    
    users = execute_query(lambda: get_system_db_conn(), "SELECT USER_ID, USERNAME, ROLE FROM USERS")
    portal_config = PortalConfigManager.load()
    
    # Task02: 傳入完整的 COLUMN_MAP dict（含中文說明與資料類型），讓模板可呈現更豐富的欄位資訊
    return render_template('search_test/admin_dashboard.html',
                           users=users,
                           portal_config=portal_config,
                           all_columns=COLUMN_MAP)

@search_test_bp.route('/api/save_config', methods=['POST'])
@admin_required
def api_save_config():
    """保存前端 UI 傳來的入口網站設定"""
    from app.config_manager import PortalConfigManager
    try:
        data = request.json
        if PortalConfigManager.save(data):
            return jsonify({"status": "success", "message": "網站設定儲存成功！"})
        else:
            return jsonify({"status": "error", "message": "寫入設定檔失敗"}), 500
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500

@search_test_bp.route('/api/update_role', methods=['POST'])
@admin_required
def api_update_role():
    """更改系統使用者之身份權限"""
    try:
        data = request.json
        uid = data.get('user_id')
        role = data.get('role')
        if not uid or not role:
            return jsonify({"status": "error", "message": "參數短少"}), 400
        
        from app.db_manager import execute_update, get_system_db_conn
        execute_update(lambda: get_system_db_conn(), "UPDATE USERS SET ROLE = :1 WHERE USER_ID = :2", [role, uid])
        return jsonify({"status": "success", "message": f"成功修改 {uid} 權限為 {role}。"})
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


@search_test_bp.route('/api/sync_index', methods=['POST'])
@admin_required
def trigger_sync_index():
    import subprocess
    import os
    try:
        # 執行 sync_index.py 腳本，使用 sys.executable 確保跨平台相容
        script_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'sync_index.py')
        result = subprocess.run([sys.executable, script_path], capture_output=True, text=True, check=True)
        return jsonify({"status": "success", "message": "同步完成", "output": result.stdout})
    except subprocess.CalledProcessError as e:
        logger.error(f"Sync Index Failed: {e.stderr}")
        return jsonify({"status": "error", "message": f"同步失敗: {e.stderr}"}), 500
    except Exception as e:
        logger.error(f"Sync Index Failed: {str(e)}")
        return jsonify({"status": "error", "message": str(e)}), 500

# --- 模擬輔助程式 (已整合 SQLite，移除假資料並直接執行真實查詢) ---
def _safe_execute_test_query(sql, parameters):
    """
    包裝 execute_query，正式切換至 SQLite / Oracle 雙模式，移除假資料。
    """
    return execute_query(sql, parameters)
