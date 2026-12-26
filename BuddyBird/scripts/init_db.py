"""Initialize or reset the BirdBuddy SQLite database.

Usage:
    python scripts/init_db.py            # create schema + seed if empty
    python scripts/init_db.py --reset    # wipe and reseed demo data
    python scripts/init_db.py --no-seed  # create empty schema only
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from backend.db import init_db
from config import DATABASE_PATH


def main() -> None:
    parser = argparse.ArgumentParser(description="Initialize BirdBuddy's database.")
    parser.add_argument("--reset", action="store_true", help="Drop all tables before recreating")
    parser.add_argument("--no-seed", action="store_true", help="Skip starter birds and sightings")
    args = parser.parse_args()

    path = init_db(seed=not args.no_seed, reset=args.reset)
    print(f"Database ready: {path}")


if __name__ == "__main__":
    main()
