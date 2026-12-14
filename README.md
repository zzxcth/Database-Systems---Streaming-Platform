# Streamly — Streaming Platform & Recommendation System

**NYU Database Systems | CS-GA 2433 | Final Project**

Streamly is a database-driven streaming platform prototype that integrates a React web application, a Flask REST API, SQLAlchemy ORM, a cloud-hosted MySQL database, and a content-based recommendation pipeline. It demonstrates how structured catalog data, unstructured text descriptions, and user activity can support personalized recommendations and administrative decision-making.

The application simulates viewing activity; it does not host or stream actual video files.

## 1. Features

### General users

- Register, sign in, and sign out securely using account credentials.
- Create and switch between profiles within an account. The selected profile is restored when a page is refreshed while the login session remains valid.
- Browse the movie and TV series catalog, search titles, and filter by genre.
- View title metadata, descriptions, posters, and movie duration when available.
- View a featured recommendation and personalized recommendations from the latest published ML batch.
- Save ratings from 1 to 5 stars and view the latest rating for each title in My Activity.
- Simulate viewing: start watching, save progress, and mark content as watched. TV series require a valid season and episode.
- View viewing history and completion status in My Activity.
- Provide recommendation feedback through clicks, completed viewing, and the **Not interested** button on Movie Details for an active recommendation. Dismissed recommendations are hidden from the displayed batch.

### Administrators

- Access a separate role-protected dashboard.
- Monitor account, profile, content, viewing, rating, and recommendation statistics.
- Inspect all-time catalog coverage, the latest recommendation batch, and ML checkpoint status.
- Check for changes in catalog and user behavior data.
- Preview recommendation generation without publishing to MySQL.
- Run and publish an eligible recommendation batch after confirmation.
- Optionally run an independent automatic monitoring process.

## 2. Technology Stack

| Layer            | Technologies                                                    |
| ---------------- | --------------------------------------------------------------- |
| Frontend         | React, Vite, React Router, Axios, JavaScript, CSS, Lucide React |
| Backend          | Python 3.12, Flask, REST APIs, JSON                             |
| Data access      | SQLAlchemy 2.x ORM and parameterized SQL, PyMySQL               |
| Database         | MySQL on Google Cloud SQL, TLS connection                       |
| Machine learning | NumPy, SciPy, scikit-learn, TF-IDF, content similarity          |
| Authentication   | Flask signed sessions, Werkzeug PBKDF2-SHA256 password hashing  |
| Testing          | pytest, isolated SQLite fixtures, ESLint, Vite production build |
| Version control  | Git and GitHub                                                  |

## 3. System Architecture

```mermaid
flowchart TD
    U[General User] --> R[React / Vite Frontend]
    A[Administrator] --> R
    R -->|REST / JSON via Axios| F[Flask API]
    F --> AUTH[Authentication and Profile Ownership]
    F --> AD[Response Adapter]
    AD --> ORM[SQLAlchemy ORM Repositories]
    F --> ACT[Viewing and Feedback Service]
    F --> ML[ML Production Pipeline]
    MON[Optional Automatic Monitor] --> ML
    AUTH --> E[Shared SQLAlchemy Engine]
    ORM --> E
    ACT --> E
    ML --> E
    E -->|PyMySQL / TLS| DB[(Google Cloud SQL / MySQL)]
    ML <--> STATE[Local ML State and Feature Checkpoint]
    R --> P[Local Poster Assets]
```

The frontend never connects directly to MySQL. Flask validates authentication, role, and profile ownership before invoking the relevant data-access or ML module. The application, ORM, and integrated ML monitor share the database configuration in `backend/database.py`. The response adapter maintains a consistent frontend data contract while preserving the ORM and ML modules' own interfaces.

## 4. Repository Structure

