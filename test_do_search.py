from app import create_app
app = create_app()
with app.test_request_context('/search?author=張三', method='GET'):
    from app.search.routes import do_search
    # need to mock login session
    from flask import session
    session['user_id'] = 'admin'
    session['role'] = 'admin'
    
    resp = do_search()
    if isinstance(resp, tuple):
        resp, code = resp
    
    print("Length of response:", len(resp) if type(resp)==str else "not string")
    if '找不到符合條件的結果' in str(resp):
        print("NOT FOUND")
    if 'AI 模型開發準則' in str(resp):
        print("FOUND R001")
