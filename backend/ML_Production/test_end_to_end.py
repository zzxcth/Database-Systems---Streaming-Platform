import numpy as np
import pytest

from . import database as db
from . import models
from . import pipeline
from .ml_service import get_recommendations


def test_ranking_and_history(engine, tmp_path, run, clock, monkeypatch):
    initial = run()
    assert (initial["action"], initial["features"], initial["status"]) == ("retrain", "fitted", "success")
    first = get_recommendations(1, "a@test", engine=engine)
    assert [r["content_id"] for r in first[:2]] == [2, 5]
    assert {r["content_id"] for r in first} == {2, 3, 4, 5}
    cold = get_recommendations(1, "b@test", engine=engine)
    assert cold[0]["content_id"] == 1 and cold[0]["score"] == 1
    assert run()["pending_changes"] is False  # Appending a batch did not dirty the model.

    def unexpected_fit(*_):
        pytest.fail("A behavior-only refresh refitted the catalog")
    monkeypatch.setattr(models, "fit_catalog", unexpected_fit)
    rec_id = first[0]["recommendation_id"]
    with engine.begin() as conn:
        old = conn.exec_driver_sql("SELECT * FROM RECOMMENDATION ORDER BY Rec_Id").all()
        conn.exec_driver_sql("INSERT INTO RECOMMENDATION_INTERSECTION VALUES (2,'2026-03-07 12:00:00','Dismiss',?)",
                             (rec_id,))
        conn.exec_driver_sql("INSERT INTO RATING VALUES (1,1,'2026-03-07',1,'a@test',4)")
    assert run()["pending_changes"]
    clock(days=1)
    second = run()
    assert (second["action"], second["features"], second["status"]) == ("refresh", "cached", "success")
    assert {r["content_id"] for r in get_recommendations(1, "a@test", engine=engine)} == {3, 5}
    with engine.connect() as conn:
        all_rows = conn.exec_driver_sql("SELECT * FROM RECOMMENDATION ORDER BY Rec_Id").all()
        assert all_rows[:len(old)] == old
        assert conn.exec_driver_sql("""SELECT r.Content_Id FROM RECOMMENDATION_INTERSECTION i
            JOIN RECOMMENDATION r ON i.Rec_Id=r.Rec_Id WHERE i.Intersec_Id=2""").scalar_one() == 2
    clock(days=1)
    assert run()["reason"] == "unchanged"


def test_content_weights(engine):
    with db.transaction(engine) as conn:
        tables = db.load_snapshot(conn, pipeline.now())
    x = models.fit_catalog(tables)
    # Same text and genre, text only, genre only, neither.
    sims = (x[4] @ x.T).toarray()[0]
    np.testing.assert_allclose(sims[[4, 0, 2]], [1, .55, .45])
    assert (x[0] @ x[2].T).toarray()[0, 0] == 0


def test_feedback_order_and_same_day_rating(engine):
    with engine.begin() as conn:
        conn.exec_driver_sql("INSERT INTO RATING VALUES (1,1,'2026-03-07',1,'a@test',3),(2,5,'2026-03-07',1,'a@test',3)")
        conn.exec_driver_sql("""INSERT INTO RECOMMENDATION_INTERSECTION VALUES
            (2,'2026-03-07 11:01:00','Click',42),(3,'2026-03-07 11:02:00','Watch',42),
            (4,'2026-03-07 11:02:00','Impression',42),(5,'2026-03-08 01:00:00','Dismiss',42)""")
    with db.transaction(engine) as conn:
        tables = db.load_snapshot(conn, pipeline.now())
    weights, actions, pop = models.behavior_state(tables, [r.Content_Id for r in tables["CONTENT"]])
    assert weights[1, "a@test"] == {1: 1.0, 3: 1.5}
    assert actions[1, "a@test"] == {3: "Watch"}
    assert pop == {1: 1}


@pytest.mark.parametrize(("action", "expected"), [("Click", .5), ("Watch", 1), ("Dismiss", -1)])
def test_feedback_signal_in_ranking(engine, action, expected):
    with engine.begin() as conn:
        conn.exec_driver_sql("UPDATE RECOMMENDATION_INTERSECTION SET Intersec_Type=?", (action,))
        with_snapshot = db.load_snapshot(conn, pipeline.now())
    assert models.SIGNAL[action] == expected
    rows = models.recommendations(with_snapshot, models.fit_catalog(with_snapshot), pipeline.now().date(), 10)
    scores = {r["Content_Id"]: r["Rec_Score"] for r in rows if r["Email"] == "a@test"}
    assert (3 in scores) == (action == "Click")
    # Title 4 is identical to historical feedback title 3. Seed watch 1 is orthogonal.
    assert scores[4] == round(.85 * (1 + expected / np.sqrt(1 + expected ** 2)) / 2, 4)


def test_genres_without_vocabulary(engine, run):
    with engine.begin() as conn:
        conn.exec_driver_sql("UPDATE CONTENT SET Description='the'")
    assert run()["status"] == "success"
    assert get_recommendations(1, "a@test", 1, engine)[0]["content_id"] == 2
