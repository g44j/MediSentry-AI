"""Print an intelligence report for the real database (read-only).

Usage (from the backend folder):
    python -m app.services.run_analysis
    python -m app.services.run_analysis --as-of 2026-06-01 --all
"""

import argparse
from datetime import date

from app.db.session import get_engine, get_session_factory
from app.services.engine import analyze

SCENARIOS = (
    ("A  stockout risk", "FAC-005", "MED-001"),
    ("B  safe surplus", "FAC-001", "MED-001"),
    ("C  near-expiry donor", "FAC-006", "MED-004"),
    ("C  possible recipient", "FAC-008", "MED-004"),
    ("D  batch expiring in ~2 days", "FAC-004", "MED-003"),
    ("E  apparent surplus", "FAC-003", "MED-001"),
    ("F  network surplus insufficient", "FAC-007", "MED-015"),
    ("G  inbound shipment", "FAC-006", "MED-008"),
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run the MediSentry AI intelligence engine (read-only).")
    parser.add_argument("--as-of", type=date.fromisoformat, default=None, help="reference date YYYY-MM-DD (default: today)")
    parser.add_argument("--all", action="store_true", help="also print every recommendation")
    args = parser.parse_args(argv)

    with get_session_factory(get_engine())() as session:
        report = analyze(session, args.as_of)

    print(f"Analysis as of {report.as_of}")
    for key, value in report.summary.items():
        print(f"  {key:<30} {value}")

    print("\n=== Demonstration scenarios ===")
    for label, fac, med in SCENARIOS:
        a = next((x for x in report.stockout if (x.facility_code, x.medicine_code) == (fac, med)), None)
        print(f"\n[{label}] {fac} / {med}")
        if a is None:
            print("  (no data for this pair; was the database seeded?)")
            continue
        print("  " + a.explanation)
        o = next((x for x in report.redistribution if (x.recipient_code, x.medicine_code) == (fac, med)), None)
        if o:
            print("  REDISTRIBUTION: " + o.explanation)
            for t in o.transfers:
                print("  TRANSFER: " + t.explanation)
        for p in (x for x in report.procurement if (x.facility_code, x.medicine_code) == (fac, med)):
            print("  PROCUREMENT: " + p.explanation)
        for b in (x for x in report.expiry.batches
                  if (x.facility_code, x.medicine_code) == (fac, med) and x.days_to_expiry <= 30):
            print("  EXPIRY: " + b.explanation)

    if args.all:
        print("\n=== All transfer recommendations ===")
        for o in report.redistribution:
            for t in o.transfers:
                print("- " + t.explanation)
        print("\n=== All procurement recommendations ===")
        for p in report.procurement:
            print("- " + p.explanation)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
