from sqlalchemy import (
    Column,
    Integer,
    String,
    Date,
    Numeric,
    Text,
    ForeignKey,
    ForeignKeyConstraint
)
from sqlalchemy.orm import relationship

from ..database import Base
from .account import Profile
from .content import Content


class Recommendation(Base):
    __tablename__ = "RECOMMENDATION"

    Rec_Id = Column(
        Integer,
        primary_key=True,
        autoincrement=False
    )

    Rec_Date = Column(Date)
    Rec_Score = Column(Numeric(8, 4))
    Rec_Reason = Column(Text)

    Profile_Id = Column(Integer)
    Email = Column(String(255))

    Content_Id = Column(
        Integer,
        ForeignKey("CONTENT.Content_Id")
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["Profile_Id", "Email"],
            ["PROFILE.Profile_Id", "PROFILE.Email"]
        ),
    )

    profile = relationship("Profile")
    content = relationship("Content")