```text
Database-Systems---Streaming-Platform/
├── backend/
│   ├── app.py                     # Flask application and session configuration
│   ├── routes.py                  # REST API endpoints
│   ├── auth.py                    # Account authentication and profile ownership
│   ├── database.py                # Shared Cloud SQL engine
│   ├── response_adapter.py        # Frontend-compatible response mapping
│   ├── activity_service.py        # Viewing and recommendation feedback writes
│   ├── ml_service.py              # Application-level pipeline adapter and lock
│   ├── temp_repository.py         # Retained profile/coverage helpers
│   ├── run_monitor.py             # Optional automatic ML monitoring entry point
│   ├── requirements.txt           # Combined Python dependencies
│   ├── test_activity_service.py
│   ├── test_response_adapter.py
│   ├── ORM/
│   │   ├── database.py
│   │   ├── models/                # SQLAlchemy mapped entities
│   │   ├── repositories/          # Catalog, ratings, history, statistics
│   │   ├── benchmarks/            # Baseline and optimized query comparisons
│   │   ├── tests/
│   │   └── README.md
│   └── ML_Production/
│       ├── database.py            # ML SQL queries and publication
│       ├── models.py              # Feature extraction and ranking
│       ├── change_detector.py     # SQL fingerprints and checkpoint logic
│       ├── pipeline.py            # Retraining, refresh, preview and publication
│       ├── ml_service.py          # Public ML functions
│       ├── monitor.py             # Periodic change detection
│       ├── test_*.py
│       └── README.md
├── frontend/
│   ├── public/images/posters/     # Poster images named by Content_Id
│   ├── src/
│   │   ├── components/            # Movie cards, posters, navbar, watch controls
│   │   ├── context/               # Authentication and active profile state
│   │   ├── pages/                 # User and administrator pages
│   │   ├── services/api.js        # REST API client
│   │   ├── styles/                # Dark blue theme and responsive layout
│   │   └── App.jsx                # Routing and access guards
│   ├── package.json
│   ├── package-lock.json
│   └── vite.config.js
├── .gitignore
└── README.md
```

The tree focuses on the integrated application; other project documentation and development assets may also be present. Local `.env`, certificates, virtual environments and generated ML state are not repository files.

## 5. Installation and Configuration

### Prerequisites

- Python 3.12 (3.12.7 was used during local integration).
- A Node.js version compatible with the installed Vite version, and npm.
- Git and access to the project repository.
- Authorized access to the existing populated Cloud SQL MySQL database, including network access and required TLS certificates.

Clone the team's repository using its GitHub clone URL, then open the repository root. The application assumes the existing Part II/III schema and data. Do not run the ML import utility or recreate tables against the shared database.

### Backend environment

From the repository root:

```bash
cd backend
python3.12 -m venv .venv312
source .venv312/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m pip check
```

On Windows PowerShell, use `py -3.12 -m venv .venv312` and `.\.venv312\Scripts\Activate.ps1`. If an existing `.venv312` is already configured, activate it instead of recreating it. The older `.venv` may not contain ML dependencies.

Create `backend/.env` locally using the following template:

```dotenv
DB_HOST=<cloud-sql-host>
DB_PORT=3306
DB_USER=<database-user>
DB_PASSWORD=<database-password>
DB_NAME=streaming_platform
DB_SSL_CA=<absolute-path-to-server-ca-certificate>
DB_SSL_CERT=<absolute-path-to-client-certificate-if-required>
DB_SSL_KEY=<absolute-path-to-client-private-key-if-required>
SESSION_SECRET=<random-secret-at-least-32-characters>
# ML_STATE_DIR=<optional-absolute-persistent-writable-directory>
```

Remove the optional client certificate/key entries if they are not required; if mutual TLS is required, supply both. Generate a local session secret with:

```bash
python -c "import secrets; print(secrets.token_hex(32))"
```

Use the output only in your local `.env`. Never commit credentials, certificates, private keys, service account credentials, or actual session secrets.

The integrated backend uses TLS with CA verification configured; hostname checking is currently disabled in the shared engine. This is a development configuration, not a production security baseline.

### Database compatibility

The integrated code targets the existing uppercase physical table names (e.g., `CONTENT`, `PROFILE`, `RATING`, `RECOMMENDATION`). The ORM mappings and ML SQL queries were adjusted for case-sensitive MySQL. Keep table names consistent with the actual schema rather than renaming existing tables.

The `ACCOUNT` table must include the role field used by authentication. If it is absent, coordinate this one-time schema change with the database owner:

```sql
ALTER TABLE ACCOUNT
ADD COLUMN Role ENUM('user', 'admin') NOT NULL DEFAULT 'user';
```

