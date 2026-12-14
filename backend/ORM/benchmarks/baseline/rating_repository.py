from ORM.repositories._common import validate_limit
from sqlalchemy import select

from ORM.database import SessionLocal
from ORM.models import Rating
from ORM.repositories.rating_repository import save_rating


def get_ratings(profile_id, email, limit=None):

    validate_limit(limit)

    with SessionLocal() as session:

        stmt = (
            select(Rating)
            .where(
                Rating.Profile_Id == profile_id,
                Rating.Email == email
            )
            .order_by(
                Rating.Date.desc(),
                Rating.Rating_Id.desc()
            )
        )

        if limit is not None:
            stmt = stmt.limit(limit)

        ratings = session.scalars(stmt).all()

        return [
            {
                "rating_id": rating.Rating_Id,
                "profile_id": rating.Profile_Id,
                "email": rating.Email,
                "content_id": rating.Content_Id,
                "title": (
                    rating.content.Name
                    if rating.content else None
                ),
                "score": (
                    float(rating.Score)
                    if rating.Score is not None else None
                ),
                "date": (
                    rating.Date.isoformat()
                    if rating.Date else None
                )
            }
            for rating in ratings
        ]
