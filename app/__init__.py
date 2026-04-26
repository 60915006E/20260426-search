from flask import Flask
from config import Config

def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)

    # 註冊所有的 Blueprints
    from app.auth import bp as auth_bp
    app.register_blueprint(auth_bp, url_prefix='/auth')

    from app.search import bp as search_bp
    app.register_blueprint(search_bp)

    from app.admin import bp as admin_bp
    app.register_blueprint(admin_bp, url_prefix='/admin')

    from app.search_module import search_test_bp
    app.register_blueprint(search_test_bp)

    @app.before_request
    def check_maintenance():
        from flask import request, render_template, session
        from app.config_manager import PortalConfigManager
        
        # 允許靜態檔案
        if request.endpoint and request.endpoint.startswith('static'):
            return
            
        # 允許登入/登出，確保管理員能登入後台解除維修
        if request.endpoint in ['auth.login', 'auth.logout', 'auth.smartcard_login']:
            return
            
        config = PortalConfigManager.load()
        if config.get('maintenance_mode', False):
            role = str(session.get('role') or '').lower()
            if role != 'admin':
                return render_template('maintenance.html'), 503

    @app.template_filter('highlight')
    def highlight_filter(text, keyword):
        if not text or not keyword:
            return text
        import re
        escaped_kw = re.escape(keyword)
        # 不區分大小寫取代，並保留原本的文字大小寫
        return re.sub(f'({escaped_kw})', r'<mark>\1</mark>', str(text), flags=re.IGNORECASE)

    @app.template_filter('sign_doc')
    def sign_doc_filter(doc_id):
        from itsdangerous import URLSafeSerializer
        from flask import current_app
        if not doc_id:
            return ''
        serializer = URLSafeSerializer(current_app.config['SECRET_KEY'], salt='permalink-salt')
        return serializer.dumps(doc_id)

    @app.context_processor
    def inject_global_settings():
        from app.config_manager import PortalConfigManager, COLUMN_MAP
        import json
        
        def parse_json(json_str):
            try:
                return json.loads(json_str) if json_str else {}
            except:
                return {}
                
        return dict(
            portal_config=PortalConfigManager.load(),
            COLUMN_MAP=COLUMN_MAP,
            parse_json=parse_json
        )

    return app