Do not run this statement if the column already exists. The activity and feedback integrations use the existing tables and require no additional schema changes in the supplied database design.

Verify the database connection from `backend/`:

```bash
python database.py
```

### Frontend environment

In another terminal, from the repository root:

```bash
cd frontend
npm ci
```

Use `npm install` only if the lockfile is unavailable or intentionally being updated. Poster files should be placed in `frontend/public/images/posters/`, using the actual content ID (for example, `15.jpg`). The poster component provides a placeholder when an image cannot be loaded.

## 6. Running the Application

**Terminal 1 — Backend**

```bash
cd backend
source .venv312/bin/activate
python app.py
```

Flask listens at `http://127.0.0.1:5001`.

**Terminal 2 — Frontend**

```bash
cd frontend
npm run dev
```

Open **http://localhost:5173**. Vite proxies `/api` requests to Flask on port 5001. The development origin policy expects port 5173; changing the port requires updating the corresponding backend configuration.

**Terminal 3 — Optional automatic ML monitor**

```bash
cd backend
source .venv312/bin/activate
python run_monitor.py --interval 60
```

This runs in preview mode. Add `--publish` only after coordinating real writes with the team:

```bash
python run_monitor.py --interval 60 --publish
```

Stop each process with `Ctrl+C`. Use the same persistent ML state directory for the backend and monitor. Avoid running the publishing monitor during a controlled manual demonstration.

## 7. User Guide

### Account and profile

1. Register with a valid email and a password of 12–128 characters, then sign in.
2. Create or select a profile. New accounts default to the `user` role.
3. Browse the application. Reloading a page restores the selected profile from the authenticated session when it is still valid.
4. Use **Switch** to choose a different profile, or **Sign out** to clear the session.

### Viewing, ratings and feedback

1. Open a title from Home or Browse.
2. For TV series, select an available season and episode.
3. Choose **Start watching**, save a progress value between 1 and 100, or select **Mark as watched**.
4. Save a rating from 1 to 5 stars.
5. Visit **My Activity** to see viewing history and the latest ratings.
6. For a currently recommended title, use **Not interested** on Movie Details to dismiss it. The application returns to Home and hides that recommendation from the displayed batch.

Viewing is simulated. Starting creates a 1% progress record; marking as watched sets progress to 100% and completion to true. Later saves update the latest matching profile/title/episode record. Rating saves append historical records, while the UI and ML model use the latest rating per title.

### Administrator access

Register a separate test account, then ask an authorized database administrator to assign its role in MySQL:

```sql
UPDATE ACCOUNT
SET Role = 'admin'
WHERE Email = 'admin@example.com';
COMMIT;
```

Replace the example email with the designated account. Sign out and sign in again; administrator accounts are routed to `/admin`. Registration does not grant admin privileges. To revoke the role, update it to `user` using the same account-specific condition.

## 8. Database Design and Data Access

The application extends the existing relational schema rather than duplicating it. Key entities include:

| Domain                     | Tables                                                                                                                    | Purpose                                                                |
| -------------------------- | ------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------- |
| Account management         | `ACCOUNT`, `PROFILE`                                                                                                      | Credentials, roles, profile identities                                 |
| Catalog                    | `CONTENT`, `MOVIE`, `TV_SERIES`, `SEASON`, `EPISODE`                                                                      | Titles, metadata, episode hierarchy                                    |
| Classification             | `GENRE`, `CLASSIFIED_AS`, `CAST`, `FEATURES`                                                                              | Genre and cast relationships                                           |
| User activity              | `RATING`, `WATCH_HISTORY`                                                                                                 | Ratings, viewing progress and completion                               |
| Recommendation             | `RECOMMENDATION`, `RECOMMENDATION_INTERSECTION`                                                                           | Published scores, reasons, user feedback                               |
| Existing supporting schema | `PLAN`, `SUBSCRIPTION`, `PAYMENT`, `CONTENT_ASSET`, `CONTENT_EXTERNAL_ID`, `CONTENT_INSIGHT`, `REVIEW` and related tables | Prior project data domains; not all are exposed in the web application |

A profile is uniquely identified by the composite key `(Profile_Id, Email)`. The backend resolves the frontend's opaque profile identifier to this key and verifies ownership before accessing profile-specific data.

