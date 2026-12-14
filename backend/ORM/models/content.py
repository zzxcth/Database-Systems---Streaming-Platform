from sqlalchemy import (
    Column,
    Integer,
    String,
    Date,
    Text,
    ForeignKey,
    ForeignKeyConstraint
)
from sqlalchemy.orm import relationship

from ..database import Base


class Content(Base):
    __tablename__ = "CONTENT"

    Content_Id = Column(Integer, primary_key=True, autoincrement=False)
    Name = Column(String(255))
    Release_Date = Column(Date)
    Description = Column(Text)
    Age_Rating = Column(String(30))

    movie = relationship(
        "Movie",
        back_populates="content",
        uselist=False
    )

    tv_series = relationship(
        "TVSeries",
        back_populates="content",
        uselist=False
    )

    genres = relationship(
        "Genre",
        secondary="CLASSIFIED_AS",
        back_populates="contents",
        viewonly=True
    )

    cast_members = relationship(
        "Cast",
        secondary="FEATURES",
        back_populates="contents",
        viewonly=True
    )


class Movie(Base):
    __tablename__ = "MOVIE"

    Content_Id = Column(
        Integer,
        ForeignKey("CONTENT.Content_Id"),
        primary_key=True,
        autoincrement=False
    )

    Duration = Column(Integer)

    content = relationship(
        "Content",
        back_populates="movie"
    )


class TVSeries(Base):
    __tablename__ = "TV_SERIES"

    Content_Id = Column(
        Integer,
        ForeignKey("CONTENT.Content_Id"),
        primary_key=True,
        autoincrement=False
    )

    Series_Status = Column(String(50))

    content = relationship(
        "Content",
        back_populates="tv_series"
    )

    seasons = relationship(
        "Season",
        back_populates="tv_series"
    )


class Season(Base):
    __tablename__ = "SEASON"

    Content_Id = Column(
        Integer,
        ForeignKey("TV_SERIES.Content_Id"),
        primary_key=True,
        autoincrement=False
    )

    Season_Id = Column(Integer, primary_key=True, autoincrement=False)
    Release_Date = Column(Date)
    Title = Column(String(255))
    Season_Num = Column(Integer)

    tv_series = relationship(
        "TVSeries",
        back_populates="seasons"
    )

    episodes = relationship(
        "Episode",
        back_populates="season"
    )


class Episode(Base):
    __tablename__ = "EPISODE"

    Content_Id = Column(Integer, primary_key=True, autoincrement=False)
    Season_Id = Column(Integer, primary_key=True, autoincrement=False)
    Episode_Id = Column(Integer, primary_key=True, autoincrement=False)

    Description = Column(Text)
    Release_Date = Column(Date)
    Duration = Column(Integer)
    Title = Column(String(255))
    Episode_Num = Column(Integer)

    __table_args__ = (
        ForeignKeyConstraint(
            ["Content_Id", "Season_Id"],
            ["SEASON.Content_Id", "SEASON.Season_Id"]
        ),
    )

    season = relationship(
        "Season",
        back_populates="episodes"
    )


class Genre(Base):
    __tablename__ = "GENRE"

    Genre_Id = Column(Integer, primary_key=True, autoincrement=False)
    Name = Column(String(100))

    contents = relationship(
        "Content",
        secondary="CLASSIFIED_AS",
        back_populates="genres",
        viewonly=True
    )


class ClassifiedAs(Base):
    __tablename__ = "CLASSIFIED_AS"

    Genre_Id = Column(
        Integer,
        ForeignKey("GENRE.Genre_Id"),
        primary_key=True,
        autoincrement=False
    )

    Content_Id = Column(
        Integer,
        ForeignKey("CONTENT.Content_Id"),
        primary_key=True,
        autoincrement=False
    )


class Cast(Base):
    __tablename__ = "CAST"

    Cast_Id = Column(Integer, primary_key=True, autoincrement=False)
    Name = Column(String(255))

    contents = relationship(
        "Content",
        secondary="FEATURES",
        back_populates="cast_members",
        viewonly=True
    )


class Features(Base):
    __tablename__ = "FEATURES"

    Cast_Id = Column(
        Integer,
        ForeignKey("CAST.Cast_Id"),
        primary_key=True,
        autoincrement=False
    )

    Content_Id = Column(
        Integer,
        ForeignKey("CONTENT.Content_Id"),
        primary_key=True,
        autoincrement=False
    )