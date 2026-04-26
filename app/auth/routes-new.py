from functools import wraps
from flask import render_template, request, session, redirect, url_for, current_app, abort
from werkzeug.security import check_password_hash
from app.auth import bp
# 注意此處呼叫 -new 版本
from app.db_manager import execute_query, log_audit, get_system_db_conn

def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            return redirect(url_for('auth.login'))
        return f(*args, **kwargs)
    return decorated_function

def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            return redirect(url_for('auth.login'))
        if session.get('role') != 'ADMIN':
            log_audit('IDOR_Blocked', session['user_id'], request.remote_addr, request.path, "嘗試入侵未授權後台")
            abort(403, "權限不足：必須具備系統管理者身分。")
        return f(*args, **kwargs)
    return decorated_function

@bp.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        
        try:
            # 廢除硬編碼，使用 SYSTEM_DB 雜湊比對
            sql = "SELECT USER_ID, USERNAME, PASSWORD_HASH, ROLE FROM USERS WHERE USERNAME = :1"
            res = execute_query(get_system_db_conn, sql, [username])
            
            if res and check_password_hash(res[0]['PASSWORD_HASH'], password):
                session.clear() # 防 Session Fixation
                session.permanent = True 
                session['user_id'] = res[0]['USER_ID']
                session['username'] = res[0]['USERNAME']
                session['role'] = res[0]['ROLE']
                
                log_audit('Login', session['user_id'], request.remote_addr, username, "真實驗證登入成功")
                return redirect(url_for('search.index'))
            else:
                log_audit('Login', None, request.remote_addr, username, "登入失敗：帳號或密碼錯誤")
                return render_template('auth/login.html', error="帳號或密碼錯誤。")
        except Exception as e:
            current_app.logger.error(f"Login Error (DB Auth): {str(e)}")
            return render_template('auth/login.html', error="系統資料庫認證服務發生錯誤。")
            
    return render_template('auth/login.html')

@bp.route('/logout')
def logout():
    user_id = session.get('user_id')
    if user_id:
        log_audit('Logout', user_id, request.remote_addr, session.get('username'), "使用者安全登出")
    session.clear()
    return redirect(url_for('auth.login'))
