"""Train, evaluate, verify, and export from the data lake or MySQL."""

import argparse
import json
import os
from collections import Counter
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory

import joblib
import numpy as np
import pandas as pd
from lake import load_snapshot, require
from models import PROFILE, SEED, SIGNAL, CatalogRanker, cluster_catalog, replay
from threadpoolctl import threadpool_limits

HERE = Path(__file__).resolve().parent


def locate_source(explicit=None):
    candidate = explicit or os.environ.get("STREAMING_PART2")
    if candidate:
        paths = [Path(candidate).expanduser()]
    else:
        paths = [HERE.parent, Path.cwd(), Path.cwd().parent]
        documents = Path.home() / "OneDrive/Documents/chang_liu_lin_p2_su26"
        paths += [documents / "chang_liu_lin_p2_su26", documents]
    for root in paths:
        if root.name == "streaming-data-lake":
            root = root.parent
        if (root / "create_db.sql").is_file() and (
            root / "streaming-data-lake/cleaned/tables"
        ).is_dir():
            return root.resolve()
    raise FileNotFoundError(
        "Pass --source or set STREAMING_PART2 to the folder containing create_db.sql and streaming-data-lake."
    )


def export(ranker, tables, content, state, out, k):
    profile_rows = tables["PROFILE"][PROFILE].sort_values(["Email", "Profile_Id"])
    next_id = int(tables["RECOMMENDATION"].Rec_Id.max()) + 1
    batch, changes, comparisons, serving = [], [], [], {}
    for pid, email in profile_rows.itertuples(index=False, name=None):
        profile = (pid, email)
        before, bs, _ = ranker.rank(profile, state, "behavior")
        after, fs, personal = ranker.rank(profile, state, "behavior_feedback")
        before_map = {c: (i + 1, float(s)) for i, (c, s) in enumerate(zip(before, bs))}
        after_map = {c: (i + 1, float(s)) for i, (c, s) in enumerate(zip(after, fs))}
        a, b = list(after[:k]), list(before[:k])
        require(
            len(a) == k and len(set(a)) == k, "Insufficient distinct export candidates for profile"
        )
        actions = state["actions"].get(profile, {})
        for c in a:
            require(
                c not in state["behavior"].get(profile, {})
                and actions.get(c) not in {"Watch", "Dismiss"},
                "Previously consumed, rated or dismissed candidate",
            )
            if not personal:
                reason = "ML v1 | Cold start: historical watch popularity; stable tie break"
            elif actions:
                reason = (
                    "ML v1 | Description and genre match to behavior and recommendation feedback"
                )
            else:
                reason = "ML v1 | Description and genre match to watch and rating history"
            batch.append(
                [
                    next_id,
                    state["when"].date().isoformat(),
                    round(after_map[c][1], 4),
                    reason,
                    pid,
                    email,
                    int(c),
                ]
            )
            next_id += 1
        changes.append(
            {
                "Profile_Id": pid,
                "Email": email,
                "prior_watch": profile in state["watch_profiles"],
                "actionable_titles": len(actions),
                "before_top_k": "|".join(map(str, b)),
                "after_top_k": "|".join(map(str, a)),
                "shared_titles": len(set(a) & set(b)),
                "set_changed": set(a) != set(b),
                "order_changed": a != b,
            }
        )
        for c in sorted(set(b) | set(a) | set(actions)):
            br, bscore = before_map.get(c, (None, None))
            ar, ascore = after_map.get(c, (None, None))
            comparisons.append(
                {
                    "Profile_Id": pid,
                    "Email": email,
                    "Content_Id": c,
                    "Name": content.at[c, "Name"],
                    "source_action": actions.get(c, ""),
                    "before_rank": br,
                    "after_rank": ar,
                    "before_score": bscore,
                    "after_score": ascore,
                    "in_before_top_k": c in b,
                    "in_after_top_k": c in a,
                }
            )
        serving[profile] = {
            "behavior": state["behavior"].get(profile, {}),
            "actions": actions,
            "ranked_ids": after,
            "ranked_scores": fs,
        }
    frame = pd.DataFrame(batch, columns=tables["RECOMMENDATION"].columns)
    require(
        not frame.Rec_Id.duplicated().any()
        and not set(frame.Rec_Id) & set(tables["RECOMMENDATION"].Rec_Id)
        and frame.Content_Id.isin(content.index).all()
        and not frame.duplicated(PROFILE + ["Content_Id"]).any()
        and len(frame.merge(profile_rows, on=PROFILE, validate="many_to_one")) == len(frame),
        "Export integrity failure",
    )
    frame.to_csv(out / "ML_RECOMMENDATION.csv", index=False, float_format="%.4f")
    pd.DataFrame(comparisons).to_csv(out / "feedback_analysis.csv", index=False)
    pd.DataFrame(changes).to_csv(out / "results/feedback_by_profile.csv", index=False)
    evidence = ranker.feedback[ranker.feedback.available < state["when"]].copy()
    evidence["event_weight"] = evidence.Intersec_Type.map(SIGNAL)
    evidence["provenance"] = "Part II synthetic interaction"
    evidence.drop(columns="available").to_csv(out / "results/feedback_events.csv", index=False)
    joblib.dump(
        {
            "content_ids": ranker.ids,
            "tfidf": ranker.vectorizer,
            "features": ranker.features,
            "genre_ids": ranker.genre_ids,
            "profiles": serving,
            "popularity": state["pop"],
            "as_of": str(state["when"]),
            "feedback_weights": SIGNAL,
            "text_share": 0.55,
            "genre_share": 0.45,
            "personalization_share": 0.85,
            "cutoff_rule": "strictly earlier",
        },
        out / "trained_models/recommender.joblib",
        compress=3,
    )
    return {
        "export_rows": len(frame),
        "unique_recommended": frame.Content_Id.nunique(),
        "cold_profiles": sum(not r["prior_watch"] for r in changes),
        "changed_sets": sum(r["set_changed"] for r in changes),
        "changed_order": sum(r["order_changed"] for r in changes),
        "topk_replacements": sum(k - r["shared_titles"] for r in changes),
        "interactions": dict(Counter(evidence.Intersec_Type)),
        "exposed_recs": int(evidence.Rec_Id.nunique()),
        "actionable_profiles": sum(bool(r["actionable_titles"]) for r in changes),
        "first_id": int(frame.Rec_Id.min()),
        "last_id": int(frame.Rec_Id.max()),
    }


