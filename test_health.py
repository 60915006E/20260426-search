from app import create_app
app = create_app()
with app.test_request_context('/admin/health', method='GET'):
    from app.admin.routes import system_health
    from flask import session
    session['user_id'] = 'admin'
    session['role'] = 'admin'
    
    resp = system_health()
    print("Health response length:", len(resp))
