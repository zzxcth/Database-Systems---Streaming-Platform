"""Simulated viewing and explicit recommendation feedback. No video streaming."""
from contextlib import contextmanager
from datetime import datetime
from zoneinfo import ZoneInfo
from sqlalchemy import select, func, text
from ORM.database import SessionLocal
from ORM.models import Profile, Content, Movie, Episode, WatchHistory


def now():
    return datetime.now(ZoneInfo('America/New_York')).replace(tzinfo=None, microsecond=0)


def save_watch(engine, pid, email, cid, progress, season=None, episode=None):
    if type(cid) is not int or type(progress) is not int or not 1 <= progress <= 100:
        raise ValueError('Choose a title and progress between 1 and 100')
    if (season is None) != (episode is None) or (season is not None and (type(season) is not int or type(episode) is not int)):
        raise ValueError('Invalid episode')
    with SessionLocal(bind=engine) as db, db.begin():
        # Serialize watch ID allocation and updates for this composite profile.
        if db.scalar(select(Profile).where(Profile.Profile_Id == pid, Profile.Email == email).with_for_update()) is None:
            raise ValueError('Profile not found')
        if db.get(Content, cid) is None:
            raise ValueError('Content not found')
        if season is None:
            if db.get(Movie, cid) is None:
                raise ValueError('Select an episode for this series')
        elif db.get(Episode, (cid, season, episode)) is None:
            raise ValueError('Episode not found')
        row = db.scalar(select(WatchHistory).where(
            WatchHistory.Profile_Id == pid, WatchHistory.Email == email,
            WatchHistory.Content_Id == cid, WatchHistory.Season_Id == season,
            WatchHistory.Episode_Id == episode
        ).order_by(WatchHistory.Start_Time.desc(), WatchHistory.Watch_Id.desc()).limit(1))
        stamp = now()
        if row is None:
            next_id = (db.scalar(select(func.max(WatchHistory.Watch_Id)).where(
                WatchHistory.Profile_Id == pid, WatchHistory.Email == email)) or 0) + 1
            row = WatchHistory(Profile_Id=pid, Email=email, Watch_Id=next_id, Content_Id=cid,
                               Season_Id=season, Episode_Id=episode, Start_Time=stamp)
            db.add(row)
        # Preserve a valid interval even if historical data has a future start.
        if row.Start_Time is None or row.Start_Time > stamp:
            row.Start_Time = stamp
        row.End_Time = stamp
        row.Progress = progress
        row.Completed = progress == 100
        db.flush()
        return {'watch_id': row.Watch_Id, 'content_id': cid, 'season_id': season,
                'episode_id': episode, 'progress': progress, 'completed': row.Completed}


@contextmanager
def feedback_lock(engine):
    with engine.connect() as conn:
        try:
            acquired = conn.scalar(text('SELECT GET_LOCK(:name, 10)'), {'name': 'streaming_platform.intersection_id'})
        except Exception:
            conn.invalidate()
            raise
        if acquired != 1:
            conn.rollback()
            raise TimeoutError('Unable to acquire feedback lock')
        try:
            conn.commit()
            yield conn
        finally:
            if not conn.invalidated:
                try:
                    conn.rollback()
                    if conn.scalar(text('SELECT RELEASE_LOCK(:name)'), {'name': 'streaming_platform.intersection_id'}) != 1:
                        raise RuntimeError('Feedback lock lost')
                    conn.commit()
                except Exception:
                    conn.invalidate()


def save_feedback(engine, pid, email, rec_id, action):
    if type(rec_id) is not int or action not in ('Click', 'Dismiss', 'Watch'):
        raise ValueError('Invalid recommendation feedback')
    with feedback_lock(engine) as conn, conn.begin():
        owned = conn.execute(text('''SELECT Rec_Id FROM RECOMMENDATION
            WHERE Rec_Id=:rec AND Profile_Id=:pid AND Email=:email'''),
            {'rec': rec_id, 'pid': pid, 'email': email}).first()
        if owned is None:
            raise ValueError('Recommendation not found for this profile')
        latest = conn.execute(text('''SELECT Intersec_Type FROM RECOMMENDATION_INTERSECTION
            WHERE Rec_Id=:rec AND Intersec_Type <> 'Impression'
            ORDER BY Intersec_Date DESC, Intersec_Id DESC LIMIT 1'''), {'rec': rec_id}).scalar()
        # Repeated clicks and dismisses do not create duplicate events; do not undo dismissal by a click.
        if latest == action or (latest == 'Dismiss' and action == 'Click'):
            return {'action': latest, 'recommendation_id': rec_id}
        next_id = (conn.scalar(text('SELECT MAX(Intersec_Id) FROM RECOMMENDATION_INTERSECTION')) or 0) + 1
        conn.execute(text('''INSERT INTO RECOMMENDATION_INTERSECTION
            (Intersec_Id, Intersec_Date, Intersec_Type, Rec_Id) VALUES (:id,:stamp,:action,:rec)'''),
            {'id': next_id, 'stamp': now(), 'action': action, 'rec': rec_id})
        return {'action': action, 'recommendation_id': rec_id}


def dismissed_ids(engine, pid, email):
    with engine.connect() as conn:
        return set(conn.execute(text('''SELECT i.Rec_Id FROM RECOMMENDATION_INTERSECTION i
            JOIN RECOMMENDATION r ON r.Rec_Id=i.Rec_Id
            WHERE r.Profile_Id=:pid AND r.Email=:email AND i.Intersec_Type='Dismiss'
            AND NOT EXISTS (SELECT 1 FROM RECOMMENDATION_INTERSECTION j
                WHERE j.Rec_Id=i.Rec_Id AND j.Intersec_Type NOT IN ('Impression','Click')
                AND (j.Intersec_Date > i.Intersec_Date OR
                    (j.Intersec_Date=i.Intersec_Date AND j.Intersec_Id>i.Intersec_Id)))'''),
            {'pid': pid, 'email': email}).scalars())
