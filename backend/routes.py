from flask import Blueprint, jsonify, current_app, g, session
from sqlalchemy import text
from database import engine
import temp_repository as repo
from ml_service import get_model_status
from auth import register, create_profile, login, require_role, public_account, list_profiles, resolve_owned_profile

api = Blueprint('api', __name__)

@api.post('/auth/login')
def sign_in():
    return login()

@api.post('/auth/logout')
def sign_out():
    session.clear()
    return jsonify(message='Signed out')

@api.get('/auth/me')
@require_role()
def me():
    return jsonify(public_account(g.account))

@api.get('/health')
def health():
    return jsonify(status='success')

@api.get('/database-status')
@require_role('admin')
def database_status():
    with engine.connect() as conn:
        conn.execute(text('SELECT 1'))
    return jsonify(status='connected')

@api.get('/profiles')
@require_role('user')
def profiles():
    return jsonify(list_profiles(g.account['Email']))

@api.get('/titles')
@require_role('user')
def titles():
    return jsonify(repo.get_titles())

@api.get('/titles/<int:title_id>')
@require_role('user')
def title_details(title_id):
    result = repo.get_title(title_id)
    return jsonify(result) if result is not None else (jsonify(error='Title not found'), 404)

@api.get('/recommendations/<string:profile_id>')
@require_role('user')
def recommendations(profile_id):
    profile = resolve_owned_profile(profile_id, g.account['Email'])
    if profile is None:
        return jsonify(error='Profile not found'), 404
    return jsonify(repo.get_recommendations(profile))

@api.get('/ratings/<string:profile_id>')
@require_role('user')
def ratings(profile_id):
    profile = resolve_owned_profile(profile_id, g.account['Email'])
    if profile is None:
        return jsonify(error='Profile not found'), 404
    return jsonify(repo.get_ratings(profile))

@api.post('/ratings')
@require_role('user')
def submit_rating():
    return jsonify(error='Rating writes are pending ORM integration.'), 501

@api.get('/statistics')
@require_role('admin')
def statistics():
    return jsonify(**repo.get_statistics(), **get_model_status())

@api.post('/pipeline/run')
@require_role('admin')
def run_pipeline():
    return jsonify(error='ML pipeline is not connected yet.'), 501

@api.errorhandler(Exception)
def handle_error(error):
    from werkzeug.exceptions import HTTPException
    if isinstance(error, HTTPException):
        return jsonify(error=error.description), error.code
    current_app.logger.exception('API request failed')
    return jsonify(error='Backend request failed. Check Flask terminal.'), 500


@api.post('/auth/register')
def sign_up():
    return register()


@api.post('/profiles')
@require_role('user')
def add_profile():
    return create_profile(g.account['Email'])
