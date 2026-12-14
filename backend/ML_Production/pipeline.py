"""Preview or publish one SQL recommendation batch."""
import argparse
import json
import os
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

if __package__:
    from . import change_detector as changes, database as db, models
else:
    import change_detector as changes
    import database as db
    import models


TIMEZONE = ZoneInfo("America/New_York")


def now():
    return datetime.now(TIMEZONE)


def validate_k(k):
    if type(k) is not int or not 1 <= k <= 100:
        raise ValueError("top_k must be an integer between 1 and 100")


def state_path(engine, state_dir):
    base = Path(state_dir or os.getenv("ML_STATE_DIR") or Path(__file__).with_name(".ml-state"))
    url = engine.url
    identity = changes.digest([(engine.dialect.name, url.host, url.port, url.database)])
    return base / identity[:24]


def inspect_inputs(conn, directory, when, k):
    tables = db.load_snapshot(conn, when)
    current = changes.fingerprints(tables, when.date(), k)
    marker = db.latest_batch(conn, when.date())
    saved = changes.read_checkpoint(directory / "publication.json")
    previous = saved.get("fingerprints") if db.checkpoint_matches(conn, marker, saved) else None
    decision = changes.detect_changes(previous, current)
    warnings = models.prepare_inputs(tables)
    if warnings:
        decision["input_warnings"] = warnings
    return tables, current, marker, decision


def run_pipeline(*, k=5, publish_to_db=False, force=False, engine=None, state_dir=None):
    validate_k(k)
    if type(publish_to_db) is not bool:
        raise ValueError("publish_to_db must be a boolean")
    if force and publish_to_db:
        raise ValueError("Force is available only for a preview")

    with db.use_engine(engine) as engine:
        directory = state_path(engine, state_dir)
        when = now()
        day = when.date()
        with db.transaction(engine) as conn:
            tables, current, marker, decision = inspect_inputs(conn, directory, when, k)

        if force:
            decision["action"] = "retrain"
        if publish_to_db and marker and marker["date"] == day.isoformat():
            return {**decision, "status": "skipped", "reason": "already_published",
                    "pending_changes": decision["action"] != "skip", "action": "skip"}
        if decision["action"] == "skip":
            return {**decision, "status": "skipped", "reason": "unchanged", "pending_changes": False}

        key = changes.digest(sorted(current["catalog"].items()))
        cache = directory / "catalog.npz"
        matrix = None if force else models.load_features(cache, key, len(tables["CONTENT"]))
        fitted = matrix is None
        if fitted:
            matrix = models.fit_catalog(tables)
            decision["action"] = "retrain"
        rows = models.recommendations(tables, matrix, day, k)
        result = {**decision, "features": "fitted" if fitted else "cached",
                  "recommendations": len(rows), "profiles": len(tables["PROFILE"])}
        if not publish_to_db:
            return {**result, "status": "preview"}
        if not rows:
            return {**result, "status": "publication_deferred", "reason": "empty", "pending_changes": True}

        with db.transaction(engine, publish=True) as conn:
            checked = now()
            if checked.date() != day:
                return {**result, "status": "publication_deferred", "reason": "day_changed", "pending_changes": True}
            latest = db.latest_batch(conn, day)
            if latest and latest["date"] == day.isoformat():
                return {**result, "status": "skipped", "action": "skip", "reason": "already_published",
                        "pending_changes": True}
            inputs = db.load_snapshot(conn, checked)
            if latest != marker or changes.fingerprints(inputs, day, k) != current:
                return {**result, "status": "publication_deferred", "reason": "inputs_changed", "pending_changes": True}
            if fitted:
                models.save_features(cache, key, matrix)
            batch = db.append_batch(conn, rows, day)
            if now().date() != day:
                raise RuntimeError("Publication crossed New York midnight; retry with a fresh snapshot")

        # SQL is authoritative if the process stops between COMMIT and file replacement.
        publication = {"status": "inserted", "rows": len(rows), "first_id": batch["last_id"] - len(rows) + 1,
                       "last_id": batch["last_id"], "publication_date": batch["date"]}
        checkpoint = {"version": 1, "batch": batch, "fingerprints": current, "publication": publication}
        try:
            payload = json.dumps(checkpoint, indent=2).encode("utf-8")
            changes.atomic_write(directory / "publication.json", lambda stream: stream.write(payload))
        except OSError:
            return {**result, "status": "success", "publication": publication, "checkpoint_saved": False}
        return {**result, "status": "success", "publication": publication, "checkpoint_saved": True}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--top-k", type=int, default=5)
    parser.add_argument("--publish", action="store_true", help="Commit this batch to MySQL")
    parser.add_argument("--force", action="store_true", help="Fit and preview even when unchanged")
    args = parser.parse_args()
    print(json.dumps(run_pipeline(k=args.top_k, publish_to_db=args.publish, force=args.force), indent=2))
