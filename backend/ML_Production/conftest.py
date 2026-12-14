"""Isolated SQL fixtures for the Part II recommendation tables."""
from datetime import datetime, timedelta

import pytest
from sqlalchemy import create_engine, event, text

from . import pipeline


@pytest.fixture
def clock(monkeypatch):
    current = [datetime(2026, 3, 7, 12, tzinfo=pipeline.TIMEZONE)]
    monkeypatch.setattr(pipeline, "now", lambda: current[0])

    def advance(**delta):
        current[0] += timedelta(**delta)
        return current[0]
    return advance


@pytest.fixture
def engine(tmp_path, clock):
    engine = create_engine(f"sqlite:///{tmp_path / 'part2.db'}")

    @event.listens_for(engine, "connect")
    def enable_keys(dbapi_conn, _):
        dbapi_conn.execute("PRAGMA foreign_keys=ON")

    schema = [
        "CREATE TABLE CONTENT (Content_Id INTEGER PRIMARY KEY, Name TEXT, Release_Date DATE, Description TEXT)",
        "CREATE TABLE GENRE (Genre_Id INTEGER PRIMARY KEY, Name TEXT)",
        """CREATE TABLE CLASSIFIED_AS (Genre_Id INTEGER REFERENCES GENRE, Content_Id INTEGER REFERENCES CONTENT,
                                       PRIMARY KEY (Genre_Id, Content_Id))""",
        "CREATE TABLE PROFILE (Profile_Id INTEGER, Email TEXT, PRIMARY KEY (Profile_Id, Email))",
        """CREATE TABLE WATCH_HISTORY (Profile_Id INTEGER, Email TEXT, Watch_Id INTEGER, Start_Time DATETIME,
               End_Time DATETIME, Progress DECIMAL(5,2), Completed BOOLEAN, Content_Id INTEGER REFERENCES CONTENT,
               PRIMARY KEY (Profile_Id, Email, Watch_Id), FOREIGN KEY (Profile_Id, Email) REFERENCES PROFILE)""",
        """CREATE TABLE RATING (Rating_Id INTEGER PRIMARY KEY, Score DECIMAL(4,2), `Date` DATE, Profile_Id INTEGER,
               Email TEXT, Content_Id INTEGER REFERENCES CONTENT, FOREIGN KEY (Profile_Id, Email) REFERENCES PROFILE)""",
        """CREATE TABLE RECOMMENDATION (Rec_Id INTEGER PRIMARY KEY, Rec_Date DATE, Rec_Score DECIMAL(8,4),
               Rec_Reason TEXT, Profile_Id INTEGER, Email TEXT, Content_Id INTEGER REFERENCES CONTENT,
               FOREIGN KEY (Profile_Id, Email) REFERENCES PROFILE)""",
        """CREATE TABLE RECOMMENDATION_INTERSECTION (Intersec_Id INTEGER PRIMARY KEY, Intersec_Date DATETIME,
               Intersec_Type TEXT, Rec_Id INTEGER REFERENCES RECOMMENDATION)""",
    ]
    with engine.begin() as conn:
        for sql in schema:
            conn.execute(text(sql))
        conn.exec_driver_sql("""INSERT INTO CONTENT VALUES
            (1,'Orbit','2020-01-01','space orbit'), (2,'Star','2020-01-01','space orbit'),
            (3,'Sea','2020-01-01','ocean fish'), (4,'Reef','2020-01-01','ocean fish'),
            (5,'Coast','2020-01-01','space orbit'), (6,'Future','2030-01-01','space orbit')""")
        conn.exec_driver_sql("INSERT INTO GENRE VALUES (1,'Sci-Fi'),(2,'Drama')")
        conn.exec_driver_sql("INSERT INTO CLASSIFIED_AS VALUES (1,1),(1,2),(2,3),(2,4),(2,5),(1,6)")
        conn.exec_driver_sql("INSERT INTO PROFILE VALUES (1,'a@test'),(1,'b@test')")
        conn.exec_driver_sql("""INSERT INTO WATCH_HISTORY VALUES
            (1,'a@test',1,'2026-03-07 09:00:00','2026-03-07 10:00:00',100,1,1)""")
        conn.exec_driver_sql("INSERT INTO RECOMMENDATION VALUES (42,'2026-03-01',0.1,'seed',1,'a@test',3)")
        conn.exec_driver_sql("""INSERT INTO RECOMMENDATION_INTERSECTION VALUES
            (1,'2026-03-07 11:00:00','Impression',42)""")
    try:
        yield engine
    finally:
        engine.dispose()


@pytest.fixture
def run(engine, tmp_path):
    def execute(publish=True, **kwargs):
        return pipeline.run_pipeline(engine=engine, state_dir=tmp_path / "state", publish_to_db=publish, **kwargs)
    return execute
