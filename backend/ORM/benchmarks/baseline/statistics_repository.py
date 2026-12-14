from ORM.repositories._common import business_date
from sqlalchemy import select, func

from ORM.database import SessionLocal
from ORM.models import (
    Account,
    Profile,
    Content,
    Movie,
    TVSeries,
    WatchHistory,
    Rating,
    Recommendation
)


def get_statistics():

    with SessionLocal() as session:

        # Platform statistics
        total_accounts = session.scalar(
            select(func.count()).select_from(Account)
        )

        total_profiles = session.scalar(
            select(func.count()).select_from(Profile)
        )

        total_titles = session.scalar(
            select(func.count()).select_from(Content)
        )

        total_movies = session.scalar(
            select(func.count()).select_from(Movie)
        )

        total_series = session.scalar(
            select(func.count()).select_from(TVSeries)
        )

        # User activity statistics
        total_watch_records = session.scalar(
            select(func.count()).select_from(WatchHistory)
        )

        completed_watches = session.scalar(
            select(func.count())
            .select_from(WatchHistory)
            .where(WatchHistory.Completed.is_(True))
        )

        completion_rate = (
            round(completed_watches / total_watch_records * 100, 2)
            if total_watch_records > 0 else 0
        )

        total_ratings = session.scalar(
            select(func.count()).select_from(Rating)
        )

        average_rating = session.scalar(
            select(func.avg(Rating.Score))
        )

        # Recommendation statistics
        total_recommendations = session.scalar(
            select(func.count()).select_from(Recommendation)
        )

        latest_date = session.scalar(
            select(func.max(Recommendation.Rec_Date))
            .where(Recommendation.Rec_Date <= business_date())
        )

        latest_batch_count = 0

        if latest_date is not None:
            latest_batch_count = session.scalar(
                select(func.count())
                .select_from(Recommendation)
                .where(Recommendation.Rec_Date == latest_date)
            )

        return {
            "platform": {
                "total_accounts": total_accounts,
                "total_profiles": total_profiles,
                "total_titles": total_titles,
                "total_movies": total_movies,
                "total_series": total_series
            },
            "user_activity": {
                "total_watch_records": total_watch_records,
                "completed_watches": completed_watches,
                "completion_rate": completion_rate,
                "total_ratings": total_ratings,
                "average_rating": (
                    round(float(average_rating), 2)
                    if average_rating is not None else None
                )
            },
            "recommendation": {
                "total_recommendations": total_recommendations,
                "latest_recommendation_date": (
                    latest_date.isoformat()
                    if latest_date else None
                ),
                "latest_batch_count": latest_batch_count
            }
        }
