import os
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL
from sqlalchemy.orm import sessionmaker

load_dotenv(Path(__file__).with_name(".env"))

DATABASE_URL = URL.create(
    drivername="mysql+pymysql",
    username=os.getenv("DB_USER"),
    password=os.getenv("DB_PASSWORD"),
    host=os.getenv("DB_HOST"),
    port=int(os.getenv("DB_PORT", "3306")),
    database=os.getenv("DB_NAME")
)

ssl_config = {
    "ca": os.environ["DB_SSL_CA"],
    "check_hostname": False,
    "verify_mode": "required"
}

if os.getenv("DB_SSL_CERT"):
    ssl_config["cert"] = os.getenv("DB_SSL_CERT")

if os.getenv("DB_SSL_KEY"):
    ssl_config["key"] = os.getenv("DB_SSL_KEY")

engine = create_engine(
    DATABASE_URL,
    pool_pre_ping=True,
    pool_recycle=1800,
    connect_args={
        "ssl": ssl_config
    }
)

SessionLocal = sessionmaker(bind=engine)


def test_connection():
    with engine.connect() as connection:
        result = connection.execute(
            text("SELECT DATABASE()")
        )

        print("Database connected:", result.scalar())


if __name__ == "__main__":
    test_connection()