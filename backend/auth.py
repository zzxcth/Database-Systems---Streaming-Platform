from functools import wraps
from flask import g, jsonify, request, session
from sqlalchemy import text
from werkzeug.security import check_password_hash, generate_password_hash
from sqlalchemy.exc import IntegrityError
import re
from database import engine
from temp_repository import _profile_key


def account(email):
    with engine.connect() as conn:
        row = conn.execute(text('SELECT Email, Pwd, Role FROM ACCOUNT WHERE Email = :email'), {'email': email}).mappings().first()
        return dict(row) if row else None


def current_account():
    email = session.get('email')
    return account(email) if isinstance(email, str) else None


def public_account(row):
    return {'email': row['Email'], 'role': row['Role']}


def login():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify(error='Invalid request'), 400
    email, password = data.get('email'), data.get('password')
    if not isinstance(email, str) or not isinstance(password, str) or not email.strip() or not password or len(email) > 255 or len(password) > 1024:
        return jsonify(error='Invalid email or password'), 400
    row = account(email.strip())
    if not row or not valid_password(row['Pwd'], password):
        return jsonify(error='Invalid email or password'), 401
    session.clear()
    session['email'] = row['Email']
    session.permanent = True
    return jsonify(public_account(row))


def require_role(role=None):
    def decorator(fn):
        @wraps(fn)
        def wrapped(*args, **kwargs):
            row = current_account()
            if row is None:
                session.clear()
                return jsonify(error='Please sign in'), 401
            if role is not None and row['Role'] != role:
                return jsonify(error='Access denied'), 403
            g.account = row
            return fn(*args, **kwargs)
        return wrapped
    return decorator


def owned_profiles(email):
    with engine.connect() as conn:
        return [dict(r) for r in conn.execute(text('SELECT Profile_Id, Email, Profile_Name FROM PROFILE WHERE Email = :email ORDER BY Profile_Name, Profile_Id'), {'email': email}).mappings()]


def list_profiles(email):
    return [{'id': _profile_key(r), 'name': r['Profile_Name'] or 'Profile'} for r in owned_profiles(email)]


def resolve_owned_profile(key, email):
    for row in owned_profiles(email):
        if _profile_key(row) == key:
            return {'pid': row['Profile_Id'], 'email': row['Email']}
    return None


def valid_password(stored, password):
    try:
        return check_password_hash(stored or '', password)
    except (ValueError, TypeError):
        return False


def register():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify(error='Invalid request'), 400
    email, password = data.get('email'), data.get('password')
    if not isinstance(email, str) or not isinstance(password, str):
        return jsonify(error='Email and password are required'), 400
    email = email.strip().lower()
    if len(email) > 255 or not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+', email):
        return jsonify(error='Invalid email address'), 400
    if not 12 <= len(password) <= 128:
        return jsonify(error='Password must contain 12–128 characters'), 400
    hashed = generate_password_hash(
        password,
        method="pbkdf2:sha256:600000"
    )
    try:
        with engine.begin() as conn:
            conn.execute(text("""INSERT INTO ACCOUNT
                (Email, Pwd, Country, Created_date, Role)
                VALUES (:email, :pwd, 'Unspecified', CURRENT_DATE, 'user')"""),
                {'email': email, 'pwd': hashed})
    except IntegrityError as exc:
        if getattr(exc.orig, 'args', [None])[0] == 1062:
            return jsonify(error='Email is already registered'), 409
        raise
    return jsonify(message='Account created. Please sign in.'), 201


def create_profile(email):
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify(error='Invalid request'), 400
    name, language = data.get('name'), data.get('language', 'English')
    if not isinstance(name, str) or not isinstance(language, str):
        return jsonify(error='Invalid profile information'), 400
    name, language = name.strip(), language.strip()
    if not 1 <= len(name) <= 100 or not 1 <= len(language) <= 50:
        return jsonify(error='Invalid profile name or language'), 400
    with engine.begin() as conn:
        # Serialize profile creation for the same account.
        conn.execute(text('SELECT Email FROM ACCOUNT WHERE Email = :email FOR UPDATE'), {'email': email}).first()
        pid = conn.execute(text('SELECT COALESCE(MAX(Profile_Id), 0) + 1 FROM PROFILE WHERE Email = :email'), {'email': email}).scalar_one()
        conn.execute(text('INSERT INTO PROFILE (Profile_Id, Email, Profile_Name, Language) VALUES (:pid, :email, :name, :language)'), {'pid': pid, 'email': email, 'name': name, 'language': language})
    return jsonify(id=_profile_key({'Profile_Id': pid, 'Email': email}), name=name), 201