### ORM and transaction design

The ORM module maps existing relational entities and provides repository functions for catalog retrieval, title details, ratings, watch history, and statistics. Authentication/profile operations and certain feedback/coverage queries use parameterized SQL where appropriate. The viewing service uses ORM transactions and row locking to serialize watch record updates per profile. Rating and feedback ID allocation use MySQL named locks; the ML publisher uses its own publication lock.

The catalog repository uses joined loading for movie/series subtype data and select-in loading for genre relationships to reduce repeated queries. The recommendation endpoint retrieves the current batch and merges catalog metadata by content ID. The ORM benchmark tools compare baseline and optimized queries; see [ORM documentation](backend/ORM/README.md). Benchmark results should be reported with their actual environment and measurements, not assumed performance gains.

## 9. Recommendation System

### Model design

Streamly uses a hybrid content-based ranking method combining text and genre features with behavioral signals and historical popularity.

| Component               | Method                                                                        |
| ----------------------- | ----------------------------------------------------------------------------- |
| Text features           | TF-IDF on content descriptions (55% feature weight)                           |
| Genre features          | Encoded genre information (45% feature weight)                                |
| Viewing signal          | Progress and completion, weighted as `0.75 × progress/100 + 0.25 × completed` |
| Rating signal           | Latest 1–5 rating, weighted as `1.5 × (rating − 3)/2`                         |
| Recommendation feedback | Click `+0.5`, Watch `+1.0`, Dismiss `−1.0`; Impression `0`                    |
| Personalized score      | 85% normalized content similarity + 15% historical watch popularity           |
| Cold start              | Historical watch popularity with deterministic tie-breaking                   |
| Output                  | Up to five eligible recommendations per profile                               |

Previously watched/rated content and content with Watch or Dismiss feedback are excluded from candidate ranking; only released titles are considered. If no usable preference vector exists, the model falls back to popularity. Scores are ranking values, not calibrated probabilities of user satisfaction.

### ML lifecycle

```mermaid
flowchart LR
    A[Catalog and User Activity] --> B[SQL Fingerprints]
    B --> C{Required Action}
    C -->|retrain| D[Fit Text and Genre Features]
    C -->|refresh| E[Reuse Features]
    C -->|skip| S[No Update]
    D --> F[Rank Eligible Titles]
    E --> F
    F --> G{Publication Requested?}
    G -->|No| H[Preview Result]
    G -->|Yes and Eligible| I[Append Recommendation Batch]
    I --> J[User Home Page]
    J --> K[Viewing Ratings Feedback]
    K --> A
```

- **Retrain:** catalog or feature changes require rebuilding the feature representation.
- **Refresh:** behavioral changes require reranking using existing compatible features.
- **Skip:** no update is needed.
- **Preview:** computes a result without publishing recommendation rows to MySQL.
- **Publish:** writes an eligible batch while retaining historical recommendation rows.

Publication is limited to one nonempty batch per New York calendar day. The homepage retrieves the latest global published batch for the selected profile. A new profile may have no displayed recommendations until it is included in a published batch; preview alone does not update Home. Dismissing an item may reduce the number of displayed recommendations below five. The system is batch-based, not real-time.

### Administrator dashboard metrics

The dashboard reports platform counts, watch records and completed watches, completion rate, rating count and average rating, total stored recommendations, latest batch size, and all-time catalog coverage. Coverage is the proportion of distinct recommended content across stored recommendation history relative to the catalog, not a latest-batch or accuracy metric.

The dashboard also exposes the latest SQL batch date, daily publication eligibility and checkpoint consistency. **Check changes** inspects inputs; **Preview pipeline** performs a forced preview; **Run & publish** requires confirmation and allows an eligible database write. Refresh status before retrying a timed-out publication because the backend may still have completed the operation.

For module-level details, see [ML Production documentation](backend/ML_Production/README.md). For the integrated application, use the shared engine and `run_monitor.py` instead of configuring a second database connection.

## 10. REST API Reference

All endpoints are prefixed with `/api`. Protected endpoints require the corresponding signed session. The `profile_id` sent by the frontend is the opaque profile identifier, not the raw numeric `Profile_Id`.

