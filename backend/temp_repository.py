import hashlib
import json
from sqlalchemy import text
from database import engine


def _rows(sql, params=None):
    with engine.connect() as conn:
        return [dict(row) for row in conn.execute(text(sql), params or {}).mappings()]


def _profile_key(row):
    raw = json.dumps([row['Profile_Id'], row['Email']], ensure_ascii=False)
    return hashlib.sha256(raw.encode('utf-8')).hexdigest()


def _profile_rows():
    return _rows('SELECT Profile_Id, Email, Profile_Name FROM PROFILE ORDER BY Profile_Name, Profile_Id, Email')


def resolve_profile(key):
    for row in _profile_rows():
        if _profile_key(row) == key:
            return {'pid': row['Profile_Id'], 'email': row['Email']}
    return None


def get_profiles():
    return [{'id': _profile_key(r), 'name': r['Profile_Name'] or 'Profile'} for r in _profile_rows()]


CATALOG = """
SELECT c.Content_Id AS id, COALESCE(c.Name, 'Untitled') AS title,
       YEAR(c.Release_Date) AS year, c.Description AS description,
       c.Age_Rating AS age_rating, m.Duration AS duration,
       CASE WHEN m.Content_Id IS NOT NULL THEN 'Movie'
            WHEN t.Content_Id IS NOT NULL THEN 'TV Series'
            ELSE 'Content' END AS content_type,
       COALESCE(g.genres, 'Unclassified') AS genre,
       NULL AS poster_url
FROM CONTENT c
LEFT JOIN MOVIE m ON m.Content_Id = c.Content_Id
LEFT JOIN TV_SERIES t ON t.Content_Id = c.Content_Id
LEFT JOIN (
    SELECT ca.Content_Id, GROUP_CONCAT(DISTINCT ge.Name ORDER BY ge.Name SEPARATOR ' | ') AS genres
    FROM CLASSIFIED_AS ca JOIN GENRE ge ON ge.Genre_Id = ca.Genre_Id
    GROUP BY ca.Content_Id
) g ON g.Content_Id = c.Content_Id
"""


def _catalog_rows(sql, params=None):
    rows = _rows(sql, params)
    for r in rows:
        r['genres'] = r['genre'].split(' | ')
        if r.get('score') is not None:
            r['score'] = float(r['score'])
    return rows


def get_titles():
    return _catalog_rows(CATALOG + ' ORDER BY c.Name, c.Content_Id')


def get_title(title_id):
    rows = _catalog_rows(CATALOG + ' WHERE c.Content_Id = :id', {'id': title_id})
    return rows[0] if rows else None


def get_recommendations(profile):
    # The newest available dated batch for this profile; deduplicate content.
    sql = '''SELECT catalog.*, r.Rec_Score AS score, r.Rec_Reason AS reason
    FROM RECOMMENDATION r JOIN (''' + CATALOG + ''') catalog ON catalog.id = r.Content_Id
    WHERE r.Profile_Id = :pid AND r.Email = :email
      AND r.Rec_Date <=> (SELECT MAX(r2.Rec_Date) FROM RECOMMENDATION r2
                          WHERE r2.Profile_Id = :pid AND r2.Email = :email)
    ORDER BY r.Rec_Score DESC, r.Rec_Id DESC'''
    result = []
    seen = set()
    for r in _catalog_rows(sql, profile):
        if r['id'] not in seen:
            seen.add(r['id'])
            result.append(r)
    return result


def get_ratings(profile):
    rows = _rows('''SELECT r.Rating_Id AS rating_id, r.Content_Id AS title_id,
                    c.Name AS title, r.Score AS rating, r.Date AS rated_date
                    FROM RATING r JOIN CONTENT c ON c.Content_Id = r.Content_Id
                    WHERE r.Profile_Id = :pid AND r.Email = :email
                    ORDER BY r.Date DESC, r.Rating_Id DESC''', profile)
    seen = set()
    result = []
    for r in rows:
        if r['title_id'] not in seen:
            seen.add(r['title_id'])
            r['rating'] = float(r['rating']) if r['rating'] is not None else None
            r['rated_date'] = r['rated_date'].isoformat() if r['rated_date'] else None
            result.append(r)
    return result


def get_statistics():
    r = _rows('''SELECT (SELECT COUNT(*) FROM CONTENT) AS titles,
                       (SELECT COUNT(*) FROM PROFILE) AS profiles,
                       (SELECT COUNT(*) FROM RECOMMENDATION) AS recommendations,
                       (SELECT COUNT(DISTINCT Content_Id) FROM RECOMMENDATION) AS covered''')[0]
    r['coverage'] = round(100 * r.pop('covered') / r['titles'], 2) if r['titles'] else None
    r.pop('covered', None)
    return r
