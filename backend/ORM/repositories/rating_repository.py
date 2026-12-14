import logging
from contextlib import contextmanager
from decimal import Decimal, InvalidOperation

from sqlalchemy import select, func, text

from sqlalchemy.orm import joinedload

from ._common import business_date, validate_limit
from ..database import get_engine, SessionLocal
from ..models import Rating, Profile, Content


@contextmanager
def _rating_lock(connection):
    params = {"name": "streaming_platform.rating_id"}
    try:
        acquired = connection.scalar(text("SELECT GET_LOCK(:name, 10)"), params)
    except Exception:
        # The server may already have granted the session lock.
        connection.invalidate()
        raise
    if acquired != 1:
        raise TimeoutError("Unable to acquire rating lock")
    try:
        connection.commit()  # Session locks survive transaction boundaries.
        yield
    finally:
        if not connection.invalidated:
            try:
                if connection.scalar(text("SELECT RELEASE_LOCK(:name)"), params) != 1:
                    raise RuntimeError("Rating lock was lost")
                connection.commit()
            except Exception:
                # Discard this physical session. Do not hide the original error
                # or make callers retry a rating that already committed.
                connection.invalidate()
                logging.getLogger(__name__).exception(
                    "Discarded the MySQL connection after a rating unlock failure"
                )


def save_rating(profile_id, email, content_id, score):

    # Validate score
    try:
        score = Decimal(str(score))
    except (InvalidOperation, ValueError, TypeError):
        raise ValueError("Invalid rating score")

    if not score.is_finite() or not 1 <= score <= 5:
        raise ValueError("Rating must be between 1 and 5")

    score = score.quantize(Decimal("0.01"))

    with get_engine().connect() as connection, _rating_lock(connection):
        with SessionLocal(bind=connection) as session:

            with session.begin():

                # Validate profile
                profile = session.get(
                    Profile,
                    (profile_id, email)
                )

                if profile is None:
                    raise ValueError("Profile not found")

                # Validate content
                content = session.get(Content, content_id)

                if content is None:
                    raise ValueError("Content not found")

                # Generate next rating ID
                max_id = session.scalar(
                    select(func.max(Rating.Rating_Id))
                )

                next_id = (max_id or 0) + 1

                # Create ORM object
                rating = Rating(
                    Rating_Id=next_id,
                    Score=score,
                    Date=business_date(),
                    Profile_Id=profile_id,
                    Email=email,
                    Content_Id=content_id
                )

                session.add(rating)
                session.flush()

                result = {
                    "rating_id": rating.Rating_Id,
                    "profile_id": rating.Profile_Id,
                    "email": rating.Email,
                    "content_id": rating.Content_Id,
                    "score": float(rating.Score),
                    "date": rating.Date.isoformat()
                }

            return result


def get_ratings(profile_id, email, limit=None):

    validate_limit(limit)

    with SessionLocal() as session:

        stmt = (
            select(Rating).options(
                joinedload(Rating.content)
            ).where(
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
