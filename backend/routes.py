from flask import Blueprint, jsonify, current_app, g, session, request
from sqlalchemy import text
from database import engine
import ORM as orm
from ML_Production import get_recommendations, get_pipeline_status, check_data_changes
from ml_service import run_ml_pipeline
from response_adapter import adapt_title, adapt_rating, latest_ratings, adapt_history
from temp_repository import get_statistics as legacy_statistics
from activity_service import save_watch, save_feedback, dismissed_ids
from auth import register, create_profile, login, require_role, public_account, list_profiles, resolve_owned_profile

orm.configure_database(engine)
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
    result = public_account(g.account)
    if result['role'] == 'user' and session.get('selected_profile'):
        result['active_profile'] = next((p for p in list_profiles(g.account['Email'])
                                        if p['id'] == session['selected_profile']), None)
    return jsonify(result)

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
    return jsonify([adapt_title(row) for row in orm.get_titles()])

@api.get('/titles/<int:title_id>')
@require_role('user')
def title_details(title_id):
    result = adapt_title(orm.get_title(title_id))
    return jsonify(result) if result is not None else (jsonify(error='Title not found'), 404)

@api.get('/recommendations/<string:profile_id>')
@require_role('user')
def recommendations(profile_id):
    profile = resolve_owned_profile(profile_id, g.account['Email'])
    if profile is None:
        return jsonify(error='Profile not found'), 404
    rows = get_recommendations(profile['pid'], profile['email'], top_k=5, engine=engine)
    if not rows:
        return jsonify([])
    dismissed = dismissed_ids(engine, profile['pid'], profile['email'])
    catalog = {row['content_id']: adapt_title(row) for row in orm.get_titles()}
    result, seen = [], set()
    for rec in rows:
        cid = rec['content_id']
        if rec['recommendation_id'] not in dismissed and cid in catalog and cid not in seen:
            seen.add(cid)
            result.append({**rec, **catalog[cid], 'score': rec['score'], 'reason': rec['reason']})
    return jsonify(result)

@api.get('/ratings/<string:profile_id>')
@require_role('user')
def ratings(profile_id):
    profile = resolve_owned_profile(profile_id, g.account['Email'])
    if profile is None:
        return jsonify(error='Profile not found'), 404
    return jsonify(latest_ratings(orm.get_ratings(profile['pid'], profile['email'])))

@api.post('/ratings')
@require_role('user')
def submit_rating():
    data = request.get_json(silent=True)
    if not isinstance(data, dict) or not isinstance(data.get('profile_id'), str):
        return jsonify(error='Invalid request'), 400
    profile = resolve_owned_profile(data['profile_id'], g.account['Email'])
    if profile is None:
        return jsonify(error='Profile not found'), 404
    if type(data.get('title_id')) is not int:
        return jsonify(error='Invalid title ID'), 400
    try:
        row = orm.save_rating(profile['pid'], profile['email'], data['title_id'], data.get('rating'))
    except ValueError as exc:
        return jsonify(error=str(exc)), 400
    except TimeoutError:
        return jsonify(error='Database busy. Please try again.'), 503
    return jsonify(adapt_rating(row)), 201

@api.get('/watch-history/<string:profile_id>')
@require_role('user')
def watch_history(profile_id):
    profile = resolve_owned_profile(profile_id, g.account['Email'])
    if profile is None:
        return jsonify(error='Profile not found'), 404
    return jsonify([adapt_history(row) for row in orm.get_watch_history(profile['pid'], profile['email'])])

@api.get('/statistics')
@require_role('admin')
def statistics():
    stats = orm.get_statistics()
    # Preserve the existing all-time coverage metric, not a latest-batch metric.
    stats['coverage'] = legacy_statistics()['coverage']
    return jsonify(stats)

@api.get('/pipeline/status')
@require_role('admin')
def pipeline_status():
    return jsonify(get_pipeline_status(engine=engine))

@api.get('/pipeline/changes')
@require_role('admin')
def pipeline_changes():
    return jsonify(check_data_changes(top_k=5, engine=engine))

@api.post('/pipeline/run')
@require_role('admin')
def run_pipeline():
    data = request.get_json(silent=True)
    if not isinstance(data, dict) or type(data.get('publish')) is not bool:
        return jsonify(error='Specify publish as true or false'), 400
    return jsonify(run_ml_pipeline(publish=data['publish']))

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


@api.post('/profiles/active')
@require_role('user')
def active_profile():
    data = request.get_json(silent=True)
    if not isinstance(data, dict) or 'profile_id' not in data:
        return jsonify(error='Invalid request'), 400
    key = data['profile_id']
    if key is None:
        session.pop('selected_profile', None)
        return jsonify(profile=None)
    if not isinstance(key, str):
        return jsonify(error='Invalid profile ID'), 400
    profile = next((p for p in list_profiles(g.account['Email']) if p['id'] == key), None)
    if profile is None:
        return jsonify(error='Profile not found'), 404
    session['selected_profile'] = key
    return jsonify(profile=profile)


@api.post('/watch-history')
@require_role('user')
def submit_watch():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify(error='Invalid request'), 400
    profile = resolve_owned_profile(data.get('profile_id'), g.account['Email'])
    if profile is None:
        return jsonify(error='Profile not found'), 404
    try:
        result = save_watch(engine, profile['pid'], profile['email'], data.get('title_id'),
                            data.get('progress'), data.get('season_id'), data.get('episode_id'))
    except ValueError as exc:
        return jsonify(error=str(exc)), 400
    return jsonify(result)


@api.post('/recommendation-feedback')
@require_role('user')
def submit_feedback():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify(error='Invalid request'), 400
    profile = resolve_owned_profile(data.get('profile_id'), g.account['Email'])
    if profile is None:
        return jsonify(error='Profile not found'), 404
    try:
        return jsonify(save_feedback(engine, profile['pid'], profile['email'],
                                     data.get('recommendation_id'), data.get('action')))
    except ValueError as exc:
        return jsonify(error=str(exc)), 400
    except TimeoutError:
        return jsonify(error='Database busy. Please try again.'), 503
