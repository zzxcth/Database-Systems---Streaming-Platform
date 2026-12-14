from pathlib import Path

import pandas as pd

if not __package__ or __package__ in {"tests", "benchmarks"}:
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from ORM.database import get_engine

columns_query = """
SELECT TABLE_NAME, COLUMN_NAME, COLUMN_TYPE,
       IS_NULLABLE, COLUMN_KEY, EXTRA
FROM INFORMATION_SCHEMA.COLUMNS
WHERE TABLE_SCHEMA = DATABASE()
ORDER BY TABLE_NAME, ORDINAL_POSITION
"""

foreign_keys_query = """
SELECT TABLE_NAME, COLUMN_NAME,
       REFERENCED_TABLE_NAME, REFERENCED_COLUMN_NAME,
       CONSTRAINT_NAME
FROM INFORMATION_SCHEMA.KEY_COLUMN_USAGE
WHERE TABLE_SCHEMA = DATABASE()
AND REFERENCED_TABLE_NAME IS NOT NULL
ORDER BY TABLE_NAME, CONSTRAINT_NAME, ORDINAL_POSITION
"""

def export_schema(output_dir=None):
    destination = Path(output_dir) if output_dir is not None else Path(__file__).resolve().parent
    destination.mkdir(parents=True, exist_ok=True)
    with get_engine().connect() as connection:
        columns = pd.read_sql(columns_query, connection)
        foreign_keys = pd.read_sql(foreign_keys_query, connection)
    columns.to_csv(destination / "schema_columns.csv", index=False)
    foreign_keys.to_csv(destination / "schema_foreign_keys.csv", index=False)


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Export the active database schema")
    parser.add_argument("--output-dir", type=Path)
    export_schema(parser.parse_args().output_dir)
    print("Schema export completed.")
