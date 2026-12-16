from collections import Counter, defaultdict
from hashlib import sha256
from itertools import combinations

import joblib
import numpy as np
import pandas as pd
from lake import require
from scipy import sparse
from sklearn.cluster import KMeans
from sklearn.decomposition import TruncatedSVD
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics import adjusted_rand_score, silhouette_score
from sklearn.preprocessing import normalize

SEED = 2433
PROFILE = ["Profile_Id", "Email"]
MODELS = ("popularity", "behavior", "behavior_feedback")
SIGNAL = {"Impression": 0.0, "Click": 0.5, "Watch": 1.0, "Dismiss": -1.0}


def cluster_catalog(content, docs, out):
    ref = TfidfVectorizer(stop_words="english", sublinear_tf=True)
    reference = ref.fit_transform(docs)
    runs, best, best_key = [], None, None
    for ngram, min_df in [(1, 1), (1, 2), (2, 1)]:
        vectorizer = TfidfVectorizer(
            stop_words="english", ngram_range=(1, ngram), min_df=min_df, sublinear_tf=True
        )
        matrix = vectorizer.fit_transform(docs)
        for dim in [8, 16, 32]:
            if dim >= min(matrix.shape):
                continue
            svd = TruncatedSVD(n_components=dim, n_iter=10, random_state=SEED)
            embedded = normalize(svd.fit_transform(matrix))
            for k in [3, 5, 8]:
                estimators = [
                    KMeans(n_clusters=k, n_init=15, random_state=seed).fit(embedded)
                    for seed in (SEED, SEED + 1, SEED + 2)
                ]
                km = estimators[0]
                labels = km.labels_
                score = silhouette_score(reference, labels, metric="cosine")
                stability = np.mean(
                    [
                        adjusted_rand_score(a.labels_, b.labels_)
                        for a, b in combinations(estimators, 2)
                    ]
                )
                run = {
                    "ngram_max": ngram,
                    "min_df": min_df,
                    "dimensions": dim,
                    "k": k,
                    "vocabulary": matrix.shape[1],
                    "reference_silhouette": score,
                    "latent_silhouette": silhouette_score(embedded, labels),
                    "seed_ari": stability,
                    "smallest_cluster": int(np.bincount(labels).min()),
                    "variance_retained": svd.explained_variance_ratio_.sum(),
                }
                runs.append(run)
                key = (score, stability, -k, -dim)
                if best_key is None or key > best_key:
                    best_key, best = key, (run, vectorizer, svd, km, embedded)
    require(best is not None, "Catalog too small for the configured clustering grid")
    run, vectorizer, svd, km, embedded = best
    results = out / "results"
    pd.DataFrame(runs).sort_values("reference_silhouette", ascending=False).to_csv(
        results / "cluster_grid.csv", index=False
    )
    centers_distance = km.transform(embedded)[np.arange(len(docs)), km.labels_]
    topics = []
    for label in range(km.n_clusters):
        mask = km.labels_ == label
        contrast = np.asarray(reference[mask].mean(axis=0) - reference[~mask].mean(axis=0)).ravel()
        terms = ref.get_feature_names_out()[np.argsort(-contrast, kind="stable")[:6]]
        typical = np.flatnonzero(mask)[np.argsort(centers_distance[mask])[:3]]
        topics.append(
            {
                "cluster": label,
                "titles": int(mask.sum()),
                "terms": ", ".join(terms),
                "examples": " | ".join(content.Name.iloc[typical]),
            }
        )
    pd.DataFrame(topics).to_csv(results / "cluster_profiles.csv", index=False)
    pd.DataFrame(
        {
            "Content_Id": content.index,
            "Name": content.Name.values,
            "cluster": km.labels_,
            "centroid_distance": centers_distance,
        }
    ).to_csv(results / "cluster_assignments.csv", index=False)
    joblib.dump(
        {
            "vectorizer": vectorizer,
            "svd": svd,
            "kmeans": km,
            "normalize_after_svd": True,
            "content_ids": content.index.to_numpy(),
            "parameters": run,
        },
        out / "trained_models/clustering.joblib",
    )
    return run


