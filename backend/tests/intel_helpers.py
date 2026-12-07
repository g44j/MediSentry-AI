"""Builders for small hand-made snapshots with known answers."""

from datetime import date, timedelta

import pandas as pd

from app.services.snapshot import BatchInfo, OfferInfo, PairData, ShipmentInfo, Snapshot

AS_OF = date(2026, 6, 1)


def series(values, as_of: date = AS_OF) -> pd.Series:
    """Daily history ending the day before `as_of`."""
    index = pd.date_range(end=as_of - timedelta(days=1), periods=len(values), freq="D")
    return pd.Series(list(values), index=index, dtype=float)


def make_pair(fac="FAC-X", med="MED-X", *, demand=10.0, history_days=30, batches=((100, 365),),
              shipments=(), safety=0, reorder=0, unit="unit", unit_cost=2.0, consumption=None) -> PairData:
    """batches: (quantity, days_to_expiry); shipments: (quantity, days_until_arrival, status)."""
    history = consumption if consumption is not None else series([demand] * history_days)
    return PairData(
        facility_code=fac, facility_name=f"Facility {fac}", medicine_code=med, medicine_name=f"Medicine {med}",
        unit=unit, safety_stock=safety, reorder_level=reorder,
        batches=tuple(BatchInfo(f"{fac}-{med}-{i + 1:02d}", q, AS_OF + timedelta(days=d), unit_cost)
                      for i, (q, d) in enumerate(batches)),
        shipments=tuple(ShipmentInfo(f"SHP-{fac}-{i + 1}", q, AS_OF + timedelta(days=d), status, "SUP-1")
                        for i, (q, d, status) in enumerate(shipments)),
        consumption=history)


def make_snapshot(pairs, transport_days=1, offers=None, transport=None) -> Snapshot:
    """All facilities are linked to each other with `transport_days` unless `transport` is given."""
    by_key = {(p.facility_code, p.medicine_code): p for p in pairs}
    if transport is None:
        codes = sorted({p.facility_code for p in pairs})
        transport = {(a, b): transport_days for a in codes for b in codes if a != b}
    return Snapshot(as_of=AS_OF, pairs=by_key, transport_days=transport, offers=offers or {})


def offer(code="SUP-1", *, lead=5, reliability=0.9, price=1.0, moq=10) -> OfferInfo:
    return OfferInfo(code, f"Supplier {code}", reliability, lead, moq, price)
