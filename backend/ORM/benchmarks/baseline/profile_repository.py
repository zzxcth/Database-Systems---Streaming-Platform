from sqlalchemy import select

from ORM.database import SessionLocal
from ORM.models import Profile


def get_profiles(email=None):
    with SessionLocal() as session:

        stmt = select(Profile)

        if email is not None:
            stmt = stmt.where(Profile.Email == email)

        stmt = stmt.order_by(
            Profile.Email,
            Profile.Profile_Id
        )

        profiles = session.scalars(stmt).all()

        return [
            {
                "profile_id": profile.Profile_Id,
                "email": profile.Email,
                "profile_name": profile.Profile_Name,
                "language": profile.Language
            }
            for profile in profiles
        ]
