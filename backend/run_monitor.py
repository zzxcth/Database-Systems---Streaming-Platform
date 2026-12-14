"""Optional monitor using the same database configuration as Flask."""
import argparse
import logging
from database import engine
from ML_Production.monitor import monitor

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--interval', type=int, default=60)
    parser.add_argument('--publish', action='store_true', help='Allow publication to shared MySQL')
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format='%(asctime)s %(levelname)s %(message)s')
    try:
        monitor(interval=args.interval, k=5, publish_to_db=args.publish, engine=engine)
    except KeyboardInterrupt:
        pass
