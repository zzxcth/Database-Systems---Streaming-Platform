from .baseline import (
    get_profiles,
    get_titles,
    get_title,
    get_ratings,
    get_watch_history,
    get_statistics
)


def build_scenarios():

    profiles = get_profiles()

    movies = get_titles(content_type="movie")
    series = get_titles(content_type="series")

    movie = movies[0]

    # Select the series with the most episodes
    series_details = [
        get_title(s["content_id"])
        for s in series
    ]

    selected_series = max(
        series_details,
        key=lambda s: sum(
            len(season["episodes"])
            for season in s["seasons"]
        )
    )

    # Select the profile with the most ratings
    rating_profile = max(
        profiles,
        key=lambda p: len(
            get_ratings(
                p["profile_id"],
                p["email"]
            )
        )
    )

    # Select the profile with the most watch records
    history_profile = max(
        profiles,
        key=lambda p: len(
            get_watch_history(
                p["profile_id"],
                p["email"]
            )
        )
    )

    return [
        {
            "scenario": "profiles",
            "function": get_profiles,
            "kwargs": {}
        },
        {
            "scenario": "all_titles",
            "function": get_titles,
            "kwargs": {}
        },
        {
            "scenario": "10_titles",
            "function": get_titles,
            "kwargs": {"limit": 10}
        },
        {
            "scenario": "movies",
            "function": get_titles,
            "kwargs": {"content_type": "movie"}
        },
        {
            "scenario": "tv_series",
            "function": get_titles,
            "kwargs": {"content_type": "series"}
        },
        {
            "scenario": "movie_details",
            "function": get_title,
            "kwargs": {
                "content_id": movie["content_id"]
            }
        },
        {
            "scenario": "series_details",
            "function": get_title,
            "kwargs": {
                "content_id": selected_series["content_id"]
            }
        },
        {
            "scenario": "rating_history",
            "function": get_ratings,
            "kwargs": {
                "profile_id": rating_profile["profile_id"],
                "email": rating_profile["email"]
            }
        },
        {
            "scenario": "watch_history",
            "function": get_watch_history,
            "kwargs": {
                "profile_id": history_profile["profile_id"],
                "email": history_profile["email"]
            }
        },
        {
            "scenario": "statistics",
            "function": get_statistics,
            "kwargs": {}
        }
    ]
