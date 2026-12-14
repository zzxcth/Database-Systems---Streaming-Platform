import json
import pytest

from sqlalchemy import select, func, delete, event

from ..database import SessionLocal, get_engine
from ..models import Rating

from ..repositories import (
    get_profiles,
    get_titles,
    get_ratings,
    save_rating
)


# =====================================
# Test Environment and Cleanup
# =====================================

@pytest.fixture(scope="module", autouse=True)
def local_database_only():
    engine = get_engine()
    assert engine.dialect.name == "sqlite" or engine.url.host in {
        "localhost", "127.0.0.1", "::1"
    }, "Write tests must use a local database"


@pytest.fixture
def sample_data():
    profile = get_profiles()[0]
    content = get_titles(limit=1)[0]

    return {
        "profile_id": profile["profile_id"],
        "email": profile["email"],
        "content_id": content["content_id"]
    }


@pytest.fixture
def create_test_rating(sample_data):
    created_ids = []

    def create(score=4.5):
        result = save_rating(
            **sample_data,
            score=score
        )

        created_ids.append(result["rating_id"])

        return result

    yield create

    # Remove only records created by this test
    if created_ids:
        with SessionLocal.begin() as session:
            session.execute(
                delete(Rating).where(
                    Rating.Rating_Id.in_(created_ids)
                )
            )


def count_ratings():
    with SessionLocal() as session:
        return session.scalar(
            select(func.count()).select_from(Rating)
        )


# =====================================
# 1. Save Rating
# =====================================

def test_save_rating(create_test_rating, sample_data):
    result = create_test_rating(4.5)

    assert result["rating_id"] > 0
    assert result["score"] == 4.5
    assert result["profile_id"] == sample_data["profile_id"]
    assert result["email"] == sample_data["email"]
    assert result["content_id"] == sample_data["content_id"]


# =====================================
# 2. Database Persistence
# =====================================

def test_rating_persistence(create_test_rating):
    result = create_test_rating(4.25)

    with SessionLocal() as session:
        rating = session.get(
            Rating,
            result["rating_id"]
        )

        assert rating is not None
        assert float(rating.Score) == 4.25


# =====================================
# 3. Rating ID Generation
# =====================================

def test_rating_id_generation(create_test_rating):
    first = create_test_rating(3.5)
    second = create_test_rating(4.5)

    assert second["rating_id"] > first["rating_id"]


# =====================================
# 4. Rating History
# =====================================

def test_rating_history(create_test_rating, sample_data):
    first = create_test_rating(3.0)
    second = create_test_rating(5.0)

    ratings = get_ratings(
        sample_data["profile_id"],
        sample_data["email"]
    )

    rating_ids = [
        rating["rating_id"]
        for rating in ratings
    ]

    assert first["rating_id"] in rating_ids
    assert second["rating_id"] in rating_ids

    assert rating_ids.index(second["rating_id"]) < (
        rating_ids.index(first["rating_id"])
    )


# =====================================
# 5. Invalid Profile
# =====================================

def test_invalid_profile(sample_data):
    before = count_ratings()

    with pytest.raises(ValueError, match="Profile not found"):
        save_rating(
            profile_id=-1,
            email="nonexistent@example.com",
            content_id=sample_data["content_id"],
            score=4.0
        )

    assert count_ratings() == before


# =====================================
# 6. Invalid Content
# =====================================

def test_invalid_content(sample_data):
    before = count_ratings()

    with pytest.raises(ValueError, match="Content not found"):
        save_rating(
            profile_id=sample_data["profile_id"],
            email=sample_data["email"],
            content_id=-1,
            score=4.0
        )

    assert count_ratings() == before


# =====================================
# 7. Transaction Rollback
# =====================================

def test_transaction_rollback(sample_data):
    before = count_ratings()

    def simulate_failure(
        conn, cursor, statement,
        parameters, context, executemany
    ):
        if statement.strip().upper().startswith("INSERT"):
            raise RuntimeError("Simulated write failure")

    engine = get_engine()
    event.listen(
        engine,
        "after_cursor_execute",
        simulate_failure
    )

    try:
        with pytest.raises(
            RuntimeError,
            match="Simulated write failure"
        ):
            save_rating(
                **sample_data,
                score=4.0
            )

    finally:
        event.remove(
            engine,
            "after_cursor_execute",
            simulate_failure
        )

    assert count_ratings() == before


# =====================================
# 8. JSON Serialization
# =====================================

def test_rating_json_serialization(create_test_rating):
    result = create_test_rating(4.5)

    serialized = json.dumps(result)

    assert isinstance(serialized, str)
