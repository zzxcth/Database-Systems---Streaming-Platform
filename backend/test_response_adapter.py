from response_adapter import adapt_title, latest_ratings, adapt_history


def test_title_contract():
    result = adapt_title({'content_id': 15, 'title': 'Film', 'release_date': '2020-01-01', 'genres': ['Drama', 'Action'], 'content_type': 'movie', 'duration': 90})
    assert (result['id'], result['year'], result['genre'], result['content_type'], result['duration']) == (15, 2020, 'Action | Drama', 'Movie', 90)
    assert adapt_title(None) is None


def test_latest_rating_contract():
    rows = [{'rating_id': 2, 'content_id': 15, 'score': 5, 'date': '2026-12-13', 'email': 'example@test'}, {'rating_id': 1, 'content_id': 15, 'score': 2, 'date': '2026-12-12'}]
    assert latest_ratings(rows) == [{'rating_id': 2, 'title_id': 15, 'title': None, 'rating': 5, 'rated_date': '2026-12-13'}]


def test_history_excludes_email():
    assert 'email' not in adapt_history({'email': 'example@test', 'watch_id': 1})
