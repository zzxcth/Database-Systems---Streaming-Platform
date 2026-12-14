from ._common import validate_limit
from sqlalchemy import select

from ..database import SessionLocal
from ..models import WatchHistory
from sqlalchemy.orm import joinedload

def get_watch_history(profile_id, email, limit=None):

    validate_limit(limit)

    with SessionLocal() as session:

        stmt = (
            select(WatchHistory).options(
                joinedload(WatchHistory.content),
                joinedload(WatchHistory.episode)
            ).where(
                WatchHistory.Profile_Id == profile_id,
                WatchHistory.Email == email
            )
            .order_by(
                WatchHistory.Start_Time.desc(),
                WatchHistory.Watch_Id.desc()
            )
        )

        if limit is not None:
            stmt = stmt.limit(limit)

        histories = session.scalars(stmt).all()

        return [
            {
                "watch_id": history.Watch_Id,
                "profile_id": history.Profile_Id,
                "email": history.Email,
                "content_id": history.Content_Id,
                "title": (
                    history.content.Name
                    if history.content else None
                ),
                "season_id": history.Season_Id,
                "episode_id": history.Episode_Id,
                "episode_title": (
                    history.episode.Title
                    if history.episode else None
                ),
                "start_time": (
                    history.Start_Time.isoformat()
                    if history.Start_Time else None
                ),
                "end_time": (
                    history.End_Time.isoformat()
                    if history.End_Time else None
                ),
                "progress": (
                    float(history.Progress)
                    if history.Progress is not None else None
                ),
                "completed": (
                    bool(history.Completed)
                    if history.Completed is not None else None
                )
            }
            for history in histories
        ]
