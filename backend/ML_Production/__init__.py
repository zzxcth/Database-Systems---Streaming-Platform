"""Public API. Load the service only on use so -m pipeline runs once."""

__all__ = [
    "get_recommendations",
    "run_ml_pipeline",
    "get_pipeline_status",
    "check_data_changes",
]


def __getattr__(name):
    if name not in __all__:
        raise AttributeError(name)
    from . import ml_service
    return getattr(ml_service, name)
