
import os
from pathlib import Path

import pandas as pd
from sqlalchemy import create_engine, URL, text

# 1. Dataset location
DATA_DIR = (
    Path(__file__).resolve().parent.parent
    / "streaming-data-lake"
    / "cleaned"
    / "tables"
)

# 2. Database connection
url = URL.create(
    "mysql+pymysql",
    username=os.environ["DB_USER"],
    password=os.environ["DB_PASSWORD"],
    host=os.environ["DB_HOST"],
    port=int(os.environ["DB_PORT"]),
    database=os.environ["DB_NAME"],
)

# Safety check: local database only
if url.host not in {"localhost", "127.0.0.1"}:
    raise ValueError("Only local database imports are allowed.")

engine = create_engine(url, pool_pre_ping=True)

# 3. Import order based on foreign key dependencies
TABLES = [
    "ACCOUNT",
    "PLAN",
    "CONTENT",
    "CAST",
    "GENRE",
    "ACCOUNT_ALIAS",
    "PROFILE",
    "SUBSCRIPTION",
    "MOVIE",
    "TV_SERIES",
    "CLASSIFIED_AS",
    "FEATURES",
    "CONTENT_EXTERNAL_ID",
    "CONTENT_ASSET",
    "CONTENT_INSIGHT",
    "PAYMENT",
    "SEASON",
    "EPISODE",
    "RATING",
    "RECOMMENDATION",
    "REVIEW",
    "WATCH_HISTORY",
    "RECOMMENDATION_INTERSECTION",
]

try:
    # Check that all CSV files exist
    for table in TABLES:
        if not (DATA_DIR / f"{table}.csv").is_file():
            raise FileNotFoundError(f"Missing CSV: {table}")

    with engine.begin() as connection:

        # Prevent duplicate imports
        for table in TABLES:
            count = connection.execute(
                text(f"SELECT COUNT(*) FROM `{table.upper()}`")
            ).scalar()

            if count > 0:
                raise ValueError(
                    f"{table} already contains data."
                )

        total_rows = 0

        # Import all tables
        for table in TABLES:
            path = DATA_DIR / f"{table}.csv"

            df = pd.read_csv(
                path,
                encoding="utf-8-sig",
                keep_default_na=False,
                na_values=[""],
            )

            df.to_sql(
                name=table.upper(),
                con=connection,
                if_exists="append",
                index=False,
                chunksize=500,
            )

            total_rows += len(df)
            print(f"[OK] {table}: {len(df)} rows")

    print("\nImport completed successfully!")
    print(f"Total tables: {len(TABLES)}")
    print(f"Total rows: {total_rows}")

finally:
    engine.dispose()
