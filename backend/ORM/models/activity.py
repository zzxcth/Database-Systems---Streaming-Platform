from sqlalchemy import (
    Column,
    Integer,
    String,
    Date,
    DateTime,
    Numeric,
    Boolean,
    ForeignKey,
    ForeignKeyConstraint
)
from sqlalchemy.orm import relationship

from ..database import Base
from .account import Profile
from .content import Content, Episode


class Rating(Base):
    __tablename__ = "RATING"

    Rating_Id = Column(
        Integer,
        primary_key=True,
        autoincrement=False
    )

    Score = Column(Numeric(4, 2))
    Date = Column(Date)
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


class WatchHistory(Base):
    __tablename__ = "WATCH_HISTORY"

    Profile_Id = Column(
        Integer,
        primary_key=True,
        autoincrement=False
    )

    Email = Column(
        String(255),
        primary_key=True
    )

    Watch_Id = Column(
        Integer,
        primary_key=True,
        autoincrement=False
    )

    Start_Time = Column(DateTime)
    End_Time = Column(DateTime)
    Progress = Column(Numeric(5, 2))
    Completed = Column(Boolean)

    Content_Id = Column(
        Integer,
        ForeignKey("CONTENT.Content_Id")
    )

    Season_Id = Column(Integer)
    Episode_Id = Column(Integer)

    __table_args__ = (
        ForeignKeyConstraint(
            ["Profile_Id", "Email"],
            ["PROFILE.Profile_Id", "PROFILE.Email"]
        ),
        ForeignKeyConstraint(
            ["Content_Id", "Season_Id", "Episode_Id"],
            ["EPISODE.Content_Id", "EPISODE.Season_Id",
             "EPISODE.Episode_Id"]
        ),
    )

    profile = relationship("Profile")
    content = relationship("Content")

    episode = relationship(
        "Episode",
        viewonly=True
    )