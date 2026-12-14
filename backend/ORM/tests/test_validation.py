import pytest

from ..repositories import (
    get_profiles,
    get_titles,
    get_title,
    save_rating,
    get_ratings,
    get_watch_history
)


# =====================================
# 1. Invalid Content Type
# =====================================

@pytest.mark.parametrize(
    "content_type",
    ["invalid", "documentary", "MOVIE", ""]
)
def test_invalid_content_type(content_type):
    with pytest.raises(
        ValueError,
        match="Invalid content type"
    ):
        get_titles(content_type=content_type)


# =====================================
# 2. Invalid Limit
# =====================================

@pytest.mark.parametrize("limit", [0, -1, -10])
def test_invalid_titles_limit(limit):
    with pytest.raises(
        ValueError,
        match="Limit must be positive"
    ):
        get_titles(limit=limit)


@pytest.mark.parametrize("limit", [0, -1, -10])
def test_invalid_ratings_limit(limit):
    with pytest.raises(
        ValueError,
        match="Limit must be positive"
    ):
        get_ratings(1, "test@example.com", limit=limit)


@pytest.mark.parametrize("limit", [0, -1, -10])
def test_invalid_history_limit(limit):
    with pytest.raises(
        ValueError,
        match="Limit must be positive"
    ):
        get_watch_history(
            1, "test@example.com", limit=limit
        )


# =====================================
# 3. Invalid Rating Score
# =====================================

@pytest.mark.parametrize(
    "score",
    [0, -1, 0.99, 5.01, 6, 100]
)
def test_rating_out_of_range(score):
    with pytest.raises(
        ValueError,
        match="Rating must be between 1 and 5"
    ):
        save_rating(1, "test@example.com", 1, score)


@pytest.mark.parametrize(
    "score",
    ["abc", "", None, True]
)
def test_invalid_rating_format(score):
    with pytest.raises(
        ValueError,
        match="Invalid rating score"
    ):
        save_rating(1, "test@example.com", 1, score)


@pytest.mark.parametrize(
    "score",
    [float("nan"), float("inf"), float("-inf")]
)
def test_non_finite_rating(score):
    with pytest.raises(
        ValueError,
        match="Rating must be between 1 and 5"
    ):
        save_rating(1, "test@example.com", 1, score)


# =====================================
# 4. Nonexistent Records
# =====================================

def test_nonexistent_account():
    assert get_profiles(
        email="nonexistent@example.com"
    ) == []


def test_nonexistent_content():
    assert get_title(-1) is None


def test_nonexistent_title_search():
    assert get_titles(
        search="__NONEXISTENT_TITLE_123456__"
    ) == []


def test_nonexistent_profile_ratings():
    assert get_ratings(
        -1, "nonexistent@example.com"
    ) == []


def test_nonexistent_profile_history():
    assert get_watch_history(
        -1, "nonexistent@example.com"
    ) == []


# =====================================
# 5. Composite Primary Key Validation
# =====================================

def test_rating_composite_key():
    profile = get_profiles()[0]

    result = get_ratings(
        profile["profile_id"],
        "nonexistent@example.com"
    )

    assert result == []


def test_history_composite_key():
    profile = get_profiles()[0]

    result = get_watch_history(
        profile["profile_id"],
        "nonexistent@example.com"
    )

    assert result == []
