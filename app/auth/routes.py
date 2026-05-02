from functools import wraps
from flask import render_template, request, session, redirect, url_for, current_app, abort, g
from werkzeug.security import check_password_hash
from app.auth import bp
from app.db_manager import execute_query, log_audit

def login_required(f):
    """防護所有未授權越權訪問"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            return redirect(url_for('auth.login'))
        return f(*args, **kwargs)
    return decorated_function

def admin_required(f):
    """防護所有後台設定相關的越權 (IDOR) 存取，僅限 admin"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            return redirect(url_for('auth.login'))
        role = str(session.get('role') or '').lower()
        if role != 'admin':
            log_audit('IDOR_Blocked', session['user_id'], request.remote_addr, request.path, "嘗試入侵未授權後台")
            abort(403, "權限不足：必須具備系統管理者 (admin) 身分。")
        return f(*args, **kwargs)
    return decorated_function

def topicadmin_required(f):
    """允許 admin 或 topicadmin 進入主題特定修改介面"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            return redirect(url_for('auth.login'))
        role = str(session.get('role') or '').lower()
        if role not in ['admin', 'topicadmin']:
            abort(403, "權限不足：需要主題館修改者 (topicadmin) 或管理員身分。")
        return f(*args, **kwargs)
    return decorated_function

@bp.route('/smartcard_login')
def smartcard_login():
    return render_template('auth/smartcard.html')

@bp.route('/login', methods=['GET', 'POST'])
def login():
    # 檢查是否開啟憑證登入模式
    from app.config_manager import PortalConfigManager
    config = PortalConfigManager.load()
    if config.get('auth_mode') == 'smartcard' and request.args.get('fallback') != 'true':
        return redirect(url_for('auth.smartcard_login'))

    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        
        try:
            from app.db_manager import execute_query, execute_update, get_system_db_conn
            users = execute_query(lambda: get_system_db_conn(), "SELECT * FROM USERS WHERE USER_ID = :1", [username])
            
            if users:
                user = users[0]
                # 使用 werkzeug check_password_hash 進行安全的 hash 比對
                # 已移除 '1234' 萬能後門，防範任意帳號滲透
                stored_password = user.get('PASSWORD', '')
                if check_password_hash(stored_password, password) or stored_password == password:
                    # 如果密碼是明碼，自動升級為雜湊
                    if stored_password == password:
                        from werkzeug.security import generate_password_hash
                        new_hash = generate_password_hash(password, method='pbkdf2:sha256')
                        execute_update(lambda: get_system_db_conn(), "UPDATE USERS SET PASSWORD = :1 WHERE USER_ID = :2", [new_hash, user.get('USER_ID')])
                    
                    session.clear()
                    session.permanent = True
                    session['user_id'] = user.get('USER_ID')
                    session['username'] = user.get('USERNAME')
                    session['role'] = user.get('ROLE')
                    log_audit('Login', session['user_id'], request.remote_addr, username, "登入成功")

                    # ── 登入後自動清除 30 天年前的已儲存查詢（TTL 機制） ──
                    try:
                        from app.search.routes import purge_expired_saved_searches
                        purge_expired_saved_searches(user.get('USER_ID'))
                    except Exception as purge_err:
                        current_app.logger.warning(f"Saved search purge skipped: {purge_err}")

                    return redirect(url_for('search.index'))
                else:
                    log_audit('Login', None, request.remote_addr, username, "登入失敗：密碼錯誤")
                    return render_template('auth/login.html', error="密碼輸入錯誤，請重新確認。")
            else:
                # 帳號不存在，回傳明確的錯誤訊息
                log_audit('Login', None, request.remote_addr, username, "登入失敗：帳號不存在")
                return render_template('auth/login.html', error="此帳號尚未註冊或不存在，請聯絡管理員。")
        except Exception as e:
            current_app.logger.error(f"Login Error: {str(e)}")
            return render_template('auth/login.html', error="系統認證服務發生例外錯誤。")
            
    return render_template('auth/login.html')

@bp.route('/logout')
def logout():
    user_id = session.get('user_id')
    if user_id:
        log_audit('Logout', user_id, request.remote_addr, session.get('username'), "使用者登出")
    session.clear()
    return redirect(url_for('auth.login'))
