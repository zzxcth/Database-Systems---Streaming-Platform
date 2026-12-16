"""Reproduce saved recommendations and verify temporal restrictions."""

import argparse
import json
from copy import copy
from pathlib import Path
from tempfile import TemporaryDirectory

import joblib
import numpy as np
import pandas as pd
from lake import load_snapshot, require
from models import MODELS, PROFILE, CatalogRanker
from sklearn.preprocessing import normalize
from threadpoolctl import threadpool_limits


def verify_loaded(tables, content, descriptions, audit, out):
    """Verify artifacts against already loaded lake or database tables."""
    out = Path(out)
    with threadpool_limits(limits=1):
        docs = [descriptions[i] for i in content.index]
        cluster = joblib.load(out / "trained_models/clustering.joblib")
        actual = cluster["kmeans"].predict(
            normalize(cluster["svd"].transform(cluster["vectorizer"].transform(docs)))
        )
        saved = pd.read_csv(out / "results/cluster_assignments.csv")
        np.testing.assert_array_equal(actual, saved.cluster)
        np.testing.assert_array_equal(content.index, saved.Content_Id)
        ranker = CatalogRanker(tables, content, docs)
        summary = json.loads((out / "results/run.json").read_text(encoding="utf-8"))
        state = ranker.snapshot(pd.Timestamp(summary["as_of"]))
        batch = pd.read_csv(out / "ML_RECOMMENDATION.csv")
        model = joblib.load(out / "trained_models/recommender.joblib")
        np.testing.assert_array_equal(model["content_ids"], content.index)
        for profile_key, rows in batch.groupby(PROFILE):
            ranked, scores, personal = ranker.rank(profile_key, state, "behavior_feedback")
            stored = model["profiles"][profile_key]
            np.testing.assert_array_equal(stored["ranked_ids"], ranked)
            np.testing.assert_allclose(stored["ranked_scores"], scores)
            np.testing.assert_array_equal(ranked[: len(rows)], rows.Content_Id)
            np.testing.assert_allclose(
                scores[: len(rows)], rows.Rec_Score, rtol=0, atol=0.00005000001
            )
            if not personal:
                np.testing.assert_array_equal(
                    ranked, ranker.rank(profile_key, state, "popularity")[0]
                )

        # Impressions must not change a preference or remove a candidate.
        without_impressions = copy(ranker)
        without_impressions.feedback = ranker.feedback[
            ranker.feedback.Intersec_Type != "Impression"
        ]
        no_impression_state = without_impressions.snapshot(state["when"])
        for profile_key in model["profiles"]:
            ids, score, _ = without_impressions.rank(
                profile_key, no_impression_state, "behavior_feedback"
            )
            np.testing.assert_array_equal(ids, model["profiles"][profile_key]["ranked_ids"])
            np.testing.assert_allclose(score, model["profiles"][profile_key]["ranked_scores"])

        cases = pd.read_csv(out / "results/replay_cases.csv")
        # Rebuild each prediction from records available strictly before its own cutoff.
        for (cut, pid, email, target), group in cases.groupby(
            ["cutoff", *PROFILE, "target"]
        ):
            when = pd.Timestamp(cut)
            truncated = copy(ranker)
            truncated.watch = ranker.watch[pd.to_datetime(ranker.watch.End_Time) < when]
            truncated.ratings = ranker.ratings[
                (pd.to_datetime(ranker.ratings.Date) + pd.Timedelta(days=1)) < when
            ]
            truncated.feedback = ranker.feedback[
                pd.to_datetime(ranker.feedback.Intersec_Date) < when
            ]
            short = truncated.snapshot(when)
            full = ranker.snapshot(when)
            require(set(group.model) == set(MODELS), "Missing replay model")
            for row in group.itertuples():
                profile_key = (pid, email)
                ids, score, _ = truncated.rank(profile_key, short, row.model)
                all_ids, all_scores, _ = ranker.rank(profile_key, full, row.model)
                np.testing.assert_array_equal(ids, all_ids)
                np.testing.assert_allclose(score, all_scores)
                rank = np.flatnonzero(ids == target)
                require(
                    (len(rank) == 0 and pd.isna(row.rank))
                    or (len(rank) == 1 and int(rank[0]) + 1 == row.rank),
                    "Replay target rank failed to reproduce",
                )

    evidence = {
        "catalog_labels_reproduced": len(saved),
        "profiles_reproduced": len(model["profiles"]),
        "top_k_rows_reproduced": len(batch),
        "chronological_rankings_reproduced": len(cases),
        "future_rows_removed_test": "pass",
        "impression_neutrality_test": "pass",
        "primary_keys_checked": audit["pk"],
        "foreign_keys_checked": audit["fk"],
    }
    (out / "results/pipeline_validation.json").write_text(
        json.dumps(evidence, indent=2), encoding="utf-8"
    )
    return evidence


def verify(source, out):
    """Backward-compatible verifier for the Part II data lake."""
    with TemporaryDirectory() as tmp:
        tables, content, descriptions, audit = load_snapshot(source, Path(tmp))
        return verify_loaded(tables, content, descriptions, audit, out)


if __name__ == "__main__":
    from train import HERE, locate_source

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source")
    parser.add_argument("--output", type=Path, default=HERE)
    parser.add_argument("--data-source", choices=("lake", "mysql"), default="lake")
    args = parser.parse_args()
    if args.data_source == "lake":
        print(verify(locate_source(args.source), args.output))
    else:
        from database import create_engine_from_env, load_database

        db_engine = create_engine_from_env()
        try:
            with TemporaryDirectory() as tmp:
                loaded = load_database(db_engine, Path(tmp))
                print(verify_loaded(*loaded, args.output))
        finally:
            db_engine.dispose()