| Method | Endpoint                       | Access          | Purpose                            |
| ------ | ------------------------------ | --------------- | ---------------------------------- |
| GET    | `/health`                      | Public          | Application health                 |
| POST   | `/auth/register`               | Public          | Register a user account            |
| POST   | `/auth/login`                  | Public          | Establish session                  |
| POST   | `/auth/logout`                 | Session cleanup | Sign out                           |
| GET    | `/auth/me`                     | Authenticated   | Account and active profile         |
| GET    | `/profiles`                    | User            | List owned profiles                |
| POST   | `/profiles`                    | User            | Create profile                     |
| POST   | `/profiles/active`             | User            | Select or clear active profile     |
| GET    | `/titles`                      | User            | Retrieve catalog                   |
| GET    | `/titles/:title_id`            | User            | Retrieve title details             |
| GET    | `/recommendations/:profile_id` | User            | Latest eligible recommendations    |
| GET    | `/ratings/:profile_id`         | User            | Latest ratings by title            |
| POST   | `/ratings`                     | User            | Save a rating                      |
| GET    | `/watch-history/:profile_id`   | User            | Retrieve viewing history           |
| POST   | `/watch-history`               | User            | Save viewing progress              |
| POST   | `/recommendation-feedback`     | User            | Record recommendation interaction  |
| GET    | `/database-status`             | Admin           | Verify database connectivity       |
| GET    | `/statistics`                  | Admin           | Platform statistics                |
| GET    | `/pipeline/status`             | Admin           | ML batch/checkpoint status         |
| GET    | `/pipeline/changes`            | Admin           | Check input changes                |
| POST   | `/pipeline/run`                | Admin           | Preview or publish recommendations |

Example JSON request bodies (illustrative identifiers only):

```json
{ "profile_id": "opaque-profile-id", "title_id": 15, "rating": 5 }
```

```json
{
  "profile_id": "opaque-profile-id",
  "title_id": 15,
  "progress": 100,
  "season_id": null,
  "episode_id": null
}
```

```json
{
  "profile_id": "opaque-profile-id",
  "recommendation_id": 90,
  "action": "Dismiss"
}
```

```json
{ "publish": false }
```

The last example previews the ML pipeline. Sending `true` requests real publication. Browser write requests must originate from the configured development frontend.

## 11. Testing and Verification

### Automated backend tests

From `backend/`, activate `.venv312` and run:

```bash
unset ORM_TEST_MYSQL_URL
python -m pytest -q -p no:cacheprovider \
  ORM/tests ML_Production test_response_adapter.py test_activity_service.py
```

The default ORM and ML tests use isolated SQLite fixtures. Do not point `ORM_TEST_MYSQL_URL` at the shared application database. The optional MySQL ORM test mode requires a fresh, empty dedicated test schema, as documented in the ORM guide.

The watch/profile integration package reported **136 passing offline tests** and three SQLite datetime-adapter deprecation warnings in its preparation environment. This is a recorded result, not a claim that the current checkout or live MySQL integration has been retested.

### Frontend checks

From `frontend/`:

```bash
npm run lint
npm run build
```

### Read-only Cloud SQL and ML verification

From `backend/`:

```bash
python - <<'PY'
from database import engine
from ORM import configure_database, get_titles
from ML_Production import get_pipeline_status, check_data_changes, run_ml_pipeline

configure_database(engine)
print(get_titles(limit=3))
print(get_pipeline_status(engine=engine))
print(check_data_changes(top_k=5, engine=engine))
print(run_ml_pipeline(top_k=5, publish_to_db=False, force=True, engine=engine))
PY
```

During local integration, the ORM catalog read, ML status query, change detection and forced preview succeeded against Cloud SQL. The preview fitted features and generated **90 recommendations for 18 profiles** without publishing them. These counts are from that particular run and may change with the dataset.

### Manual end-to-end checklist

- [ ] Register a test user and create/select a profile.
- [ ] Reload Home, Browse, Movie Details and My Activity; verify profile restoration.
- [ ] Verify Switch and Sign out clear the appropriate selection/session.
- [ ] Browse titles and verify poster and metadata display.
- [ ] Save a rating and confirm it appears in My Activity.
- [ ] Save partial viewing progress, reload, and mark a title as watched.
- [ ] Select a valid TV episode and verify its viewing record.
- [ ] Verify recommendation clicks and dismissals using a profile with published recommendations.
- [ ] Verify ordinary users cannot access admin APIs or another account's profiles.
- [ ] Sign in as admin, check statistics and preview the pipeline.
- [ ] With team approval, publish an eligible batch and verify it appears on Home.
- [ ] Optionally verify the automatic monitor in preview mode.

