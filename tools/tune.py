from __future__ import annotations

import argparse
import json
from pathlib import Path

from balloontrack.config import DetectorConfig
from balloontrack.recording import SessionStore
from balloontrack.tuning import tune_thresholds


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Offline session-grouped detector threshold search"
    )
    parser.add_argument("--data-dir", type=Path, default=Path("data"))
    parser.add_argument("--train", nargs="+", required=True, help="Training session IDs")
    parser.add_argument("--heldout", nargs="+", required=True, help="Disjoint held-out session IDs")
    parser.add_argument("--thresholds", nargs="+", type=int, default=[45, 60, 75, 90, 105])
    args = parser.parse_args()
    report = tune_thresholds(
        SessionStore(args.data_dir), args.train, args.heldout, args.thresholds, DetectorConfig()
    )
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
