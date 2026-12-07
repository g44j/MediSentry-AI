"""Command-line entry point.  Usage (from the backend folder):

    python -m app.seed.run_seed --reset
    python -m app.seed.run_seed --reset --seed 7 --as-of 2026-06-01
"""

import argparse
from datetime import date

from app.core.config import get_settings
from app.db.init_db import init_db, reset_db
from app.db.session import get_engine, get_session_factory
from app.seed.generator import generate_dataset
from app.seed.validation import validate_dataset


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Seed the MediSentry AI database.")
    parser.add_argument("--reset", action="store_true", help="drop all tables and rebuild first")
    parser.add_argument("--seed", type=int, default=None, help="random seed (default: MEDISENTRY_SEED or 42)")
    parser.add_argument("--as-of", type=date.fromisoformat, default=None,
                        help="reference date YYYY-MM-DD (default: today)")
    args = parser.parse_args(argv)

    seed = args.seed if args.seed is not None else get_settings().seed
    as_of = args.as_of or date.today()
    engine = get_engine()
    reset_db(engine) if args.reset else init_db(engine)

    with get_session_factory(engine)() as session:
        try:
            summary = generate_dataset(session, seed=seed, as_of=as_of)
        except ValueError as error:
            print(f"ERROR: {error}")
            return 1
        problems = validate_dataset(session, as_of)

    print(f"Database: {engine.url.render_as_string(hide_password=True)}")
    for name, value in vars(summary).items():
        print(f"  {name:<20} {value}")
    if problems:
        print("DATA QUALITY PROBLEMS:")
        for problem in problems:
            print(f"  - {problem}")
        return 1
    print("Data quality checks passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
