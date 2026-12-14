import os
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import create_engine, URL
from sqlalchemy.orm import DeclarativeBase, sessionmaker

load_dotenv(Path(__file__).resolve().parent / ".env")


class Base(DeclarativeBase):
    pass


engine = None

SessionLocal = sessionmaker(
    expire_on_commit=False
)


def get_ssl_config():

    ca = os.getenv("DB_SSL_CA")
    cert = os.getenv("DB_SSL_CERT")
    key = os.getenv("DB_SSL_KEY")

    if not any((ca, cert, key)):
        return {}

    if not ca:
        raise ValueError(
            "DB_SSL_CA is required when SSL is configured"
        )

    if bool(cert) != bool(key):
        raise ValueError(
            "DB_SSL_CERT and DB_SSL_KEY must be provided together"
        )

    ssl_config = {
        "ca": ca,
        "verify_mode": "required",
        "check_hostname": True
    }

    if cert and key:
        ssl_config["cert"] = cert
        ssl_config["key"] = key

    for name in ("ca", "cert", "key"):

        if name in ssl_config:

            path = Path(
                ssl_config[name]
            ).expanduser().resolve()

            if not path.is_file():
                raise FileNotFoundError(
                    f"SSL certificate file not found: {name}"
                )

            ssl_config[name] = str(path)

    return {"ssl": ssl_config}


def create_engine_from_env():

    required = (
        "DB_HOST",
        "DB_NAME",
        "DB_USER",
        "DB_PASSWORD"
    )

    missing = [
        name for name in required
        if not os.getenv(name)
    ]

    if missing:
        raise ValueError(
            "Missing database settings: " + ", ".join(missing)
        )

    database_url = URL.create(
        drivername="mysql+pymysql",
        username=os.environ["DB_USER"],
        password=os.environ["DB_PASSWORD"],
        host=os.environ["DB_HOST"],
        port=int(os.getenv("DB_PORT", "3306")),
        database=os.environ["DB_NAME"],
        query={"charset": "utf8mb4"}
    )

    return create_engine(
        database_url,
        pool_pre_ping=True,
        pool_recycle=1800,
        hide_parameters=True,
        connect_args=get_ssl_config()
    )


def configure_database(external_engine=None):

    global engine

    if engine is not None:

        if external_engine is None or external_engine is engine:
            return engine

        raise RuntimeError(
            "ORM database has already been configured"
        )

    selected_engine = (
        external_engine
        if external_engine is not None
        else create_engine_from_env()
    )

    if selected_engine.dialect.name != "mysql":
        raise ValueError("Expected a MySQL engine")

    SessionLocal.configure(bind=selected_engine)

    engine = selected_engine

    return engine


def get_engine():

    if engine is None:
        return configure_database()

    return engine