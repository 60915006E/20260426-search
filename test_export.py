from app import create_app
app = create_app()
with app.test_request_context('/export?q=AI&format=csv', method='GET'):
    from app.search.routes import export_data
    from flask import session
    session['user_id'] = 'admin'
    session['role'] = 'admin'
    
    resp = export_data()
    print("CSV Content Length:", len(resp.get_data()))
