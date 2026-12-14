"""Fingerprint the exact, ordered SQL inputs used to rank a batch."""
import hashlib
import json
import os
from datetime import date
from pathlib import Path
from tempfile import NamedTemporaryFile

if __package__:
    from .database import CATALOG_QUERIES, BEHAVIOR_QUERIES
else:
    from database import CATALOG_QUERIES, BEHAVIOR_QUERIES


def digest(rows):
    result = hashlib.sha256()
    for row in rows:
        result.update(json.dumps(row, default=str, ensure_ascii=False, allow_nan=False,
                                 separators=(",", ":")).encode("utf-8"))
        result.update(b"\n")
    return result.hexdigest()


def is_released(row, day):
    # An unknown release date cannot establish eligibility.
    return row.Release_Date is not None and date.fromisoformat(str(row.Release_Date)) <= day


def fingerprints(tables, day, k):
    catalog = {name: digest(tuple(row) for row in tables[name]) for name in CATALOG_QUERIES}
    catalog["feature_version"] = 1
    behavior = {name: digest(tuple(row) for row in tables[name]) for name in BEHAVIOR_QUERIES}
    # Time can make a title eligible while every physical SQL row stays the same.
    available = [row.Content_Id for row in tables["CONTENT"] if is_released(row, day)]
    behavior["released_content"] = digest(available)
    behavior["top_k"] = k
    return {"catalog": catalog, "behavior": behavior}


def detect_changes(previous, current):
    previous = previous or {}
    changes = {}
    for group, values in current.items():
        old = previous.get(group, {})
        changes[group] = sorted(key for key in values.keys() | old.keys()
                                if values.get(key) != old.get(key))
    action = "skip"
    if changes["catalog"]:
        action = "retrain"
    elif changes["behavior"]:
        action = "refresh"
    return {"action": action, "catalog_changes": changes["catalog"], "behavior_changes": changes["behavior"]}


def read_checkpoint(path):
    try:
        with Path(path).open(encoding="utf-8") as stream:
            value = json.load(stream)
        if isinstance(value, dict) and value.get("version") == 1:
            fingerprints = value.get("fingerprints")
            if (isinstance(fingerprints, dict)
                    and all(isinstance(fingerprints.get(key), dict) for key in ("catalog", "behavior"))
                    and isinstance(value.get("batch"), dict)
                    and isinstance(value.get("publication"), dict)):
                return value
    except (FileNotFoundError, ValueError, UnicodeError):
        pass
    return {}


def atomic_write(path, writer):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent, delete=False) as stream:
        tmp = Path(stream.name)
    try:
        with tmp.open("wb") as stream:
            writer(stream)
            stream.flush()
            os.fsync(stream.fileno())
        tmp.replace(path)
    finally:
        tmp.unlink(missing_ok=True)
