from sqlalchemy import select, func, case

from ._common import business_date
from ..database import SessionLocal

from ..models import (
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

        # =====================================
        # 1. Platform Statistics
        # =====================================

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

        # =====================================
        # 2. Watch History Statistics
        # =====================================

        watch_stats = session.execute(
            select(
                func.count().label("total"),
                func.count(
                    case(
                        (WatchHistory.Completed.is_(True), 1)
                    )
                ).label("completed")
            ).select_from(WatchHistory)
        ).one()

        total_watch_records = watch_stats.total
        completed_watches = watch_stats.completed

        completion_rate = (
            round(
                completed_watches / total_watch_records * 100,
                2
            )
            if total_watch_records > 0
            else 0
        )

        # =====================================
        # 3. Rating Statistics
        # =====================================

        rating_stats = session.execute(
            select(
                func.count().label("total"),
                func.avg(Rating.Score).label("average")
            ).select_from(Rating)
        ).one()

        total_ratings = rating_stats.total
        average_rating = rating_stats.average

        # =====================================
        # 4. Recommendation Statistics
        # =====================================

        today = business_date()
        latest_date_query = (
            select(func.max(Recommendation.Rec_Date))
            .where(Recommendation.Rec_Date <= today)
            .scalar_subquery()
        )

        recommendation_stats = session.execute(
            select(
                func.count().label("total"),
                latest_date_query.label("latest_date"),
                func.count(
                    case(
                        (
                            Recommendation.Rec_Date
                            == latest_date_query,
                            1
                        )
                    )
                ).label("latest_batch_count")
            ).select_from(Recommendation)
        ).one()

        total_recommendations = recommendation_stats.total
        latest_date = recommendation_stats.latest_date
        latest_batch_count = (
            recommendation_stats.latest_batch_count
        )

        # =====================================
        # 5. Return Statistics
        # =====================================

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
                    if average_rating is not None
                    else None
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
