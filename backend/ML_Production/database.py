import logging
import os
from contextlib import contextmanager
from pathlib import Path
from dotenv import load_dotenv
from sqlalchemy import URL, create_engine, text
from sqlalchemy.engine import make_url

load_dotenv(Path(__file__).resolve().parent / ".env")


def get_ssl_config():
    ca = os.getenv("DB_SSL_CA")
    cert = os.getenv("DB_SSL_CERT")
    key = os.getenv("DB_SSL_KEY")

    # Local connection without SSL
    if not any((ca, cert, key)):
        return {}

    # Validate SSL configuration
    if not ca:
        raise ValueError("DB_SSL_CA is required when SSL is configured")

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

    # Validate certificate files
    for name in ("ca", "cert", "key"):
        if name in ssl_config:
            path = Path(ssl_config[name]).expanduser().resolve()

            if not path.is_file():
                raise FileNotFoundError(
                    f"SSL certificate file not found: {name}"
                )

            ssl_config[name] = str(path)

    return {"ssl": ssl_config}


def create_engine_from_env():
    if supplied := os.getenv("STREAMING_DB_URL"):
        url = make_url(supplied)

        if url.get_backend_name() != "mysql":
            raise ValueError("STREAMING_DB_URL must point to MySQL")

    else:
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

        url = URL.create(
            "mysql+pymysql",
            username=os.environ["DB_USER"],
            password=os.environ["DB_PASSWORD"],
            host=os.environ["DB_HOST"],
            port=int(os.getenv("DB_PORT", "3306")),
            database=os.environ["DB_NAME"],
            query={"charset": "utf8mb4"},
        )

    return create_engine(
        url,
        pool_pre_ping=True,
        hide_parameters=True,
        connect_args=get_ssl_config()
    )

@contextmanager
def use_engine(engine):
    if engine is not None:
        yield engine
        return
    owned = create_engine_from_env()
    try:
        yield owned
    finally:
        owned.dispose()


@contextmanager
def transaction(engine, *, publish=False):
    """Consistent reads. All cooperating MySQL publishers share a session lock."""
    with engine.connect() as conn:
        if conn.dialect.name == "sqlite":
            # sqlite3's legacy mode does not start a transaction on SELECT.
            conn.exec_driver_sql("BEGIN IMMEDIATE" if publish else "BEGIN")
            try:
                yield conn
                conn.commit()
            except BaseException:
                conn.rollback()
                raise
            return

        if conn.dialect.name != "mysql":
            raise ValueError("Expected a MySQL engine")
        conn.execution_options(isolation_level="REPEATABLE READ")
        lock = {"name": "streaming_platform_ml_publication"}
        locked = False
        try:
            if publish:
                locked = conn.scalar(text("SELECT GET_LOCK(:name, 30)"), lock) == 1
                if not locked:
                    raise TimeoutError("MySQL publication lock unavailable")
                conn.rollback()  # The session lock survives the transaction boundary.
            with conn.begin():
                yield conn
        finally:
            if locked and not conn.invalidated:
                try:
                    if conn.scalar(text("SELECT RELEASE_LOCK(:name)"), lock) != 1:
                        raise RuntimeError("Publication lock was lost")
                except Exception:
                    # A committed publication must not be reported as failed.
                    # Closing the physical session also releases its named lock.
                    conn.invalidate()
                    logging.getLogger(__name__).exception(
                        "Discarded the MySQL connection after a publication unlock failure"
                    )


