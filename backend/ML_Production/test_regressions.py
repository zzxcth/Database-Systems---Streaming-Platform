"""Regression tests for partially populated SQL tables and saved state."""
import json

import pytest

from . import check_data_changes, get_pipeline_status, get_recommendations


@pytest.mark.parametrize("sql,field", [
    ("UPDATE content SET Release_Date=NULL WHERE Content_Id=2", "CONTENT.Release_Date"),
    ("UPDATE content SET Description=NULL WHERE Content_Id=2", "CONTENT.Description"),
    ("UPDATE watch_history SET Progress=NULL", "WATCH_HISTORY.Progress"),
    ("UPDATE watch_history SET Completed=NULL", "WATCH_HISTORY.Completed"),
    ("INSERT INTO rating VALUES (1,NULL,'2026-03-07',1,'a@test',1)", "RATING.Score"),
    ("INSERT INTO rating VALUES (1,4,'2026-03-07',1,NULL,1)", "RATING.Email"),
    ("UPDATE recommendation_intersection SET Intersec_Type=NULL", "RECOMMENDATION_INTERSECTION.Intersec_Type"),
])
def test_nullable_inputs(engine, run, sql, field):
    with engine.begin() as conn:
        conn.exec_driver_sql(sql)
    result = run()
    assert result["status"] == "success"
    assert result["input_warnings"][field] == 1
    rows = get_recommendations(1, "a@test", engine=engine)
    assert rows
    if field == "CONTENT.Release_Date":
        assert 2 not in {r["content_id"] for r in rows}


def test_missing_score_does_not_hide_other_rows(engine, run):
    run()
    first, second = get_recommendations(1, "a@test", 2, engine)
    with engine.begin() as conn:
        conn.exec_driver_sql("UPDATE recommendation SET Rec_Score=NULL WHERE Rec_Id=?",
                             (first["recommendation_id"],))
    assert get_recommendations(1, "a@test", 1, engine) == [second]


def test_partial_batch_marks_changes_without_republishing_today(engine, run, tmp_path, clock):
    published = run()["publication"]
    with engine.begin() as conn:
        conn.exec_driver_sql("DELETE FROM recommendation WHERE Rec_Id=?", (published["first_id"] + 1,))
    kwargs = dict(engine=engine, state_dir=tmp_path / "state")
    status = get_pipeline_status(**kwargs)
    assert status["published_today"] and not status["checkpoint_matches_sql"]
    assert status["publication"] is None
    assert check_data_changes(**kwargs)["has_changes"]
    assert run()["reason"] == "already_published"
    clock(days=1)
    assert run()["status"] == "success"
    assert get_pipeline_status(**kwargs)["checkpoint_matches_sql"]


@pytest.mark.parametrize("field", ["behavior", "catalog"])
def test_invalid_nested_checkpoint_is_not_trusted(engine, run, tmp_path, field):
    run()
    path = next(tmp_path.rglob("publication.json"))
    checkpoint = json.loads(path.read_text())
    checkpoint["fingerprints"][field] = None
    path.write_text(json.dumps(checkpoint))
    kwargs = dict(engine=engine, state_dir=tmp_path / "state")
    assert check_data_changes(**kwargs)["action"] == "retrain"
    assert not get_pipeline_status(**kwargs)["checkpoint_matches_sql"]

