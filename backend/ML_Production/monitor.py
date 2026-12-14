"""Poll SQL for pending recommendation work."""
import argparse
import logging
import time
from datetime import datetime, time as local_time, timedelta

if __package__:
    from . import database as db, pipeline
else:
    import database as db
    import pipeline


def monitor(interval=60, k=5, publish_to_db=False, engine=None):
    if interval <= 0:
        raise ValueError("interval must be positive")
    pipeline.validate_k(k)
    with db.use_engine(engine) as engine:
        while True:
            delay = interval
            try:
                result = pipeline.run_pipeline(k=k, publish_to_db=publish_to_db, engine=engine)
                logging.info("%s", result)
                if result.get("reason") == "already_published":
                    now = pipeline.now()
                    midnight = datetime.combine(now.date() + timedelta(days=1), local_time.min, pipeline.TIMEZONE)
                    delay = max(1, midnight.timestamp() - now.timestamp())
            except Exception:
                logging.exception("Recommendation run failed. Retrying after the poll interval.")
            time.sleep(delay)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--interval", type=int, default=60, help="Seconds between SQL checks")
    parser.add_argument("--top-k", type=int, default=5)
    parser.add_argument("--publish", action="store_true", help="Commit eligible batches to MySQL")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    try:
        monitor(args.interval, args.top_k, args.publish)
    except KeyboardInterrupt:
        pass