CATALOG_QUERIES = {
    "CONTENT": "SELECT Content_Id, Description, Release_Date FROM CONTENT ORDER BY Content_Id",
    "GENRE": "SELECT Genre_Id, Name FROM GENRE ORDER BY Genre_Id",
    "CLASSIFIED_AS": "SELECT Genre_Id, Content_Id FROM CLASSIFIED_AS ORDER BY Genre_Id, Content_Id",
}
BEHAVIOR_QUERIES = {
    "PROFILE": "SELECT Profile_Id, Email FROM PROFILE ORDER BY Profile_Id, Email",
    "WATCH_HISTORY": """
        SELECT w.Profile_Id, p.Email, w.Watch_Id, w.Content_Id, w.Start_Time,
               w.End_Time, w.Progress, w.Completed
        FROM WATCH_HISTORY w LEFT JOIN PROFILE p ON p.Profile_Id=w.Profile_Id AND p.Email=w.Email
        WHERE w.End_Time <= :cutoff ORDER BY w.Profile_Id, w.Email, w.Watch_Id
    """,
    "RATING": """
        SELECT v.Rating_Id, v.Profile_Id, p.Email, v.Content_Id, v.Score, v.`Date`
        FROM RATING v LEFT JOIN PROFILE p ON p.Profile_Id=v.Profile_Id AND p.Email=v.Email
        WHERE v.`Date` <= :today ORDER BY v.`Date`, v.Rating_Id
    """,
    "RECOMMENDATION_INTERSECTION": """
        SELECT i.Intersec_Id, i.Intersec_Date, i.Intersec_Type, i.Rec_Id,
               r.Profile_Id, p.Email, r.Content_Id
        FROM RECOMMENDATION_INTERSECTION i LEFT JOIN RECOMMENDATION r ON i.Rec_Id=r.Rec_Id
        LEFT JOIN PROFILE p ON r.Profile_Id=p.Profile_Id AND r.Email=p.Email
        WHERE i.Intersec_Date <= :cutoff ORDER BY i.Intersec_Date, i.Intersec_Id
    """,
}


def load_snapshot(conn, when):
    # Part II DATE/DATETIME fields hold New York wall time.
    params = {"cutoff": when.replace(tzinfo=None).isoformat(sep=" "), "today": when.date().isoformat()}
    return {
        name: conn.execute(text(query), params).all()
        for name, query in (CATALOG_QUERIES | BEHAVIOR_QUERIES).items()
    }


def latest_batch(conn, today):
    row = conn.execute(text("""
        SELECT Rec_Date, Rec_Id FROM RECOMMENDATION WHERE Rec_Date <= :today
        ORDER BY Rec_Date DESC, Rec_Id DESC LIMIT 1
    """), {"today": today.isoformat()}).first()
    return {"date": str(row.Rec_Date), "last_id": int(row.Rec_Id)} if row else None


def checkpoint_matches(conn, marker, saved):
    """Check the whole ID range, even if an interior row has disappeared."""
    if not marker or saved.get("batch") != marker:
        return False
    published = saved.get("publication")
    if not isinstance(published, dict):
        return False
    count = published.get("rows")
    if (type(count) is not int or count <= 0
            or published.get("publication_date") != marker["date"]
            or published.get("last_id") != marker["last_id"]
            or published.get("first_id") != marker["last_id"] - count + 1):
        return False
    row = conn.execute(text("""
        SELECT COUNT(*) AS total, MIN(Rec_Id) AS first_id, COUNT(Rec_Score) AS scored
        FROM RECOMMENDATION WHERE Rec_Date = :day
    """), {"day": marker["date"]}).one()
    return row.total == row.scored == count and row.first_id == published["first_id"]


def append_batch(conn, rows, day):
    """Called only inside a locked publication transaction with a nonempty batch."""
    # All publishers take the same session lock before the first read in
    # this transaction. A locking SELECT would require extra MySQL privileges.
    first = int(conn.scalar(text("SELECT MAX(Rec_Id) FROM RECOMMENDATION")) or 0) + 1
    insert = text("""
        INSERT INTO RECOMMENDATION
            (Rec_Id, Rec_Date, Rec_Score, Rec_Reason, Profile_Id, Email, Content_Id)
        VALUES (:Rec_Id, :Rec_Date, :Rec_Score, :Rec_Reason, :Profile_Id, :Email, :Content_Id)
    """)
    for offset in range(0, len(rows), 1000):
        records = [
            dict(row, Rec_Id=first + i, Rec_Date=day.isoformat())
            for i, row in enumerate(rows[offset:offset + 1000], start=offset)
        ]
        conn.execute(insert, records)
    return {"date": day.isoformat(), "last_id": first + len(rows) - 1}
