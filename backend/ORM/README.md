# ORM — Backend Integration Guide

## 1. Installation

Place the `ORM` folder inside the existing backend directory, alongside `app.py`, `database.py`, and `ML_Production/`. Use the existing Python environment.

```bash
python -m pip install -r ORM/requirements.txt
python -m pip check
```

## 2. Database Configuration

### Option A: Existing Backend Engine (Recommended)

Initialize once during backend startup:

```python
from ORM import configure_database
configure_database(backend_engine)
```

Here, `backend_engine` is the existing SQLAlchemy MySQL engine. All ORM functions use the configured engine.

### Option B: Independent Connection

Copy `ORM/.env.example` to `ORM/.env` and fill in:

```env
DB_HOST=
DB_PORT=3306
DB_USER=
DB_PASSWORD=
DB_NAME=
DB_SSL_CA=
DB_SSL_CERT=
DB_SSL_KEY=
```

```python
from ORM import configure_database
configure_database()
```

For SSL, provide the CA certificate and, if required, both the client certificate and private key. Use absolute certificate paths. Hostname verification must succeed. Do not share credentials or private keys. Use the existing database and schema; do not recreate the database.

## 3. Available Functions

```python
from ORM import (
    get_profiles, get_titles, get_title, save_rating,
    get_watch_history, get_ratings, get_statistics
)
```

### 3.1 Get Profiles

```python
profiles = get_profiles(email=None)
```

`email` is optional; omitting it returns all profiles. For regular users, pass the authenticated account email.

Returns a list of dictionaries: `profile_id`, `email`, `profile_name`, `language`.

### 3.2 Get Titles

```python
titles = get_titles(search=None, content_type=None, genre=None, limit=None)
```

| Parameter | Description |
|---|---|
| `search` | Optional title keyword. |
| `content_type` | `movie`, `series`, or `None`. |
| `genre` | Optional genre name. |
| `limit` | Optional positive integer result limit. |

Filters can be combined. Returns a list of dictionaries: `content_id`, `title`, `content_type`, `release_date`, `description`, `age_rating`, `genres`.

```python
titles = get_titles(content_type="movie", genre="Drama", limit=10)
```

### 3.3 Get Title Details

```python
title = get_title(content_id)
```

Returns the basic title fields from `get_titles()` plus `cast` (list of names), `duration` (movie duration), `series_status`, and `seasons` (list). Each season contains `season_id`, `season_number`, `title`, `release_date`, `episodes`. Each episode contains `episode_id`, `episode_number`, `title`, `description`, `duration`, `release_date`.

Nonapplicable scalar fields may be `None`. Returns `None` if the content does not exist.

### 3.4 Save Rating

```python
rating = save_rating(profile_id, email, content_id, score)
```

Pass the actual profile identifier and account email, content identifier, and a finite rating score between 1 and 5. Creates a new rating record, rather than updating an existing record. The rating ID is generated automatically. The rating date follows America/New_York, matching the recommendation pipeline.

Returns a dictionary: `rating_id`, `profile_id`, `email`, `content_id`, `score`, `date`.

Invalid scores, nonexistent profiles, or nonexistent content raise `ValueError`. Failure to acquire the database lock raises `TimeoutError`. Other rating writers must follow the same MySQL advisory locking protocol (`streaming_platform.rating_id`) to maintain consistent ID generation.

### 3.5 Get Watch History

```python
history = get_watch_history(profile_id, email, limit=None)
```

Pass the actual profile identifier and account email. `limit` is an optional positive integer. Returns a list ordered by most recent watch start time, with fields: `watch_id`, `profile_id`, `email`, `content_id`, `title`, `season_id`, `episode_id`, `episode_title`, `start_time`, `end_time`, `progress`, `completed`. Episode-related fields may be `None` for movies.

### 3.6 Get Ratings

```python
ratings = get_ratings(profile_id, email, limit=None)
```

Pass the actual profile identifier and account email. `limit` is an optional positive integer. Returns a list ordered by descending rating date and rating ID, with fields: `rating_id`, `profile_id`, `email`, `content_id`, `title`, `score`, `date`.

### 3.7 Get Platform Statistics

```python
statistics = get_statistics()
```

Returns a nested dictionary with the following structure:

```python
{
    "platform": {
        "total_accounts": ...,
        "total_profiles": ...,
        "total_titles": ...,
        "total_movies": ...,
        "total_series": ...
    },
    "user_activity": {
        "total_watch_records": ...,
        "completed_watches": ...,
        "completion_rate": ...,
        "total_ratings": ...,
        "average_rating": ...
    },
    "recommendation": {
        "total_recommendations": ...,
        "latest_recommendation_date": ...,
        "latest_batch_count": ...
    }
}
```

`completion_rate` is a percentage from 0 to 100. `latest_batch_count` counts records for the latest recommendation date through today in New York. The overall recommendation count includes all stored rows. Restrict this function to authorized administrators.

## 4. Integration Notes

- Initialize the ORM module before calling any repository function.
- ORM manages its own sessions and transactions.
- Repository functions return dictionaries, lists, or `None`, not SQLAlchemy model objects.
- Profile-specific functions require the composite key (`profile_id`, `email`). Resolve frontend hashed identifiers before calling these functions.
- Authentication, authorization, HTTP error handling, and API response formatting remain backend responsibilities.
- Only `save_rating()` writes data. The other six repository functions are read-only.
- Empty list queries return `[]`. Date and datetime values are ISO-formatted strings where applicable.
- The database account needs read access to mapped tables, insert access to `rating`, and support for MySQL advisory locks.

## 5. Quick Verification

From the backend directory:

```bash
python -c "import ORM; print(ORM.__all__)"
```

After obtaining the backend engine, verify read-only functions:

```python
from ORM import configure_database, get_titles, get_statistics
configure_database(backend_engine)
print(get_titles(limit=3))
print(get_statistics())
```

Confirm the expected records are returned without errors. Verify Cloud SQL connectivity and schema compatibility before deployment. Do not test `save_rating()` against production data unless an actual insertion is intended.

## 6. Tests and tools

From inside ORM, run the following command in your Python environment.

```bash
python -m pytest -q -p no:cacheprovider
```

The suite uses an isolated in-memory SQLite database with synthetic data and single-session lock stand-ins by default. It ignores the backend database configuration for its data. To exercise MySQL locks, set `ORM_TEST_MYSQL_URL` to a local `mysql+pymysql` URL pointing to a **new, empty** schema whose name starts with `orm_test_`. The suite creates tables and test data there and leaves the schema available for inspection. Use a fresh test schema for every run.

From the parent directory, use an environment with both projects' dependencies to run both test suites.

```bash
python -m pytest -q -p no:cacheprovider ORM/tests ML_Production
```

The following tools read the database specified by the ORM environment. Use a populated test database for the benchmarks. The export uses the selected schema. The output directories below keep generated files separate from bundled results. Benchmark output includes profile names and email addresses, so use synthetic data when sharing results.

```bash
python -m ORM.tests.validate_models
python -m ORM.export_schema --output-dir verification/schema
python -m ORM.benchmarks.run_baseline --output-dir verification/performance
python -m ORM.benchmarks.run_comparison --output-dir verification/performance
```

Use lowercase physical table names on case-sensitive servers. All rating writers must acquire the same named lock. If unlocking fails after commit, the repository discards the affected connection and logs the problem. A successful return means the rating was already committed.
