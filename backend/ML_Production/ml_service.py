"""Backend entry points. An injected SQLAlchemy engine remains owned by the caller."""
from sqlalchemy import text

if __package__:
    from . import change_detector as changes, database as db, pipeline
else:
    import change_detector as changes
    import database as db
    import pipeline


def run_ml_pipeline(*, top_k=5, publish_to_db=False, force=False, engine=None, state_dir=None):
    return pipeline.run_pipeline(k=top_k, publish_to_db=publish_to_db, force=force,
                                 engine=engine, state_dir=state_dir)


def get_pipeline_status(*, engine=None, state_dir=None):
    with db.use_engine(engine) as engine, db.transaction(engine) as conn:
        today = pipeline.now().date()
        marker = db.latest_batch(conn, today)
        directory = pipeline.state_path(engine, state_dir)
        saved = changes.read_checkpoint(directory / "publication.json")
        matched = db.checkpoint_matches(conn, marker, saved)
        return {"latest_sql_batch": marker, "published_today": bool(marker and marker["date"] == today.isoformat()),
                "checkpoint_matches_sql": matched, "publication": saved.get("publication") if matched else None}


def check_data_changes(*, top_k=5, engine=None, state_dir=None):
    pipeline.validate_k(top_k)
    with db.use_engine(engine) as engine, db.transaction(engine) as conn:
        when = pipeline.now()
        directory = pipeline.state_path(engine, state_dir)
        _, _, marker, decision = pipeline.inspect_inputs(conn, directory, when, top_k)
    return {**decision, "has_changes": decision["action"] != "skip",
            "published_today": bool(marker and marker["date"] == when.date().isoformat())}


def get_recommendations(profile_id, email, top_k=5, engine=None):
    """Serve rows for the composite profile key from the most recent global batch."""
    pipeline.validate_k(top_k)
    stmt = text("""
        SELECT r.Rec_Id, r.Content_Id, c.Name, r.Rec_Score, r.Rec_Reason, r.Rec_Date
        FROM RECOMMENDATION r JOIN CONTENT c ON r.Content_Id=c.Content_Id
        WHERE r.Profile_Id=:profile AND r.Email=:email AND r.Rec_Score IS NOT NULL
          AND r.Rec_Date=(
            SELECT MAX(Rec_Date) FROM RECOMMENDATION WHERE Rec_Date <= :today
        )
        ORDER BY r.Rec_Score DESC, r.Rec_Id LIMIT :k
    """)
    params = {"profile": profile_id, "email": email, "k": top_k, "today": pipeline.now().date().isoformat()}
    with db.use_engine(engine) as engine, engine.connect() as conn:
        return [
            {"recommendation_id": int(row.Rec_Id), "content_id": int(row.Content_Id), "title": row.Name,
             "score": float(row.Rec_Score), "reason": row.Rec_Reason, "recommendation_date": str(row.Rec_Date)}
            for row in conn.execute(stmt, params)
        ]
