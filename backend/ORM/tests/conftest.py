"""Run offline by default, or use an explicitly selected empty test schema."""
import os
from datetime import date, datetime

import pytest
from sqlalchemy import create_engine, event, inspect
from sqlalchemy.engine import make_url

from .. import database, models


def _test_engine():
    url = os.environ.get("ORM_TEST_MYSQL_URL")
    if url:
        target = make_url(url)
        if (target.drivername != "mysql+pymysql"
                or target.host not in {"127.0.0.1", "localhost", "::1"}
                or not (target.database or "").startswith("orm_test_")
                or target.query):
            raise ValueError("Use a local mysql+pymysql URL with a fresh orm_test_ schema")
        engine = create_engine(target, hide_parameters=True)
        if inspect(engine).get_table_names():
            engine.dispose()
            raise ValueError("The ORM test schema must be empty")
        return engine

    engine = create_engine("sqlite://")

    @event.listens_for(engine, "connect")
    def configure_sqlite(conn, _):
        conn.execute("PRAGMA foreign_keys=ON")
        # Single-session stand-ins. Use MySQL to verify actual lock behavior.
        conn.create_function("GET_LOCK", 2, lambda name, timeout: 1)
        conn.create_function("RELEASE_LOCK", 1, lambda name: 1)

    return engine


def _seed(engine):
    database.Base.metadata.create_all(engine)
    with engine.begin() as conn:
        conn.execute(models.Account.__table__.insert(), [{"Email": "a@test"}, {"Email": "b@test"}])
        conn.execute(models.Profile.__table__.insert(), [
            {"Profile_Id": 1, "Email": email, "Profile_Name": "Viewer"}
            for email in ("a@test", "b@test")
        ])
        conn.execute(models.Content.__table__.insert(), [
            {"Content_Id": i, "Name": f"Title {i}", "Release_Date": date(2020, 1, 1)}
            for i in range(1, 7)
        ])
        conn.execute(models.Movie.__table__.insert(), [
            {"Content_Id": i, "Duration": 90} for i in range(1, 6)
        ])
        conn.execute(models.TVSeries.__table__.insert().values(Content_Id=6))
        conn.execute(models.Season.__table__.insert().values(Content_Id=6, Season_Id=1, Season_Num=1))
        conn.execute(models.Episode.__table__.insert().values(
            Content_Id=6, Season_Id=1, Episode_Id=1, Episode_Num=1, Title="Pilot"))
        conn.execute(models.Genre.__table__.insert().values(Genre_Id=1, Name="Drama"))
        conn.execute(models.ClassifiedAs.__table__.insert().values(Genre_Id=1, Content_Id=1))
        conn.execute(models.WatchHistory.__table__.insert().values(
            Profile_Id=1, Email="a@test", Watch_Id=1, Content_Id=6, Season_Id=1,
            Episode_Id=1, Start_Time=datetime(2020, 1, 1), Completed=True, Progress=100))
        conn.execute(models.Rating.__table__.insert().values(
            Rating_Id=1, Profile_Id=1, Email="a@test", Content_Id=1, Score=4, Date=date(2020, 1, 1)))


@pytest.fixture(scope="session", autouse=True)
def isolated_database():
    engine = _test_engine()
    previous = database.SessionLocal.kw.get("bind")
    try:
        _seed(engine)
        with pytest.MonkeyPatch.context() as patch:
            patch.setattr(database, "engine", engine)
            database.SessionLocal.configure(bind=engine)
            yield engine
    finally:
        database.SessionLocal.configure(bind=previous)
        engine.dispose()
