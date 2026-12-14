import json
import pytest

from sqlalchemy import select, func

from ..database import SessionLocal
from ..models import Profile, Content, Rating, WatchHistory

from ..repositories import (
    get_profiles,
    get_titles,
    get_title,
    get_ratings,
    get_watch_history,
    get_statistics
)


@pytest.fixture(scope="module")
def sample_profile():
    profiles = get_profiles()
    assert profiles, "No profiles found"
    return profiles[0]


# =====================================
# 1. Profile Tests
# =====================================

def test_get_profiles():
    profiles = get_profiles()

    with SessionLocal() as session:
        expected = session.scalar(
            select(func.count()).select_from(Profile)
        )

    assert len(profiles) == expected


def test_get_profiles_by_email(sample_profile):
    email = sample_profile["email"]
    profiles = get_profiles(email=email)

    assert len(profiles) > 0
    assert all(p["email"] == email for p in profiles)


# =====================================
# 2. Content List Tests
# =====================================

def test_get_titles():
    titles = get_titles()

    with SessionLocal() as session:
        expected = session.scalar(
            select(func.count()).select_from(Content)
        )

    assert len(titles) == expected


def test_get_movies():
    movies = get_titles(content_type="movie")

    assert len(movies) > 0
    assert all(
        m["content_type"] == "movie" for m in movies
    )


def test_get_series():
    series = get_titles(content_type="series")

    assert len(series) > 0
    assert all(
        s["content_type"] == "series" for s in series
    )


def test_search_titles():
    title = get_titles(limit=1)[0]

    results = get_titles(search=title["title"])

    assert any(
        r["content_id"] == title["content_id"]
        for r in results
    )


def test_filter_genre():
    titles = get_titles()

    genre = next(
        g for title in titles for g in title["genres"]
    )

    results = get_titles(genre=genre)

    assert len(results) > 0
    assert all(genre in r["genres"] for r in results)


def test_titles_limit():
    assert len(get_titles(limit=5)) == 5


# =====================================
# 3. Content Details Tests
# =====================================

def test_get_movie_details():
    movie = get_titles(
        content_type="movie",
        limit=1
    )[0]

    result = get_title(movie["content_id"])

    assert result is not None
    assert result["content_id"] == movie["content_id"]
    assert result["title"] == movie["title"]
    assert result["content_type"] == "movie"
    assert result["duration"] is not None
    assert result["seasons"] == []


def test_get_series_details():
    series = get_titles(
        content_type="series",
        limit=1
    )[0]

    result = get_title(series["content_id"])

    assert result is not None
    assert result["content_id"] == series["content_id"]
    assert result["content_type"] == "series"
    assert isinstance(result["seasons"], list)

    for season in result["seasons"]:
        assert isinstance(season["episodes"], list)


# =====================================
# 4. Rating Tests
# =====================================

def test_get_ratings(sample_profile):
    profile_id = sample_profile["profile_id"]
    email = sample_profile["email"]

    ratings = get_ratings(profile_id, email)

    with SessionLocal() as session:
        expected = session.scalar(
            select(func.count())
            .select_from(Rating)
            .where(
                Rating.Profile_Id == profile_id,
                Rating.Email == email
            )
        )

    assert len(ratings) == expected

    for rating in ratings:
        assert rating["profile_id"] == profile_id
        assert rating["email"] == email


def test_ratings_limit(sample_profile):
    ratings = get_ratings(
        sample_profile["profile_id"],
        sample_profile["email"],
        limit=3
    )

    assert len(ratings) <= 3


# =====================================
# 5. Watch History Tests
# =====================================

def test_get_watch_history(sample_profile):
    profile_id = sample_profile["profile_id"]
    email = sample_profile["email"]

    histories = get_watch_history(profile_id, email)

    with SessionLocal() as session:
        expected = session.scalar(
            select(func.count())
            .select_from(WatchHistory)
            .where(
                WatchHistory.Profile_Id == profile_id,
                WatchHistory.Email == email
            )
        )

    assert len(histories) == expected

    for history in histories:
        assert history["profile_id"] == profile_id
        assert history["email"] == email


def test_watch_history_limit(sample_profile):
    histories = get_watch_history(
        sample_profile["profile_id"],
        sample_profile["email"],
        limit=3
    )

    assert len(histories) <= 3


# =====================================
# 6. Statistics Tests
# =====================================

def test_get_statistics():
    stats = get_statistics()

    platform = stats["platform"]
    activity = stats["user_activity"]
    recommendation = stats["recommendation"]

    assert platform["total_profiles"] == len(get_profiles())
    assert platform["total_titles"] == len(get_titles())

    assert platform["total_titles"] == (
        platform["total_movies"]
        + platform["total_series"]
    )

    assert 0 <= activity["completion_rate"] <= 100

    assert (
        activity["completed_watches"]
        <= activity["total_watch_records"]
    )

    assert (
        recommendation["latest_batch_count"]
        <= recommendation["total_recommendations"]
    )


# =====================================
# 7. JSON Serialization Test
# =====================================

def test_json_serialization(sample_profile):
    profile_id = sample_profile["profile_id"]
    email = sample_profile["email"]

    title = get_titles(limit=1)[0]

    results = {
        "profiles": get_profiles(),
        "titles": get_titles(),
        "title_details": get_title(title["content_id"]),
        "ratings": get_ratings(profile_id, email),
        "watch_history": get_watch_history(profile_id, email),
        "statistics": get_statistics()
    }

    serialized = json.dumps(results)

    assert isinstance(serialized, str)
