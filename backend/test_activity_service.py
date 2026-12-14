"""Offline checks. No connection to Cloud SQL."""
import pytest
from sqlalchemy import create_engine, event, text
from ORM.database import Base
from ORM.models import Account, Profile, Content, Movie, TVSeries, Season, Episode, Recommendation, WatchHistory
from activity_service import save_watch, save_feedback, dismissed_ids

@pytest.fixture
def db():
    engine = create_engine('sqlite://')
    @event.listens_for(engine, 'connect')
    def configure(conn, _):
        conn.execute('PRAGMA foreign_keys=ON')
        conn.create_function('GET_LOCK', 2, lambda *_: 1)
        conn.create_function('RELEASE_LOCK', 1, lambda *_: 1)
    Base.metadata.create_all(engine)
    with engine.begin() as c:
        c.execute(Account.__table__.insert(), [{'Email':'a@test'}, {'Email':'b@test'}])
        c.execute(Profile.__table__.insert(), [{'Profile_Id':1,'Email':e} for e in ('a@test','b@test')])
        c.execute(Content.__table__.insert(), [{'Content_Id':1,'Name':'Film'}, {'Content_Id':2,'Name':'Series'}])
        c.execute(Movie.__table__.insert(), {'Content_Id':1})
        c.execute(TVSeries.__table__.insert(), {'Content_Id':2})
        c.execute(Season.__table__.insert(), {'Content_Id':2,'Season_Id':1})
        c.execute(Episode.__table__.insert(), {'Content_Id':2,'Season_Id':1,'Episode_Id':1})
        c.execute(Recommendation.__table__.insert(), {'Rec_Id':1,'Profile_Id':1,'Email':'a@test','Content_Id':1})
        c.exec_driver_sql('CREATE TABLE RECOMMENDATION_INTERSECTION (Intersec_Id INTEGER PRIMARY KEY, Intersec_Date DATETIME, Intersec_Type VARCHAR(50), Rec_Id INTEGER REFERENCES RECOMMENDATION(Rec_Id))')
    yield engine
    engine.dispose()

def test_watch_update(db):
    a = save_watch(db,1,'a@test',1,25)
    b = save_watch(db,1,'a@test',1,100)
    assert a['watch_id'] == b['watch_id'] and b['completed']
    with db.connect() as c:
        row = c.execute(WatchHistory.__table__.select()).one()
        assert row.End_Time >= row.Start_Time and row.Progress == 100

def test_episode_and_isolation(db):
    save_watch(db,1,'a@test',2,40,1,1)
    save_watch(db,1,'b@test',1,10)
    with pytest.raises(ValueError): save_watch(db,1,'a@test',2,50)
    with pytest.raises(ValueError): save_watch(db,1,'a@test',2,50,1,2)
    with pytest.raises(ValueError): save_watch(db,1,'a@test',1,101)
    with pytest.raises(ValueError): save_watch(db,2,'a@test',1,50)
    with db.connect() as c:
        assert len(c.execute(WatchHistory.__table__.select()).all()) == 2

def test_feedback(db):
    with pytest.raises(ValueError): save_feedback(db,1,'b@test',1,'Dismiss')
    with pytest.raises(ValueError): save_feedback(db,1,'a@test',1,'Invalid')
    save_feedback(db,1,'a@test',1,'Click')
    save_feedback(db,1,'a@test',1,'Click')
    save_feedback(db,1,'a@test',1,'Dismiss')
    assert dismissed_ids(db,1,'a@test') == {1}
    assert dismissed_ids(db,1,'b@test') == set()
    save_feedback(db,1,'a@test',1,'Watch')
    assert dismissed_ids(db,1,'a@test') == set()
    with db.connect() as c:
        assert c.scalar(text('SELECT COUNT(*) FROM RECOMMENDATION_INTERSECTION')) == 3
