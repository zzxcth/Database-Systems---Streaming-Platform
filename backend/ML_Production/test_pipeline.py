from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from threading import Barrier
from unittest.mock import MagicMock

import pytest
from sqlalchemy.exc import IntegrityError

from . import database as db
from . import models
from . import pipeline


def test_preview_rollback_and_retry(engine, tmp_path, run):
    with engine.begin() as conn:
        conn.exec_driver_sql("""CREATE TRIGGER fail_second BEFORE INSERT ON RECOMMENDATION
            WHEN NEW.Rec_Id=44 BEGIN SELECT RAISE(ABORT,'simulated insert failure'); END""")
    assert run(publish=False)["status"] == "preview"
    with pytest.raises(IntegrityError):
        run()
    assert not list(tmp_path.rglob("publication.json"))
    with engine.begin() as conn:
        assert conn.exec_driver_sql("SELECT Rec_Id FROM RECOMMENDATION").scalars().all() == [42]
        conn.exec_driver_sql("DROP TRIGGER fail_second")
    assert run()["publication"]["first_id"] == 43
    assert run()["reason"] == "already_published"


def test_crash_after_commit(engine, tmp_path, run, clock, monkeypatch):
    from . import change_detector
    original = change_detector.atomic_write
    def fail_checkpoint(path, writer):
        if path.name == "publication.json":
            raise OSError("simulated full disk")
        original(path, writer)
    monkeypatch.setattr(change_detector, "atomic_write", fail_checkpoint)
    assert run()["checkpoint_saved"] is False
    assert run()["reason"] == "already_published"
    monkeypatch.setattr(change_detector, "atomic_write", original)
    clock(days=1)
    assert run()["checkpoint_saved"] is True


def test_empty_batch_remains_retryable(engine, run):
    with engine.begin() as conn:
        conn.exec_driver_sql("UPDATE CONTENT SET Release_Date='2030-01-01'")
    assert run()["reason"] == "empty"
    with engine.begin() as conn:
        conn.exec_driver_sql("UPDATE CONTENT SET Release_Date='2020-01-01' WHERE Content_Id=1")
    assert run()["recommendations"] == 1


def test_invalid_inputs_do_not_publish(engine, run):
    with engine.begin() as conn:
        conn.exec_driver_sql("INSERT INTO RATING VALUES (1,6,'2026-03-07',1,'a@test',1)")
    with pytest.raises(ValueError, match="Rating outside"):
        run()
    with engine.connect() as conn:
        assert conn.exec_driver_sql("SELECT COUNT(*) FROM RECOMMENDATION").scalar() == 1


def test_concurrent_publishers(engine, run, monkeypatch):
    original = models.recommendations
    ready = Barrier(2)
    def synchronized(*args):
        rows = original(*args)
        ready.wait(timeout=15)
        return rows
    monkeypatch.setattr(models, "recommendations", synchronized)
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda _: run(), range(2)))
    assert sorted(r["status"] for r in results) == ["skipped", "success"]
    with engine.connect() as conn:
        count = conn.exec_driver_sql("SELECT COUNT(*) FROM RECOMMENDATION WHERE Rec_Date='2026-03-07'").scalar()
    assert count == next(r["recommendations"] for r in results if r["status"] == "success")


def test_source_change_during_ranking(engine, run, monkeypatch):
    original = models.recommendations
    def rating_arrives(*args):
        rows = original(*args)
        with engine.begin() as conn:
            conn.exec_driver_sql("INSERT INTO RATING VALUES (1,1,'2026-03-07',1,'a@test',3)")
        return rows
    monkeypatch.setattr(models, "recommendations", rating_arrives)
    assert run()["reason"] == "inputs_changed"
    monkeypatch.setattr(models, "recommendations", original)
    assert run()["status"] == "success"


def test_new_york_midnight_rolls_back(engine, run, clock, monkeypatch):
    original = db.append_batch
    def crosses_midnight(*args):
        result = original(*args)
        clock(hours=12)
        return result
    monkeypatch.setattr(db, "append_batch", crosses_midnight)
    with pytest.raises(RuntimeError, match="midnight"):
        run()
    with engine.connect() as conn:
        assert conn.exec_driver_sql("SELECT COUNT(*) FROM RECOMMENDATION").scalar() == 1
    monkeypatch.setattr(db, "append_batch", original)
    assert run()["publication"]["publication_date"] == "2026-03-08"


@pytest.mark.parametrize("corrupt", [True, False])
def test_cache_recovery(engine, tmp_path, run, clock, corrupt):
    run()
    path = next(tmp_path.rglob("catalog.npz"))
    if corrupt:
        path.write_bytes(b"invalid cache")
    else:
        path.unlink()
    clock(days=1)
    result = run(k=2)
    assert (result["action"], result["features"]) == ("retrain", "fitted")


def test_catalog_edit_refits(engine, run, clock):
    run()
    with engine.begin() as conn:
        conn.exec_driver_sql("UPDATE CONTENT SET Description='ocean fish' WHERE Content_Id=2")
    clock(days=1)
    result = run()
    assert (result["action"], result["features"]) == ("retrain", "fitted")


@pytest.mark.parametrize("acquired", [1, 0, None])
def test_mysql_session_lock_cleanup(acquired):
    engine = MagicMock()
    conn = engine.connect.return_value.__enter__.return_value
    conn.dialect.name = "mysql"
    conn.invalidated = False
    conn.scalar.side_effect = [acquired, 1]
    with pytest.raises(ValueError if acquired else TimeoutError):
        with db.transaction(engine, publish=True):
            raise ValueError("insertion failed")
    calls = [str(call.args[0]) for call in conn.scalar.call_args_list]
    assert "GET_LOCK" in calls[0]
    if acquired:
        assert "RELEASE_LOCK" in calls[1]
        assert conn.begin.return_value.__exit__.call_args.args[0] is ValueError
    else:
        assert len(calls) == 1


def test_publication_uses_local_date_across_dst(engine, run, monkeypatch):
    utc = [datetime(2026, 11, 1, 3, 59, tzinfo=timezone.utc)]
    monkeypatch.setattr(pipeline, "now", lambda: utc[0].astimezone(pipeline.TIMEZONE))
    assert run()["publication"]["publication_date"] == "2026-10-31"
    utc[0] = datetime(2026, 11, 1, 4, 1, tzinfo=timezone.utc)
    assert run(k=2)["publication"]["publication_date"] == "2026-11-01"
    # Both occurrences of 01:30 belong to the already occupied local date.
    for hour in (5, 6):
        utc[0] = datetime(2026, 11, 1, hour, 30, tzinfo=timezone.utc)
        assert run(k=3)["reason"] == "already_published"


def test_existing_sql_row_reserves_day_without_state(engine, run):
    with engine.begin() as conn:
        conn.exec_driver_sql("UPDATE RECOMMENDATION SET Rec_Date='2026-03-07' WHERE Rec_Id=42")
    assert run()["reason"] == "already_published"
