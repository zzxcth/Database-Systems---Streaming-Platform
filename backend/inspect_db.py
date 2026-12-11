from sqlalchemy import inspect
from database import engine

inspector = inspect(engine)

for table in inspector.get_table_names():

    print(f"\nTABLE: {table}")
    print("-" * 40)

    for column in inspector.get_columns(table):
        print(
            column["name"],
            column["type"]
        )

    print(
        "Primary Key:",
        inspector.get_pk_constraint(table)
    )

    print(
        "Foreign Keys:",
        inspector.get_foreign_keys(table)
    )