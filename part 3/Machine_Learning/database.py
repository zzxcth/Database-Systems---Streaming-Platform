"""Load the Part II relational snapshot directly from a MySQL database."""

import os
from pathlib import Path

import pandas as pd
from lake import require

TABLES = (
    "ACCOUNT",
    "ACCOUNT_ALIAS",
    "CAST",
    "CLASSIFIED_AS",
    "CONTENT",
    "CONTENT_ASSET",
    "CONTENT_EXTERNAL_ID",
    "CONTENT_INSIGHT",
    "EPISODE",
    "FEATURES",
    "GENRE",
    "MOVIE",
    "PAYMENT",
    "PLAN",
    "PROFILE",
    "RATING",
    "RECOMMENDATION",
    "RECOMMENDATION_INTERSECTION",
    "REVIEW",
    "SEASON",
    "SUBSCRIPTION",
    "TV_SERIES",
    "WATCH_HISTORY",
)


def create_engine_from_env():
    """Create a SQLAlchemy engine without placing credentials in source code."""
    try:
        from sqlalchemy import URL, create_engine
    except ImportError as exc:
        raise RuntimeError(
            "Database mode requires SQLAlchemy and PyMySQL. Run: "
            "pip install -r requirements.txt"
        ) from exc

    supplied_url = os.environ.get("STREAMING_DB_URL")
    if supplied_url:
        return create_engine(supplied_url, pool_pre_ping=True)

    names = ("DB_HOST", "DB_NAME", "DB_USER", "DB_PASSWORD")
    missing = [name for name in names if not os.environ.get(name)]
    require(not missing, f"Missing database environment variables: {', '.join(missing)}")
    try:
        port = int(os.environ.get("DB_PORT", "3306"))
    except ValueError as exc:
        raise ValueError("DB_PORT must be an integer") from exc
    url = URL.create(
        "mysql+pymysql",
        username=os.environ["DB_USER"],
        password=os.environ["DB_PASSWORD"],
        host=os.environ["DB_HOST"],
        port=port,
        database=os.environ["DB_NAME"],
        query={"charset": "utf8mb4"},
    )
    return create_engine(url, pool_pre_ping=True)


def _validate_relations(tables, inspector):
    checked, fields = [], []
    for name in TABLES:
        frame = tables[name]
        metadata = inspector.get_columns(name)
        expected = [column["name"] for column in metadata]
        require(list(frame) == expected, f"Unexpected column order or names in {name}")
        primary = inspector.get_pk_constraint(name).get("constrained_columns") or []
        require(primary, f"No primary key reported for {name}")
        require(
            not frame[primary].isna().any().any() and not frame.duplicated(primary).any(),
            f"Invalid primary key in {name}",
        )
        checked.append((name, "PK", ", ".join(primary), "", len(frame), 0))
        pk_set = set(primary)
        for column in metadata:
            key = column["name"]
            fields.append(
                (
                    name,
                    key,
                    str(column["type"]),
                    key in pk_set,
                    int(frame[key].isna().sum()),
                    int(frame[key].nunique()),
                )
            )
            if not column.get("nullable", True):
                require(frame[key].notna().all(), f"{name}.{key} has NULL values")
        for foreign in inspector.get_foreign_keys(name):
            keys = foreign.get("constrained_columns") or []
            parent = foreign.get("referred_table")
            targets = foreign.get("referred_columns") or []
            require(keys and parent in tables and targets, f"Incomplete foreign key in {name}")
            actual = list(frame[keys].dropna().itertuples(index=False, name=None))
            parents = set(tables[parent][targets].itertuples(index=False, name=None))
            require(all(key in parents for key in actual), f"Invalid foreign key in {name}")
            checked.append(
                (
                    name,
                    "FK",
                    ", ".join(keys),
                    f"{parent}({', '.join(targets)})",
                    len(actual),
                    len(frame) - len(actual),
                )
            )
    return checked, fields


