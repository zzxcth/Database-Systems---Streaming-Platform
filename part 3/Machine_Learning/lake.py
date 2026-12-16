import json
import re
from collections import Counter
from hashlib import sha256

import pandas as pd


def require(condition, message):
    if not condition:
        raise ValueError(message)


def decode_schema(ddl):
    """Read the CREATE TABLE forms used in the supplied Part II script."""
    ddl = re.sub(r"--[^\n]*", "", ddl).replace("`", "")
    tables = {}
    for table, body in re.findall(
        r"CREATE TABLE IF NOT EXISTS (\w+)\s*\((.*?)\);", ddl, re.DOTALL | re.IGNORECASE
    ):
        fields = re.findall(
            r"^\s*(\w+)\s+((?:INT|VARCHAR|DATE(?:TIME)?|TEXT|DECIMAL|BOOLEAN)\b(?:\([^)]*\))?(?: NOT NULL)?)\s*,",
            body,
            re.MULTILINE | re.IGNORECASE,
        )

        def split(value):
            return [v.strip() for v in value.split(",")]

        primary = split(re.search(r"PRIMARY KEY\s*\(([^)]+)\)", body).group(1))
        foreign = [
            (split(a), parent, split(b))
            for a, parent, b in re.findall(
                r"FOREIGN KEY\s*\(([^)]+)\)\s*REFERENCES (\w+)\s*\(([^)]+)\)", body
            )
        ]
        tables[table] = (dict(fields), primary, foreign)
    require(tables, "No Part II CREATE TABLE statements found")
    return tables


PROVENANCE = {
    "CONTENT": "TMDb/Kaggle descriptive fields; generated local ID and age rating. Release_Date maps to date_added.",
    "CONTENT_EXTERNAL_ID": "TMDb external IDs and media type; local crosswalk derived during ETL.",
    "GENRE": "TMDb/Kaggle genre names with local surrogate IDs.",
    "CAST": "TMDb/Kaggle cast names with local surrogate IDs.",
    "CLASSIFIED_AS": "Links derived from source genre lists.",
    "FEATURES": "Links derived from up to five source cast names per title.",
    "MOVIE": "Source movie identity; synthetic duration.",
    "TV_SERIES": "Source series identity; synthetic series status.",
    "CONTENT_ASSET": "ETL metadata linking files to source descriptions; generated load date.",
    "CONTENT_INSIGHT": "Derived from synthetic reviews and source descriptions.",
}


