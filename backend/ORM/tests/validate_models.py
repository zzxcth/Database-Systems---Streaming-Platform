from sqlalchemy import inspect
from sqlalchemy.orm import configure_mappers

from pathlib import Path

if not __package__ or __package__ in {"tests", "benchmarks"}:
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from ORM.database import Base, get_engine
from ORM import models


def normalize_type(column_type):
    normalized = column_type.compile(
        dialect=get_engine().dialect
    ).upper().replace(" ", "")

    # NUMERIC and DECIMAL are equivalent in MySQL
    return normalized.replace("NUMERIC", "DECIMAL")

def validate_models():
    configure_mappers()

    inspector = inspect(get_engine())
    database_tables = set(inspector.get_table_names())
    errors = []

    for table_name, table in Base.metadata.tables.items():
        table_errors = []

        # 1. Table existence
        if table_name not in database_tables:
            errors.append(f"{table_name}: Table not found")
            print(f"[FAIL] {table_name}")
            continue

        db_columns = {
            col["name"]: col
            for col in inspector.get_columns(table_name)
        }

        orm_columns = {
            col.name: col
            for col in table.columns
        }

        # 2. Column names
        if set(db_columns) != set(orm_columns):
            table_errors.append(
                "Column names do not match"
            )

        # 3. Data types and nullable constraints
        for name, column in orm_columns.items():
            if name not in db_columns:
                continue

            db_column = db_columns[name]

            orm_type = normalize_type(column.type)
            db_type = normalize_type(db_column["type"])

            # MySQL represents BOOLEAN as TINYINT(1)
            boolean_match = (
                orm_type in {"BOOL", "BOOLEAN"}
                and db_type == "TINYINT(1)"
            )

            if orm_type != db_type and not boolean_match:
                table_errors.append(
                    f"{name}: ORM={orm_type}, DB={db_type}"
                )

            if column.nullable != db_column["nullable"]:
                table_errors.append(
                    f"{name}: Nullable mismatch"
                )

        # 4. Primary keys
        db_pk = inspector.get_pk_constraint(
            table_name
        )["constrained_columns"]

        orm_pk = [
            col.name for col in table.primary_key.columns
        ]

        if db_pk != orm_pk:
            table_errors.append(
                f"Primary key: ORM={orm_pk}, DB={db_pk}"
            )

        # 5. Foreign keys
        db_fks = {
            (
                tuple(fk["constrained_columns"]),
                fk["referred_table"],
                tuple(fk["referred_columns"])
            )
            for fk in inspector.get_foreign_keys(table_name)
        }

        orm_fks = {
            (
                tuple(element.parent.name for element in fk.elements),
                fk.referred_table.name,
                tuple(element.column.name for element in fk.elements)
            )
            for fk in table.foreign_key_constraints
        }

        if db_fks != orm_fks:
            table_errors.append(
                f"Foreign keys: ORM={orm_fks}, DB={db_fks}"
            )

        # Validation result
        if table_errors:
            print(f"[FAIL] {table_name}")

            for error in table_errors:
                print(f"  - {error}")
                errors.append(f"{table_name}: {error}")
        else:
            print(f"[PASS] {table_name}")

    print("\n--- Validation Summary ---")
    print(f"Models checked: {len(Base.metadata.tables)}")
    print(f"Issues found: {len(errors)}")

    if errors:
        print("Schema validation failed.")
    else:
        print("All ORM models match the database schema.")

    return not errors


if __name__ == "__main__":
    raise SystemExit(0 if validate_models() else 1)