def load_database(engine, results):
    """Return the same model inputs as lake.load_snapshot, sourced from SQL."""
    try:
        from sqlalchemy import inspect, text
    except ImportError as exc:
        raise RuntimeError("Database mode requires SQLAlchemy") from exc

    results = Path(results)
    results.mkdir(parents=True, exist_ok=True)
    inspector = inspect(engine)
    available = set(inspector.get_table_names())
    missing = sorted(set(TABLES) - available)
    require(not missing, f"Database is missing required tables: {', '.join(missing)}")

    tables = {}
    with engine.connect() as connection:
        for name in TABLES:
            quoted = engine.dialect.identifier_preparer.quote_identifier(name)
            tables[name] = pd.read_sql_query(text(f"SELECT * FROM {quoted}"), connection)

    checked, fields = _validate_relations(tables, inspector)
    pd.DataFrame(
        checked,
        columns=[
            "table",
            "constraint",
            "columns",
            "references",
            "keys_checked",
            "nullable_rows_skipped",
        ],
    ).to_csv(results / "keys.csv", index=False)
    pd.DataFrame(
        fields,
        columns=["table", "column", "mysql_type", "part_of_pk", "nulls", "distinct_non_null"],
    ).to_csv(results / "columns.csv", index=False)
    pd.DataFrame(
        [
            {
                "path": f"database/{name}",
                "format": "SQL table",
                "records": len(tables[name]),
                "fields": ", ".join(tables[name].columns),
                "provenance": "Part II relational database snapshot.",
                "sha256": "",
            }
            for name in TABLES
        ]
    ).to_csv(results / "dataset_inventory.csv", index=False)
    pd.DataFrame(
        columns=["file", "column", "rows", "nulls", "distinct_non_null"]
    ).to_csv(results / "raw_columns.csv", index=False)

    content = tables["CONTENT"].set_index("Content_Id").sort_index()
    require(content.index.is_unique, "Duplicate Content_Id in CONTENT")
    require(content["Description"].notna().all(), "CONTENT contains a missing description")
    descriptions = {int(cid): str(value).strip() for cid, value in content.Description.items()}
    require(all(descriptions.values()), "CONTENT contains an empty description")

    ids = set(content.index)
    movies = set(tables["MOVIE"].Content_Id)
    series = set(tables["TV_SERIES"].Content_Id)
    require(not movies & series and movies | series == ids, "MOVIE/TV_SERIES specialization failed")
    watch = tables["WATCH_HISTORY"]
    require(
        (watch.Season_Id.isna() == watch.Episode_Id.isna()).all()
        and watch.loc[watch.Season_Id.isna(), "Content_Id"].isin(movies).all(),
        "Invalid movie/episode XOR",
    )
    require(
        pd.to_numeric(watch.Progress).between(0, 100).all()
        and watch.Completed.isin([0, 1, True, False]).all(),
        "Unexpected watch values",
    )
    require(
        (pd.to_datetime(watch.End_Time) >= pd.to_datetime(watch.Start_Time)).all(),
        "WATCH_HISTORY ends before it starts",
    )
    require(
        pd.to_numeric(tables["RATING"].Score).between(1, 5).all(),
        "Rating outside Part II 1-5 scale",
    )
    cross = tables["CONTENT_EXTERNAL_ID"]
    require(
        set(cross.Content_Id) == ids
        and not cross.duplicated(["Source_System", "Content_Type", "External_Id"]).any(),
        "Invalid external ID crosswalk",
    )
    feedback = tables["RECOMMENDATION_INTERSECTION"]
    require(
        feedback.Intersec_Type.isin(["Impression", "Click", "Watch", "Dismiss"]).all(),
        "Unexpected recommendation interaction type",
    )

    foreign_keys = sum(len(inspector.get_foreign_keys(name)) for name in TABLES)
    primary_keys = sum(bool(inspector.get_pk_constraint(name).get("constrained_columns")) for name in TABLES)
    composite_keys = sum(
        len(inspector.get_pk_constraint(name).get("constrained_columns") or []) > 1
        for name in TABLES
    )
    return (
        tables,
        content,
        descriptions,
        {
            "source": "database",
            "dialect": engine.dialect.name,
            "database": engine.url.database,
            "tables": len(tables),
            "files": 0,
            "pk": primary_keys,
            "fk": foreign_keys,
            "composite_pk": composite_keys,
            "raw_id_overlap": None,
            "raw_log_events": None,
            "raw_reviews": None,
            "ddl_sha256": None,
        },
    )
