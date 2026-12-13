import os
from pathlib import Path
from datetime import timedelta
from dotenv import load_dotenv
from flask import Flask, jsonify, request
from routes import api

load_dotenv(Path(__file__).with_name('.env'))
app = Flask(__name__)
secret = os.environ.get('SESSION_SECRET')
if not secret or len(secret) < 32:
    raise RuntimeError('Set SESSION_SECRET in backend/.env')
app.config.update(SECRET_KEY=secret, SESSION_COOKIE_NAME='streamly_session',
                  SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE='Lax',
                  SESSION_COOKIE_SECURE=False,
                  PERMANENT_SESSION_LIFETIME=timedelta(hours=8))

@app.before_request
def check_origin():
    if request.path.startswith('/api/') and request.method not in ('GET', 'HEAD', 'OPTIONS'):
        if request.headers.get('Origin') not in ('http://localhost:5173', 'http://127.0.0.1:5173'):
            return jsonify(error='Origin not allowed'), 403

@app.after_request
def no_cache(response):
    if request.path.startswith('/api/'):
        response.headers['Cache-Control'] = 'no-store'
    return response

app.register_blueprint(api, url_prefix='/api')

@app.errorhandler(404)
def not_found(error):
    return jsonify(error='Resource not found'), 404

if __name__ == '__main__':
    app.run(host='127.0.0.1', port=5001, debug=False)
