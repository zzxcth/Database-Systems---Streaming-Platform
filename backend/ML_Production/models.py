"""Content similarity, signed preference weights and cold-start popularity."""
from collections import Counter, defaultdict
from hashlib import sha256
from zipfile import BadZipFile

import numpy as np
from scipy import sparse
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.preprocessing import normalize

if __package__:
    from .change_detector import atomic_write, is_released
else:
    from change_detector import atomic_write, is_released


SIGNAL = {"Impression": 0.0, "Click": 0.5, "Watch": 1.0, "Dismiss": -1.0}


def prepare_inputs(tables):
    """Count missing fields and omit incomplete activities from this ranking.

    Keep the SQL fingerprints of the raw snapshot so corrections trigger a refresh.
    Invalid, non-null numeric values and unknown events still fail validation.
    """
    missing = Counter()
    for row in tables["CONTENT"]:
        if not (row.Description or "").strip():
            missing["CONTENT.Description"] += 1
        if row.Release_Date is None:
            missing["CONTENT.Release_Date"] += 1
    required = {
        "WATCH_HISTORY": ("Start_Time", "Progress", "Completed"),
        "RATING": ("Score",),
        "RECOMMENDATION_INTERSECTION": ("Intersec_Type", "Rec_Id"),
    }
    for name, fields in required.items():
        valid = []
        columns = ("Profile_Id", "Email", "Content_Id") + fields
        for row in tables[name]:
            absent = [field for field in columns if getattr(row, field) is None]
            if absent:
                missing.update(f"{name}.{field}" for field in absent)
            else:
                valid.append(row)
        tables[name] = valid
    return dict(missing)


def fit_catalog(tables):
    content, genres, links = (tables[key] for key in ("CONTENT", "GENRE", "CLASSIFIED_AS"))
    if not content:
        return sparse.csr_matrix((0, 0))
    # A missing synopsis contributes no text signal. Genre features still apply.
    docs = [row.Description or "" for row in content]
    try:
        tfidf = TfidfVectorizer(stop_words="english", sublinear_tf=True).fit_transform(docs)
    except ValueError as exc:
        if "empty vocabulary" not in str(exc):
            raise
        tfidf = sparse.csr_matrix((len(content), 0))

    content_index = {row.Content_Id: i for i, row in enumerate(content)}
    genre_index = {row.Genre_Id: i for i, row in enumerate(genres)}
    genre = sparse.csr_matrix((
        np.ones(len(links)),
        ([content_index[row.Content_Id] for row in links], [genre_index[row.Genre_Id] for row in links]),
    ), shape=(len(content), len(genres)))
    if genres:
        genre = normalize(genre)
    return sparse.hstack([tfidf * np.sqrt(0.55), genre * np.sqrt(0.45)], format="csr")


def save_features(path, key, matrix):
    def write(stream):
        np.savez_compressed(stream, key=key, shape=matrix.shape, data=matrix.data,
                            indices=matrix.indices, indptr=matrix.indptr)
    atomic_write(path, write)


def load_features(path, key, size):
    try:
        with np.load(path, allow_pickle=False) as archive:
            if archive["key"].item() != key:
                return None
            shape = tuple(archive["shape"])
            if len(shape) != 2 or shape[0] != size:
                return None
            matrix = sparse.csr_matrix(
                (archive["data"], archive["indices"], archive["indptr"]), shape=shape
            )
            matrix.check_format(full_check=True)
            return matrix if np.isfinite(matrix.data).all() else None
    except (FileNotFoundError, BadZipFile, EOFError, ValueError, KeyError, TypeError, IndexError):
        return None


def behavior_state(tables, content_ids):
    profiles = set(map(tuple, tables["PROFILE"]))
    known = set(content_ids)

    def profile_for(row):
        profile = (row.Profile_Id, row.Email)
        if profile not in profiles or row.Content_Id not in known:
            raise ValueError("Activity references a missing profile, content or recommendation")
        return profile

    weights = defaultdict(dict)
    for row in tables["WATCH_HISTORY"]:
        profile = profile_for(row)
        progress = float(row.Progress)
        if not 0 <= progress <= 100 or row.Completed not in (0, 1):
            raise ValueError("Invalid watch progress or completion flag")
        if row.Start_Time is None or str(row.End_Time) < str(row.Start_Time):
            raise ValueError("Invalid watch interval")
        value = 0.75 * progress / 100 + 0.25 * int(row.Completed)
        items = weights[profile]
        items[row.Content_Id] = max(value, items.get(row.Content_Id, 0))
    popularity = Counter(cid for items in weights.values() for cid in items)

    # SQL orders by rating date and ID, so the last rating wins per title.
    latest = {}
    for row in tables["RATING"]:
        profile = profile_for(row)
        score = float(row.Score)
        if not 1 <= score <= 5:
            raise ValueError("Rating outside Part II 1-5 scale")
        latest[profile, row.Content_Id] = score
    for (profile, cid), score in latest.items():
        items = weights[profile]
        items[cid] = items.get(cid, 0) + 1.5 * (score - 3) / 2

    actions = defaultdict(dict)
    for row in tables["RECOMMENDATION_INTERSECTION"]:
        profile = profile_for(row)
        if row.Intersec_Type not in SIGNAL:
            raise ValueError("Unknown recommendation interaction")
        if row.Intersec_Type != "Impression":
            actions[profile][row.Content_Id] = row.Intersec_Type
    return weights, actions, popularity


def recommendations(tables, features, day, k):
    content = tables["CONTENT"]
    ids = np.array([row.Content_Id for row in content], dtype=int)
    index = {cid: i for i, cid in enumerate(ids)}
    released = np.array([is_released(row, day) for row in content], dtype=bool)
    behavior, actions, counts = behavior_state(tables, ids)
    pop = np.array([counts[cid] for cid in ids], dtype=float) / max(counts.values(), default=1)
    tie = np.array([sha256(f"streaming-v1/{cid}".encode()).hexdigest() for cid in ids])
    rows = []
    for pid, email in tables["PROFILE"]:
        profile = (pid, email)
        weights = behavior[profile].copy()
        excluded = set(weights)
        for cid, action in actions[profile].items():
            weights[cid] = weights.get(cid, 0) + SIGNAL[action]
            if action in ("Watch", "Dismiss"):
                excluded.add(cid)

        scores = pop
        reason = "ML v1 | Cold start: historical watch popularity; stable tie break"
        if weights:
            positions = [index[cid] for cid in weights]
            vector = features[positions].T @ np.fromiter(weights.values(), dtype=float)
            norm = np.linalg.norm(vector)
            if norm > 1e-12:
                similarity = np.clip(features @ (vector / norm), -1, 1)
                scores = 0.85 * (similarity + 1) / 2 + 0.15 * pop
                signal = "behavior and recommendation feedback" if actions[profile] else "watch and rating history"
                reason = f"ML v1 | Description and genre match to {signal}"

        candidates = np.flatnonzero(released & ~np.isin(ids, list(excluded)))
        ranked = candidates[np.lexsort((tie[candidates], -scores[candidates]))][:k]
        for pos in ranked:
            rows.append(dict(Profile_Id=pid, Email=email, Content_Id=int(ids[pos]),
                             Rec_Score=round(float(scores[pos]), 4), Rec_Reason=reason))
    return rows
