import pytest
from sqlalchemy import text

from .ml_service import check_data_changes


@pytest.mark.parametrize(("sql", "action", "name"), [
    ("UPDATE CONTENT SET Description='space rescue' WHERE Content_Id=1", "retrain", "CONTENT"),
    ("UPDATE CONTENT SET Release_Date='2024-01-01' WHERE Content_Id=1", "retrain", "CONTENT"),
    ("UPDATE GENRE SET Name='Science Fiction' WHERE Genre_Id=1", "retrain", "GENRE"),
    ("DELETE FROM CLASSIFIED_AS WHERE Content_Id=2", "retrain", "CLASSIFIED_AS"),
    ("INSERT INTO PROFILE VALUES (2,'a@test')", "refresh", "PROFILE"),
    ("UPDATE WATCH_HISTORY SET Progress=80", "refresh", "WATCH_HISTORY"),
    ("INSERT INTO RATING VALUES (1,5,'2026-03-07',1,'b@test',1)", "refresh", "RATING"),
    ("UPDATE RECOMMENDATION_INTERSECTION SET Intersec_Type='Watch'", "refresh", "RECOMMENDATION_INTERSECTION"),
    ("UPDATE RECOMMENDATION SET Content_Id=2 WHERE Rec_Id=42", "refresh", "RECOMMENDATION_INTERSECTION"),
])
def test_sql_mutations(engine, tmp_path, run, sql, action, name):
    run()
    with engine.begin() as conn:
        conn.execute(text(sql))
    result = check_data_changes(engine=engine, state_dir=tmp_path / "state")
    assert result["action"] == action
    assert name in result["catalog_changes"] + result["behavior_changes"]
    assert result["published_today"]


def test_newly_effective_inputs(engine, tmp_path, run, clock):
    with engine.begin() as conn:
        conn.exec_driver_sql("UPDATE CONTENT SET Release_Date='2026-03-08' WHERE Content_Id=6")
        conn.exec_driver_sql("INSERT INTO RATING VALUES (1,5,'2026-03-08',1,'b@test',1)")
    run()
    options = dict(engine=engine, state_dir=tmp_path / "state")
    assert check_data_changes(**options)["action"] == "skip"
    assert check_data_changes(top_k=3, **options)["behavior_changes"] == ["top_k"]
    clock(days=1)
    assert check_data_changes(**options)["behavior_changes"] == ["RATING", "released_content"]
