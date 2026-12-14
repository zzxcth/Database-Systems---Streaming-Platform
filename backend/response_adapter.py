"""Keep the existing React API contract while using the team's ORM."""

def adapt_title(row):
    if row is None:
        return None
    release = row.get('release_date')
    genres = sorted({g for g in (row.get('genres') or []) if g})
    return {**row, 'id': row['content_id'], 'title': row.get('title') or 'Untitled',
            'year': int(str(release)[:4]) if release else None,
            'genres': genres or ['Unclassified'], 'genre': ' | '.join(genres) or 'Unclassified',
            'content_type': {'movie': 'Movie', 'series': 'TV Series'}.get(row.get('content_type'), 'Content'),
            'poster_url': None}


def adapt_rating(row):
    return {'rating_id': row['rating_id'], 'title_id': row['content_id'],
            'title': row.get('title'), 'rating': row['score'], 'rated_date': row['date']}


def latest_ratings(rows):
    seen = set()
    result = []
    for row in rows:
        if row['content_id'] not in seen:
            seen.add(row['content_id'])
            result.append(adapt_rating(row))
    return result


def adapt_history(row):
    return {key: row.get(key) for key in ('watch_id', 'content_id', 'title', 'season_id', 'episode_id', 'episode_title', 'start_time', 'end_time', 'progress', 'completed')}
