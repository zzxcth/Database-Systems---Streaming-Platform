from flask import Blueprint, jsonify, current_app
from sqlalchemy import text
from database import engine
import temp_repository as repo
from ml_service import get_model_status

api = Blueprint('api', __name__)


@api.get('/health')
def health():
    return jsonify(status='success')


@api.get('/database-status')
def database_status():
    with engine.connect() as conn:
        conn.execute(text('SELECT 1'))
    return jsonify(status='connected')


@api.get('/profiles')
def profiles():
    return jsonify(repo.get_profiles())


@api.get('/titles')
def titles():
    return jsonify(repo.get_titles())


@api.get('/titles/<int:title_id>')
def title_details(title_id):
    result = repo.get_title(title_id)
    if result is None:
        return jsonify(error='Title not found'), 404
    return jsonify(result)


@api.get('/recommendations/<string:profile_id>')
def recommendations(profile_id):
    profile = repo.resolve_profile(profile_id)
    if profile is None:
        return jsonify(error='Profile not found. Select a profile again.'), 404
    return jsonify(repo.get_recommendations(profile))


@api.get('/ratings/<string:profile_id>')
def ratings(profile_id):
    profile = repo.resolve_profile(profile_id)
    if profile is None:
        return jsonify(error='Profile not found. Select a profile again.'), 404
    return jsonify(repo.get_ratings(profile))


@api.post('/ratings')
def submit_rating():
    return jsonify(error='Rating writes are pending ORM integration.'), 501


@api.get('/statistics')
def statistics():
    return jsonify(**repo.get_statistics(), **get_model_status())


@api.post('/pipeline/run')
def run_pipeline():
    return jsonify(error='ML pipeline is not connected yet.'), 501


@api.errorhandler(Exception)
def handle_error(error):
    from werkzeug.exceptions import HTTPException
    if isinstance(error, HTTPException):
        return jsonify(error=error.description), error.code
    current_app.logger.exception('API request failed')
    return jsonify(error='Backend request failed. Check Flask terminal.'), 500
