from ._common import validate_limit
from sqlalchemy import select
from sqlalchemy.orm import joinedload, selectinload
from ..database import SessionLocal
from ..models import Content, Genre, TVSeries, Season

def get_titles(
    search=None,
    content_type=None,
    genre=None,
    limit=None
):
    if content_type not in (None, "movie", "series"):
        raise ValueError("Invalid content type")

    validate_limit(limit)

    with SessionLocal() as session:

        stmt = select(Content).options(
            joinedload(Content.movie),
            joinedload(Content.tv_series),
            selectinload(Content.genres)
        )

        if search:
            stmt = stmt.where(
                Content.Name.contains(
                    search,
                    autoescape=True
                )
            )

        if content_type == "movie":
            stmt = stmt.where(Content.movie.has())

        elif content_type == "series":
            stmt = stmt.where(Content.tv_series.has())

        if genre:
            stmt = stmt.where(
                Content.genres.any(Genre.Name == genre)
            )

        stmt = stmt.order_by(
            Content.Name,
            Content.Content_Id
        )

        if limit is not None:
            stmt = stmt.limit(limit)

        contents = session.scalars(stmt).all()

        return [
            {
                "content_id": c.Content_Id,
                "title": c.Name,
                "content_type": (
                    "movie" if c.movie is not None
                    else "series" if c.tv_series is not None
                    else None
                ),
                "release_date": (
                    c.Release_Date.isoformat()
                    if c.Release_Date else None
                ),
                "description": c.Description,
                "duration": c.movie.Duration if c.movie is not None else None,
                "age_rating": c.Age_Rating,
                "genres": [
                    g.Name for g in c.genres
                ]
            }
            for c in contents
        ]


def get_title(content_id):
    with SessionLocal() as session:

        stmt = (
            select(Content)
            .options(
                joinedload(Content.movie),

                joinedload(Content.tv_series)
                .selectinload(TVSeries.seasons)
                .selectinload(Season.episodes),

                selectinload(Content.genres),

                selectinload(Content.cast_members)
            )
            .where(Content.Content_Id == content_id)
        )

        content = session.scalars(stmt).one_or_none()

        if content is None:
            return None

        movie = content.movie
        series = content.tv_series

        result = {
            "content_id": content.Content_Id,
            "title": content.Name,
            "content_type": (
                "movie" if movie is not None
                else "series" if series is not None
                else None
            ),
            "release_date": (
                content.Release_Date.isoformat()
                if content.Release_Date else None
            ),
            "description": content.Description,
            "age_rating": content.Age_Rating,
            "genres": [g.Name for g in content.genres],
            "cast": [a.Name for a in content.cast_members],
            "duration": None,
            "series_status": None,
            "seasons": []
        }

        # Movie-specific information
        if movie is not None:
            result["duration"] = movie.Duration

        # TV series-specific information
        elif series is not None:
            result["series_status"] = series.Series_Status

            result["seasons"] = [
                {
                    "season_id": season.Season_Id,
                    "season_number": season.Season_Num,
                    "title": season.Title,
                    "release_date": (
                        season.Release_Date.isoformat()
                        if season.Release_Date else None
                    ),
                    "episodes": [
                        {
                            "episode_id": episode.Episode_Id,
                            "episode_number": episode.Episode_Num,
                            "title": episode.Title,
                            "description": episode.Description,
                            "duration": episode.Duration,
                            "release_date": (
                                episode.Release_Date.isoformat()
                                if episode.Release_Date else None
                            )
                        }
                        for episode in sorted(
                            season.episodes,
                            key=lambda e: (
                                e.Episode_Num or 0,
                                e.Episode_Id
                            )
                        )
                    ]
                }
                for season in sorted(
                    series.seasons,
                    key=lambda s: (
                        s.Season_Num or 0,
                        s.Season_Id
                    )
                )
            ]

        return result
