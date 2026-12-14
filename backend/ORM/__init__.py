from .database import configure_database

from .repositories import (
    get_profiles,
    get_titles,
    get_title,
    save_rating,
    get_watch_history,
    get_ratings,
    get_statistics
)

__all__ = [
    "configure_database",
    "get_profiles",
    "get_titles",
    "get_title",
    "save_rating",
    "get_watch_history",
    "get_ratings",
    "get_statistics"
]