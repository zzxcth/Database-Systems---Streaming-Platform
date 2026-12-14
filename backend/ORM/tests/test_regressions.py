from datetime import date
from unittest.mock import MagicMock

import pytest

from .. import get_ratings, get_titles, get_watch_history, get_statistics
from ..database import SessionLocal
from ..models import Recommendation
from ..repositories.rating_repository import _rating_lock


@pytest.mark.parametrize("value", [True, False, 1.9, 0.5, "2"])
@pytest.mark.parametrize("function,args", [
    (get_titles, ()), (get_ratings, (1, "a@test")), (get_watch_history, (1, "a@test"))
])
def test_only_positive_integer_limits(function, args, value):
    with pytest.raises(ValueError, match="Limit must be positive"):
        function(*args, limit=value)


def test_same_profile_number_different_accounts():
    assert get_ratings(1, "a@test") and get_ratings(1, "b@test") == []
    assert get_watch_history(1, "a@test")[0]["episode_title"] == "Pilot"
    assert get_watch_history(1, "b@test") == []


@pytest.mark.parametrize("failure", [0, None, RuntimeError("disconnected")])
def test_unlock_failure_discards_session(failure):
    connection = MagicMock(invalidated=False)
    connection.scalar.side_effect = [1, failure]
    with _rating_lock(connection):
        pass
    connection.invalidate.assert_called_once()


def test_future_recommendations_do_not_replace_current_batch(monkeypatch):
    from ..repositories import statistics_repository
    monkeypatch.setattr(statistics_repository, "business_date", lambda: date(2026, 1, 1))
    with SessionLocal.begin() as session:
        for i in (1, 2):
            session.add(Recommendation(Rec_Id=i, Rec_Date=date(2026, 1, i),
                                       Content_Id=1, Profile_Id=1, Email="a@test", Rec_Score=0.5))
    try:
        result = get_statistics()["recommendation"]
        assert result["latest_recommendation_date"] == "2026-01-01"
        assert result["latest_batch_count"] == 1
        assert result["total_recommendations"] == 2
    finally:
        with SessionLocal.begin() as session:
            session.execute(Recommendation.__table__.delete().where(Recommendation.Rec_Id.in_([1, 2])))