def run(source=None, output=HERE, as_of="2026-11-23", k=5, data_source="lake", engine=None):
    require(data_source in {"lake", "mysql"}, "data_source must be 'lake' or 'mysql'")
    source = locate_source(source) if data_source == "lake" else None
    output = Path(output).resolve()
    if source is not None:
        require(
            not output.is_relative_to(source / "streaming-data-lake") and output != source,
            "Use a separate output folder outside the input data lake",
        )
    require(1 <= k <= 100, "k must be between 1 and 100")
    when = pd.Timestamp(date.fromisoformat(as_of))
    output.mkdir(parents=True, exist_ok=True)
    owns_engine = False
    if data_source == "mysql" and engine is None:
        from database import create_engine_from_env

        engine = create_engine_from_env()
        owns_engine = True
    try:
        with TemporaryDirectory(prefix=".build-", dir=output) as temp, threadpool_limits(limits=1):
            out = Path(temp)
            for name in ("results", "trained_models"):
                (out / name).mkdir()
            if data_source == "lake":
                t, c, desc, audit = load_snapshot(source, out / "results")
            else:
                from database import load_database

                t, c, desc, audit = load_database(engine, out / "results")
            require(
                when >= pd.Timestamp(t["CONTENT_ASSET"].Load_Date.max()),
                "Export date precedes catalog snapshot load",
            )
            docs = [desc[i] for i in c.index]
            best = cluster_catalog(c, docs, out)
            ranker = CatalogRanker(t, c, docs)
            require(
                pd.to_datetime(c.Release_Date).notna().all()
                and pd.to_datetime(c.Release_Date).max()
                <= pd.to_datetime(ranker.watch.Start_Time).min(),
                "Replay needs a period-specific catalog fit when titles postdate the first test event",
            )
            require(
                when
                > max(
                    ranker.watch.available.max(),
                    ranker.ratings.available.max(),
                    ranker.feedback.available.max(),
                ),
                "Export as_of must follow the supplied activity snapshot; replay uses its own per-event cutoffs",
            )
            metrics = replay(ranker, out, k)
            exported = export(ranker, t, c, ranker.snapshot(when), out, k)
            summary = dict(
                data_source=data_source,
                as_of=as_of,
                k=k,
                seed=SEED,
                audit=audit,
                rows={n: len(table) for n, table in sorted(t.items())},
                cluster=best,
                metrics=metrics,
                **exported,
            )
            (out / "results/run.json").write_text(
                json.dumps(
                    summary,
                    indent=2,
                    allow_nan=False,
                    default=lambda v: v.item() if isinstance(v, np.generic) else str(v),
                ),
                encoding="utf-8",
            )
            from verify_pipeline import verify_loaded

            verify_loaded(t, c, desc, audit, out)
            for artifact in sorted(p for p in out.rglob("*") if p.is_file()):
                target = output / artifact.relative_to(out)
                target.parent.mkdir(parents=True, exist_ok=True)
                artifact.replace(target)
        return summary
    finally:
        if owns_engine:
            engine.dispose()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--source", help="Part II folder containing create_db.sql and streaming-data-lake"
    )
    parser.add_argument(
        "--data-source",
        choices=("lake", "mysql"),
        default="lake",
        help="Read the Part II files (default) or the database configured by environment variables",
    )
    parser.add_argument("--output", type=Path, default=HERE)
    parser.add_argument(
        "--as-of", default="2026-11-23", help="Export cutoff at 00:00, after the snapshot"
    )
    parser.add_argument("--top-k", type=int, default=5)
    args = parser.parse_args()
    summary = run(args.source, args.output, args.as_of, args.top_k, args.data_source)
    print(
        f"Generated {summary['export_rows']} recommendations across {summary['rows']['PROFILE']} profiles."
    )