Use designated test accounts for all writes to the shared database. Live MySQL locking, publication, browser behavior and the final local build must be verified in the deployment environment.

## 12. Security and Governance

- Passwords for newly registered users are stored as PBKDF2-SHA256 hashes (600,000 iterations), not plaintext.
- Flask uses signed, HttpOnly, SameSite=Lax session cookies with an eight-hour configured lifetime. The server validates account roles and profile ownership.
- State-changing API requests enforce a development origin allowlist; API responses use `Cache-Control: no-store`.
- Database credentials are loaded from environment variables. The application uses a shared TLS-configured connection and transactional writes.
- Historical ratings and recommendation batches are retained for analysis; local ML artifacts are separate from authoritative SQL data.
- The local HTTP cookie is not Secure and database hostname verification is disabled in the shared engine. A production deployment would require HTTPS, secure cookies, verified hostnames, appropriate secret management, least-privilege database access, and additional security review.
- Keep `.env`, certificates, private keys, service account JSON, virtual environments, dependency directories, and ML state out of Git. Review benchmark exports for account emails or profile names before sharing them. Use only poster assets that the team is authorized to distribute.

## 13. Troubleshooting

| Issue                                          | Resolution                                                                                                                       |
| ---------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------- |
| `ModuleNotFoundError: No module named 'numpy'` | Activate `backend/.venv312`, verify Python 3.12 and install combined requirements.                                               |
| MySQL error 1146 for a lowercase table         | Confirm `SHOW TABLES` and `@@lower_case_table_names`; use the integrated uppercase mappings/queries.                             |
| Database authentication/TLS error              | Check authorized network access, environment variables and certificate paths. Never share private credentials in logs.           |
| API request rejected due to origin             | Use `http://localhost:5173` or the configured equivalent; ensure Flask is running on port 5001.                                  |
| Posters not displayed                          | Verify actual `Content_Id`, file extension, and `frontend/public/images/posters/` path.                                          |
| No personalized recommendations                | Confirm the profile belongs to the latest published batch and has not dismissed all displayed items. Preview is not publication. |
| Publish disabled or deferred                   | A nonempty batch may already exist for the current New York day. Check pipeline status rather than deleting existing rows.       |
| Checkpoint does not match SQL                  | A missing or stale local state is possible on a fresh machine. Inspect change detection and preview before publishing.           |
| Profile selection reappears                    | Verify the session is still valid and the profile still exists; use Switch to change profiles intentionally.                     |

## 14. Current Scope and Future Work

Streamly is an academic prototype, not a commercial streaming service. It supports simulated viewing rather than video playback, batch rather than instant recommendation refresh, and local poster assets rather than a production media delivery network. Subscription and payment tables belong to the existing schema but payment processing is not implemented in the web application. The ML monitor detects SQL changes; it does not directly watch Google Cloud Storage or ingest new review files automatically. External text changes must first be reflected in the SQL inputs used by the model.

The synchronous pipeline API is suitable for the current demonstration scale; future work could include a durable background job queue, production deployment, richer monitoring, direct unstructured data ingestion, recommendation quality evaluation, more scalable catalog retrieval, and enhanced security controls.

## 15. Team Contributions

| Team role                  | Main contributions                                                                                                                                                     |
| -------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| A — Machine Learning       | Content feature extraction, recommendation ranking, change detection, retraining, publication and monitoring                                                           |
| B — Database and ORM       | Relational mapping, repository functions, query optimization, benchmarks and database validation                                                                       |
| C — Full-stack Integration | React UI, Flask API, Cloud SQL configuration, authentication, role management, response adapters, simulated activity/feedback, ML dashboard and end-to-end integration |

The integrated application combines these modules into an end-to-end workflow from user interaction to database persistence, ML processing and recommendation delivery.

---

Developed for the NYU Database Systems course final project.
