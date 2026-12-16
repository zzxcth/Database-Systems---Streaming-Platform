"""Validate and optionally insert ML_RECOMMENDATION.csv into MySQL."""

import argparse
from pathlib import Path

import pandas as pd
from database import create_engine_from_env
from lake import require

HERE = Path(__file__).resolve().parent
COLUMNS = [
    "Rec_Id",
    "Rec_Date",
    "Rec_Score",
    "Rec_Reason",
    "Profile_Id",
    "Email",
    "Content_Id",
]


def read_recommendations(path):
    frame = pd.read_csv(path)
    require(list(frame) == COLUMNS, "Recommendation CSV does not match the database column order")
    require(not frame.empty, "Recommendation CSV is empty")
    require(not frame.isna().any().any(), "Recommendation CSV contains NULL values")
    for column in ("Rec_Id", "Profile_Id", "Content_Id"):
        frame[column] = pd.to_numeric(frame[column], errors="raise", downcast="integer")
    frame["Rec_Score"] = pd.to_numeric(frame.Rec_Score, errors="raise")
    frame["Rec_Date"] = pd.to_datetime(frame.Rec_Date, errors="raise").dt.date
    require(frame.Rec_Id.gt(0).all(), "Rec_Id must be positive")
    require(frame.Rec_Score.between(0, 1).all(), "Rec_Score must be between zero and one")
    require(not frame.Rec_Id.duplicated().any(), "Duplicate Rec_Id in recommendation CSV")
    require(
        not frame.duplicated(["Profile_Id", "Email", "Content_Id"]).any(),
        "Duplicate profile-content recommendation in CSV",
    )
    return frame


def publish(engine, path, commit=False, reassign_rec_ids=False):
    try:
        from sqlalchemy import MetaData, Table, inspect, select
    except ImportError as exc:
        raise RuntimeError("Publishing requires SQLAlchemy and PyMySQL") from exc

    frame = read_recommendations(path)
    inspector = inspect(engine)
    require(
        {"RECOMMENDATION", "PROFILE", "CONTENT"}.issubset(inspector.get_table_names()),
        "Database is missing recommendation, profile, or content tables",
    )
    database_columns = [column["name"] for column in inspector.get_columns("RECOMMENDATION")]
    require(database_columns == COLUMNS, "Database RECOMMENDATION schema differs from the CSV")

    with engine.begin() as connection:
        metadata = MetaData()
        recommendation = Table("RECOMMENDATION", metadata, autoload_with=connection)
        profile = Table("PROFILE", metadata, autoload_with=connection)
        content = Table("CONTENT", metadata, autoload_with=connection)
        profiles = set(
            connection.execute(select(profile.c.Profile_Id, profile.c.Email)).tuples().all()
        )
        contents = set(connection.execute(select(content.c.Content_Id)).scalars().all())
        requested_profiles = set(frame[["Profile_Id", "Email"]].itertuples(index=False, name=None))
        require(requested_profiles <= profiles, "Recommendation CSV references a missing profile")
        require(set(frame.Content_Id) <= contents, "Recommendation CSV references missing content")

        if reassign_rec_ids:
            last = connection.execute(
                select(recommendation.c.Rec_Id)
                .order_by(recommendation.c.Rec_Id.desc())
                .limit(1)
                .with_for_update()
            ).scalar_one_or_none()
            first = int(last or 0) + 1
            frame["Rec_Id"] = range(first, first + len(frame))
        else:
            existing = set(
                connection.execute(
                    select(recommendation.c.Rec_Id).where(
                        recommendation.c.Rec_Id.in_(frame.Rec_Id.tolist())
                    )
                ).scalars()
            )
            require(not existing, f"Rec_Id already exists in database: {sorted(existing)[:5]}")

        records = frame.to_dict(orient="records")
        if commit:
            connection.execute(recommendation.insert(), records)

    return {
        "status": "inserted" if commit else "validated",
        "rows": len(frame),
        "first_id": int(frame.Rec_Id.min()),
        "last_id": int(frame.Rec_Id.max()),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--file", type=Path, default=HERE / "ML_RECOMMENDATION.csv")
    parser.add_argument(
        "--commit",
        action="store_true",
        help="Insert after validation. Without this flag the command is a read-only dry run.",
    )
    parser.add_argument(
        "--reassign-rec-ids",
        action="store_true",
        help="Allocate a new contiguous Rec_Id range while holding the current last row lock.",
    )
    args = parser.parse_args()
    db_engine = create_engine_from_env()
    try:
        result = publish(db_engine, args.file, args.commit, args.reassign_rec_ids)
    finally:
        db_engine.dispose()
    print(
        f"{result['status'].capitalize()} {result['rows']} recommendations "
        f"with Rec_Id {result['first_id']}-{result['last_id']}."
    )
