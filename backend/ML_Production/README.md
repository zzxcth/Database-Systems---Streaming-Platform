# ML_Production — Backend Integration Guide

## 1. Installation

Place the `ML_Production` folder inside `backend/`, alongside the existing backend files. Keep the folder name unchanged. Use the backend's Python 3.12 (64-bit) environment. From `backend/`, run:

```sh
python -m pip install -r ML_Production/requirements.txt
python -m pip check
python -c "import ML_Production; print(ML_Production.__all__)"
```

Check dependency compatibility with the existing backend before deployment.

## 2. Database connection

**For backend calls:** pass the existing SQLAlchemy MySQL Engine as `engine=backend_engine` to the functions below. Initialize the backend configuration first. The ML module does not dispose of an injected engine.

**For standalone commands and the monitor:** copy `ML_Production/.env.example` to `ML_Production/.env` and fill in the same database settings used by the backend:

```dotenv
DB_HOST=
DB_PORT=3306
DB_USER=
DB_PASSWORD=
DB_NAME=
DB_SSL_CA=
DB_SSL_CERT=
DB_SSL_KEY=
```

Use absolute certificate paths. Leave SSL fields empty only for a local connection that does not require TLS. For SSL, the CA is required and the client certificate and key must be supplied together if used. Hostname verification is enabled; the Cloud SQL host must match the server certificate. Actual Cloud SQL connectivity must be verified in the deployment environment. Do not commit credentials or private keys.

Existing process environment variables take precedence over the module's `.env`. An optional `STREAMING_DB_URL` overrides the individual connection settings; use a `mysql+pymysql` URL. Optionally set `ML_STATE_DIR` to an absolute, persistent, writable directory shared by the backend and monitor. By default it is `.ml-state` inside the module.

The database account needs SELECT on `content`, `genre`, `classified_as`, `profile`, `watch_history`, `rating`, `recommendation` and `recommendation_intersection`. Use lowercase physical table names on case-sensitive servers. Publication also requires INSERT on `recommendation` and MySQL named-lock support on the writable primary. All publishers must acquire the same `streaming_platform_ml_publication` lock before reading the latest ID and hold it through commit. No UPDATE privilege is needed. Use the existing populated database; do not run `import_data.py` against it.

## 3. Backend functions

```python
from ML_Production import (
    get_recommendations,
    run_ml_pipeline,
    get_pipeline_status,
    check_data_changes,
)
```

In the examples, `backend_engine` is your existing SQLAlchemy Engine, and `profile_id` and `email` are the authenticated profile's actual composite key, resolved by the backend. Do not pass the frontend's hashed profile identifier directly.

### Retrieve recommendations

```python
rows = get_recommendations(profile_id, email, top_k=5, engine=backend_engine)
```

Returns a list of dictionaries, ordered by score, from the latest global published batch. Each dictionary contains `recommendation_id`, `content_id`, `title`, `score`, `reason`, and `recommendation_date` (YYYY-MM-DD). Returns `[]` if the profile has no rows in that batch. Rows with a missing recommendation score are filtered out before the limit is applied. This function does not train or publish. Preserve `recommendation_id` when recording feedback. Map fields to your existing frontend response format as needed.

### Check pipeline status

```python
status = get_pipeline_status(engine=backend_engine)
```

Returns `latest_sql_batch` (date and last_id, or None), `published_today`, `checkpoint_matches_sql`, and `publication` (metadata or None). A matching checkpoint requires a valid state file, matching batch date, ID range, row count and non-null scores. This checks structural completeness, not the contents of each field. Incomplete batches mark work pending. A batch already present today still reserves its publication day.

### Check for data changes

```python
changes = check_data_changes(top_k=5, engine=backend_engine)
```

Returns a dictionary including `action` (`retrain`, `refresh`, or `skip`), `catalog_changes`, `behavior_changes`, `has_changes`, and `published_today`. Does not publish recommendations.

### Run the pipeline

```python
# Preview without inserting recommendations
result = run_ml_pipeline(top_k=5, engine=backend_engine)

# Explicitly request publication (authorized admin/worker only)
result = run_ml_pipeline(top_k=5, publish_to_db=True, engine=backend_engine)
```

Returns a dictionary with `status` (`preview`, `success`, `skipped`, or `publication_deferred`) and additional action, reason, counts or publication metadata as applicable. `force=True` forces a preview and cannot be combined with publication. `top_k` must be an integer from 1 to 100 (default 5). The pipeline is synchronous; use a worker for long-running operations. Restrict publication to authorized administrators or the background worker.

## 4. Run and monitor

From `backend/`, after configuring the module's environment:

```sh
# Verify database access and preview a batch
python -m ML_Production.pipeline --force --top-k 5

# Publish one eligible batch (writes to the database)
python -m ML_Production.pipeline --publish --top-k 5

# Start automatic updates in a separate long-running process
python -m ML_Production.monitor --interval 60 --top-k 5 --publish
```

The monitor checks SQL every 60 seconds and publishes eligible changes. Publication is limited to one nonempty batch per New York calendar day; after encountering the daily limit, the monitor waits until the next New York midnight. Existing recommendations are retained. Stop the monitor with Ctrl+C. Omit `--publish` to run in preview mode without inserting recommendations. The monitor uses its own environment-configured connection, not the backend's injected engine.

Keep the state directory persistent and use the same `top_k` for the worker and pipeline calls. SQL is authoritative for the daily publication limit. Changes to external files must first be reflected in the relevant SQL inputs; the monitor does not watch cloud storage directly.

## 5. Quick verification

From inside `ML_Production/`:

```sh
python -m pytest -q -p no:cacheprovider
```

The automated tests use isolated fixtures. To run both projects from their common parent, install both sets of requirements into the same environment and run `python -m pytest -q -p no:cacheprovider ORM/tests ML_Production`. Then run the forced preview command above against the intended database and confirm `status: preview` before enabling publication. A successful local test does not establish Cloud SQL connectivity.

## 6. Incomplete SQL inputs

The pipeline keeps fingerprints of the raw SQL inputs so that later corrections are detected. A missing release date keeps a title out of recommendations. Missing descriptions contribute no text features, while genre information remains usable. The model skips incomplete activity records such as ratings with missing scores or watches with missing progress. Check the optional `input_warnings` mapping in the pipeline or change-check response for counts by field. Invalid non-null ratings, progress values and unknown action types still raise validation errors.

A malformed checkpoint is ignored. A missing or damaged checkpoint triggers a fresh check and preserves the one-batch-per-day rule. The monitor continues to use New York calendar days.
