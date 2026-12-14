"""Application adapter for the production recommendation module."""
from threading import Lock
from database import engine
from ML_Production import run_ml_pipeline as production_run

_pipeline_lock = Lock()


def run_ml_pipeline(*, publish=False):
    if not _pipeline_lock.acquire(blocking=False):
        return {'status': 'busy', 'reason': 'pipeline_running'}
    try:
        return production_run(top_k=5, publish_to_db=publish, force=not publish, engine=engine)
    finally:
        _pipeline_lock.release()