def load_snapshot(source, results):
    lake = source / "streaming-data-lake"
    ddl = source / "create_db.sql"
    schema = decode_schema(ddl.read_text(encoding="utf-8-sig"))
    paths = {p.stem: p for p in (lake / "cleaned/tables").glob("*.csv")}
    require(set(paths) == set(schema), "DDL and snapshot table sets differ")
    tables = {
        name: pd.read_csv(path, encoding="utf-8-sig", keep_default_na=False, na_values=[""])
        for name, path in paths.items()
    }
    checked, fields, files = [], [], []

    def record(name, kind, n, columns, provenance):
        files.append(
            {
                "path": name,
                "format": kind,
                "records": n,
                "fields": ", ".join(columns),
                "provenance": provenance,
            }
        )

    for name, (types, pk, fks) in schema.items():
        frame = tables[name]
        require(list(frame) == list(types), f"{name} column order or names differ from DDL")
        require(
            not frame[pk].isna().any().any() and not frame.duplicated(pk).any(),
            f"Invalid PK in {name}",
        )
        checked.append((name, "PK", ", ".join(pk), "", len(frame), 0))
        for col, sql_type in types.items():
            fields.append(
                (name, col, sql_type, col in pk, int(frame[col].isna().sum()), frame[col].nunique())
            )
            if "NOT NULL" in sql_type:
                require(frame[col].notna().all(), f"{name}.{col} has NULL values")
        for keys, parent, targets in fks:
            actual = list(frame[keys].dropna().itertuples(index=False, name=None))
            parents = set(tables[parent][targets].itertuples(index=False, name=None))
            require(
                all(k in parents for k in actual), f"{name}{keys} references a missing {parent} row"
            )
            checked.append(
                (
                    name,
                    "FK",
                    ", ".join(keys),
                    f"{parent}({', '.join(targets)})",
                    len(actual),
                    len(frame) - len(actual),
                )
            )
        record(
            f"cleaned/tables/{name}.csv",
            "CSV",
            len(frame),
            frame.columns,
            PROVENANCE.get(name, "Synthetic test data from the Part II generator."),
        )
    pd.DataFrame(
        checked,
        columns=[
            "table",
            "constraint",
            "columns",
            "references",
            "keys_checked",
            "nullable_rows_skipped",
        ],
    ).to_csv(results / "keys.csv", index=False)
    pd.DataFrame(
        fields,
        columns=["table", "column", "mysql_type", "part_of_pk", "nulls", "distinct_non_null"],
    ).to_csv(results / "columns.csv", index=False)
    content = tables["CONTENT"].set_index("Content_Id").sort_index()
    ids = set(content.index)
    movies, series = set(tables["MOVIE"].Content_Id), set(tables["TV_SERIES"].Content_Id)
    require(not movies & series and movies | series == ids, "MOVIE/TV_SERIES specialization failed")
    watch = tables["WATCH_HISTORY"]
    require(
        (watch.Season_Id.isna() == watch.Episode_Id.isna()).all()
        and watch.loc[watch.Season_Id.isna(), "Content_Id"].isin(movies).all(),
        "Invalid movie/episode XOR",
    )
    require(
        watch.Progress.between(0, 100).all()
        and watch.Completed.isin([True, False]).all()
        and (watch.End_Time >= watch.Start_Time).all(),
        "Unexpected watch values",
    )
    require(tables["RATING"].Score.between(1, 5).all(), "Rating outside Part II 1–5 scale")
    cross = tables["CONTENT_EXTERNAL_ID"]
    require(
        set(cross.Content_Id) == ids
        and not cross.duplicated(["Source_System", "Content_Type", "External_Id"]).any(),
        "Invalid external ID crosswalk",
    )
    raw_ids, raw_quality = {}, []
    for path in sorted((lake / "raw/kaggle").glob("*.csv")):
        raw = pd.read_csv(path, encoding="utf-8-sig", low_memory=False)
        media = "Movie" if "movies" in path.name else "TV"
        raw_ids[media] = set(raw.show_id)
        q = raw.dropna(subset=["title", "cast", "genres", "description"]).drop_duplicates("show_id")
        q = (
            q[q.vote_count >= 50]
            .sort_values("popularity", ascending=False)
            .drop_duplicates("title")
        )
        chosen = cross.loc[cross.Content_Type == media].sort_values("Content_Id")
        selected = q.head(len(chosen))
        require(
            list(selected.show_id) == list(chosen.External_Id),
            f"Raw selection mismatch for {media}",
        )
        require(
            list(selected.description) == list(content.loc[chosen.Content_Id, "Description"]),
            "Raw description mismatch",
        )
        require(
            list(selected.title) == list(content.loc[chosen.Content_Id, "Name"]),
            "Raw title mismatch",
        )
        record(
            path.relative_to(lake).as_posix(),
            "CSV",
            len(raw),
            raw.columns,
            "External TMDb/Kaggle snapshot.",
        )
        for col in raw:
            raw_quality.append(
                (path.name, col, len(raw), int(raw[col].isna().sum()), int(raw[col].nunique()))
            )
    require(set(raw_ids) == {"Movie", "TV"}, "Missing one of the two raw catalogs")
    pd.DataFrame(
        raw_quality, columns=["file", "column", "rows", "nulls", "distinct_non_null"]
    ).to_csv(results / "raw_columns.csv", index=False)
    descriptions = {}
    for r in tables["CONTENT_ASSET"].itertuples():
        if r.Asset_Type != "Description":
            continue
        lines = (lake / r.File_Path).read_text(encoding="utf-8-sig").strip().split("\n", 1)
        require(
            len(lines) == 2
            and lines[0] == content.at[r.Content_Id, "Name"]
            and lines[1].strip() == content.at[r.Content_Id, "Description"],
            f"Asset mismatch for {r.Content_Id}",
        )
        require(r.Content_Id not in descriptions, "Duplicate description asset")
        descriptions[r.Content_Id] = lines[1].strip()
        record(
            r.File_Path,
            "TXT",
            1,
            ["title", "description"],
            "External description copied to an ID-linked asset.",
        )
    require(set(descriptions) == ids, "Missing description assets")
    review_table = tables["REVIEW"]
    expected_reviews = Counter()
    for r in review_table.itertuples():
        body = (lake / r.File_Path).read_text(encoding="utf-8-sig").strip()
        expected_reviews[
            (r.Email, r.Profile_Id, content.at[r.Content_Id, "Name"], r.Review_Date, body)
        ] += 1
        record(r.File_Path, "TXT", 1, ["text"], "Synthetic review text.")
    raw_reviews = Counter()
    for path in (lake / "raw/reviews").glob("*.jsonl"):
        rows = [
            json.loads(line)
            for line in path.read_text(encoding="utf-8-sig").splitlines()
            if line.strip()
        ]
        raw_reviews.update(
            (r["user_email"], r["profile_no"], r["title"], r["submitted_at"][:10], r["text"])
            for r in rows
        )
        record(
            path.relative_to(lake).as_posix(),
            "JSONL",
            len(rows),
            sorted(set().union(*(r.keys() for r in rows))),
            "Synthetic app review export.",
        )
    require(raw_reviews == expected_reviews, "Raw and cleaned reviews differ")
    rec = tables["RECOMMENDATION"].set_index("Rec_Id")
    expected_events = Counter()
    for w in watch.itertuples():
        base = (w.Email, w.Profile_Id, w.Content_Id)
        expected_events[(*base, "play", w.Start_Time, None)] += 1
        expected_events[(*base, "complete" if w.Completed else "stop", w.End_Time, None)] += 1
    for i in tables["RECOMMENDATION_INTERSECTION"].itertuples():
        parent = rec.loc[i.Rec_Id]
        require(str(i.Intersec_Date)[:10] >= parent.Rec_Date, "Interaction predates recommendation")
        expected_events[
            (
                parent.Email,
                parent.Profile_Id,
                parent.Content_Id,
                "rec_" + i.Intersec_Type.lower(),
                i.Intersec_Date,
                i.Rec_Id,
            )
        ] += 1
    raw_events = Counter()
    for path in (lake / "raw/logs").glob("*.json"):
        rows = json.loads(path.read_text(encoding="utf-8-sig"))
        raw_events.update(
            (
                r["user_email"],
                r["profile_no"],
                r["content_id"],
                r["event"],
                r["ts"],
                r.get("rec_id"),
            )
            for r in rows
        )
        record(
            path.relative_to(lake).as_posix(),
            "JSON",
            len(rows),
            sorted(set().union(*(r.keys() for r in rows))),
            "Synthetic replay of watch and recommendation events.",
        )
    require(raw_events == expected_events, "Raw log and source-table events differ")
    curated = lake / "curated/content_insight.csv"
    pd.testing.assert_frame_equal(pd.read_csv(curated), tables["CONTENT_INSIGHT"])
    record(
        curated.relative_to(lake).as_posix(),
        "CSV",
        len(tables["CONTENT_INSIGHT"]),
        tables["CONTENT_INSIGHT"].columns,
        PROVENANCE["CONTENT_INSIGHT"],
    )
    datasets = {
        p.relative_to(lake).as_posix()
        for zone in ["raw", "cleaned", "curated"]
        for p in (lake / zone).rglob("*")
        if p.is_file() and not p.name.startswith(".")
    }
    require(datasets == {r["path"] for r in files}, "Unaccounted data files in lake")
    for r in files:
        r["sha256"] = sha256((lake / r["path"]).read_bytes()).hexdigest()
    pd.DataFrame(files).sort_values("path").to_csv(results / "dataset_inventory.csv", index=False)
    return (
        tables,
        content,
        descriptions,
        {
            "tables": len(tables),
            "files": len(files),
            "pk": len(schema),
            "fk": sum(len(x[2]) for x in schema.values()),
            "composite_pk": sum(len(x[1]) > 1 for x in schema.values()),
            "raw_id_overlap": len(raw_ids["Movie"] & raw_ids["TV"]),
            "raw_log_events": sum(raw_events.values()),
            "raw_reviews": sum(raw_reviews.values()),
            "ddl_sha256": sha256(ddl.read_bytes()).hexdigest(),
        },
    )