class CatalogRanker:
    def __init__(self, tables, content, docs):
        self.ids = content.index.to_numpy()
        self.row = {cid: i for i, cid in enumerate(self.ids)}
        self.release = pd.to_datetime(content.Release_Date).to_numpy()
        self.vectorizer = TfidfVectorizer(stop_words="english", sublinear_tf=True)
        text = self.vectorizer.fit_transform(docs)
        genres = tables["GENRE"].set_index("Genre_Id").sort_index()
        links = tables["CLASSIFIED_AS"]
        genre_matrix = sparse.csr_matrix(
            (
                np.ones(len(links)),
                (links.Content_Id.map(self.row), genres.index.get_indexer(links.Genre_Id)),
            ),
            shape=(len(content), len(genres)),
        )
        self.genre_ids = genres.index.to_numpy()
        self.features = sparse.hstack(
            [text * np.sqrt(0.55), normalize(genre_matrix) * np.sqrt(0.45)], format="csr"
        )
        self.watch = tables["WATCH_HISTORY"].assign(available=lambda f: pd.to_datetime(f.End_Time))
        self.ratings = tables["RATING"].assign(
            available=lambda f: pd.to_datetime(f.Date) + pd.Timedelta(days=1)
        )
        self.feedback = (
            tables["RECOMMENDATION_INTERSECTION"]
            .merge(
                tables["RECOMMENDATION"][["Rec_Id", *PROFILE, "Content_Id"]],
                on="Rec_Id",
                validate="many_to_one",
            )
            .assign(available=lambda f: pd.to_datetime(f.Intersec_Date))
            .sort_values(["available", "Intersec_Id"])
        )
        require(
            self.feedback.Intersec_Type.isin(SIGNAL).all(), "Unmapped interaction type in source"
        )
        # A stable arbitrary tie break avoids copying the raw popularity order encoded by Content_Id.
        self.tie = np.array([sha256(f"streaming-v1/{i}".encode()).hexdigest() for i in self.ids])

    def snapshot(self, when):
        w = self.watch[self.watch.available < when]
        r = self.ratings[self.ratings.available < when]
        f = self.feedback[
            (self.feedback.available < when) & (self.feedback.Intersec_Type != "Impression")
        ]
        # A terminal Watch replaces a Click on the same exposure. Later actions on the same title supersede it.
        f = f.drop_duplicates([*PROFILE, "Content_Id"], keep="last")
        watch_weights = defaultdict(dict)
        for x in w.itertuples():
            d = watch_weights[(x.Profile_Id, x.Email)]
            weight = 0.75 * x.Progress / 100 + 0.25 * int(x.Completed)
            d[x.Content_Id] = max(d.get(x.Content_Id, 0), weight)
        behavior = defaultdict(dict, {p: vals.copy() for p, vals in watch_weights.items()})
        for x in (
            r.sort_values(["available", "Rating_Id"])
            .drop_duplicates([*PROFILE, "Content_Id"], keep="last")
            .itertuples()
        ):
            d = behavior[(x.Profile_Id, x.Email)]
            d[x.Content_Id] = d.get(x.Content_Id, 0) + 1.5 * (x.Score - 3) / 2
        actions = defaultdict(dict)
        for x in f.itertuples():
            actions[(x.Profile_Id, x.Email)][x.Content_Id] = x.Intersec_Type
        counts = Counter(cid for items in watch_weights.values() for cid in items)
        pop = np.array([counts[c] for c in self.ids], dtype=float)
        if pop.max() > 0:
            pop /= pop.max()
        return {
            "when": when,
            "behavior": behavior,
            "actions": actions,
            "pop": pop,
            "watch_profiles": set(watch_weights),
            "n_watches": len(w),
            "n_ratings": len(r),
            "n_events": int((self.feedback.available < when).sum()),
        }

    def rank(self, profile, state, model):
        watched_or_rated = state["behavior"].get(profile, {})
        weights = watched_or_rated.copy()
        excluded = set(weights)
        actions = state["actions"].get(profile, {}) if model == "behavior_feedback" else {}
        for cid, kind in actions.items():
            weights[cid] = weights.get(cid, 0) + SIGNAL[kind]
            if kind in {"Watch", "Dismiss"}:
                excluded.add(cid)
        scores = state["pop"].copy()
        personalized = False
        if weights and model != "popularity":
            positions = [self.row[cid] for cid in weights]
            vector = np.asarray(
                self.features[positions].T @ np.array(list(weights.values()))
            ).ravel()
            norm = np.linalg.norm(vector)
            if norm > 1e-12:
                cosine = np.clip(self.features @ (vector / norm), -1, 1)
                scores = 0.85 * (cosine + 1) / 2 + 0.15 * scores
                personalized = True
        available = (self.release <= state["when"].to_datetime64()) & ~np.isin(
            self.ids, list(excluded)
        )
        positions = np.flatnonzero(available)
        order = positions[np.lexsort((self.tie[positions], -scores[positions]))]
        return self.ids[order], scores[order], personalized


def replay(ranker, out, k):
    # Predict a first watch at its start. The same watch becomes a feature only after its end.
    events = ranker.watch.sort_values(["Start_Time", "Watch_Id"]).drop_duplicates(
        [*PROFILE, "Content_Id"]
    )
    records = []
    for e in events.itertuples():
        when = pd.Timestamp(e.Start_Time)
        state = ranker.snapshot(when)
        profile = (e.Profile_Id, e.Email)
        cohort = "warm" if profile in state["watch_profiles"] else "cold"
        for model in MODELS:
            ids, _, _ = ranker.rank(profile, state, model)
            match = np.flatnonzero(ids == e.Content_Id)
            pos = int(match[0] + 1) if len(match) else None
            hit = int(pos is not None and pos <= k)
            records.append(
                {
                    "cutoff": str(when),
                    "Profile_Id": e.Profile_Id,
                    "Email": e.Email,
                    "target": e.Content_Id,
                    "cohort": cohort,
                    "model": model,
                    "candidates": len(ids),
                    "rank": pos,
                    "hit": hit,
                    "ndcg": (1 / np.log2(pos + 1) if hit else 0.0),
                    "reciprocal_rank": (1 / pos if pos else 0.0),
                    "prior_watches": state["n_watches"],
                    "prior_ratings": state["n_ratings"],
                    "prior_intersections": state["n_events"],
                }
            )
    detail = pd.DataFrame(records)
    detail.to_csv(out / "results/replay_cases.csv", index=False)
    rows = []
    for cohort in ("all", "cold", "warm"):
        subset = detail if cohort == "all" else detail[detail.cohort == cohort]
        for model in MODELS:
            g = subset[subset.model == model]
            rows.append(
                {
                    "model": model,
                    "cohort": cohort,
                    "k": k,
                    "cases": len(g),
                    "profiles": len(g[PROFILE].drop_duplicates()),
                    "hits": int(g.hit.sum()),
                    "recall_at_k": g.hit.mean(),
                    "ndcg_at_k": g.ndcg.mean(),
                    "mrr": g.reciprocal_rank.mean(),
                    "target_unavailable": int(g["rank"].isna().sum()),
                }
            )
    pd.DataFrame(rows).to_csv(out / "model_evaluation.csv", index=False)
    return rows
