"""Read-only snapshot of the database used by every intelligence service.

Loading once into plain dataclasses keeps the algorithms pure and easy to test:
tests can build a Snapshot by hand without touching a database.
"""

from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date

import pandas as pd
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import (
    ConsumptionRecord,
    Facility,
    InventoryBatch,
    Medicine,
    Shipment,
    StockPolicy,
    Supplier,
    SupplierMedicine,
    TransportLink,
)


@dataclass(frozen=True)
class BatchInfo:
    batch_number: str
    quantity: int
    expiry_date: date
    unit_cost: float = 0.0


@dataclass(frozen=True)
class ShipmentInfo:
    reference: str
    quantity: int
    expected_arrival_date: date
    status: str
    supplier_code: str = ""


@dataclass(frozen=True)
class OfferInfo:
    supplier_code: str
    supplier_name: str
    reliability: float
    lead_time_days: int
    minimum_order_quantity: int
    unit_price: float


@dataclass(frozen=True, eq=False)
class PairData:
    facility_code: str
    facility_name: str
    medicine_code: str
    medicine_name: str
    unit: str
    safety_stock: int
    reorder_level: int
    batches: tuple[BatchInfo, ...]
    shipments: tuple[ShipmentInfo, ...]
    consumption: pd.Series  # daily quantities, DatetimeIndex


@dataclass(eq=False)
class Snapshot:
    as_of: date
    pairs: dict[tuple[str, str], PairData]
    transport_days: dict[tuple[str, str], int] = field(default_factory=dict)
    offers: dict[str, tuple[OfferInfo, ...]] = field(default_factory=dict)


def load_snapshot(session: Session, as_of: date | None = None) -> Snapshot:
    """Load facilities, stock, history, shipments, suppliers and transport times.

    Consumption on or after `as_of` is ignored (the forecast only sees the past).
    Pairs without a stock policy fall back to the medicine's network defaults.
    """
    as_of = as_of or date.today()
    facilities = {f.id: f for f in session.scalars(select(Facility))}
    medicines = {m.id: m for m in session.scalars(select(Medicine))}
    suppliers = {s.id: s for s in session.scalars(select(Supplier))}
    policies = {(p.facility_id, p.medicine_id): p for p in session.scalars(select(StockPolicy))}

    batches: dict[tuple[int, int], list[BatchInfo]] = defaultdict(list)
    for b in session.scalars(select(InventoryBatch).order_by(InventoryBatch.expiry_date, InventoryBatch.batch_number)):
        batches[(b.facility_id, b.medicine_id)].append(
            BatchInfo(b.batch_number, b.quantity_available, b.expiry_date, b.unit_cost))

    shipments: dict[tuple[int, int], list[ShipmentInfo]] = defaultdict(list)
    for s in session.scalars(select(Shipment).order_by(Shipment.expected_arrival_date, Shipment.reference)):
        shipments[(s.facility_id, s.medicine_id)].append(ShipmentInfo(
            s.reference, s.quantity, s.expected_arrival_date, s.status, suppliers[s.supplier_id].code))

    rows = session.execute(
        select(ConsumptionRecord.facility_id, ConsumptionRecord.medicine_id,
               ConsumptionRecord.consumption_date, ConsumptionRecord.quantity_consumed)
        .where(ConsumptionRecord.consumption_date < as_of)).all()
    frame = pd.DataFrame([tuple(r) for r in rows],
                         columns=["facility_id", "medicine_id", "day", "quantity"])
    series: dict[tuple[int, int], pd.Series] = {}
    if not frame.empty:
        frame["day"] = pd.to_datetime(frame["day"])
        for key, group in frame.groupby(["facility_id", "medicine_id"]):
            ordered = group.sort_values("day")
            series[(int(key[0]), int(key[1]))] = pd.Series(
                ordered["quantity"].to_numpy(dtype=float), index=pd.DatetimeIndex(ordered["day"]))

    keys = sorted(set(policies) | set(batches) | set(series),
                  key=lambda k: (facilities[k[0]].code, medicines[k[1]].code))
    pairs: dict[tuple[str, str], PairData] = {}
    for fid, mid in keys:
        facility, medicine = facilities[fid], medicines[mid]
        policy = policies.get((fid, mid))
        pairs[(facility.code, medicine.code)] = PairData(
            facility_code=facility.code, facility_name=facility.name,
            medicine_code=medicine.code, medicine_name=medicine.name, unit=medicine.unit,
            safety_stock=policy.safety_stock if policy else medicine.safety_stock,
            reorder_level=policy.reorder_level if policy else medicine.min_stock_threshold,
            batches=tuple(batches.get((fid, mid), ())),
            shipments=tuple(shipments.get((fid, mid), ())),
            consumption=series.get((fid, mid), pd.Series(dtype=float)),
        )

    transport = {(facilities[t.from_facility_id].code, facilities[t.to_facility_id].code): t.transport_days
                 for t in session.scalars(select(TransportLink))}

    offers: dict[str, list[OfferInfo]] = defaultdict(list)
    for o in session.scalars(select(SupplierMedicine)):
        supplier = suppliers[o.supplier_id]
        offers[medicines[o.medicine_id].code].append(OfferInfo(
            supplier.code, supplier.name, supplier.reliability_score,
            o.lead_time_days, o.minimum_order_quantity, o.unit_price))
    return Snapshot(
        as_of=as_of, pairs=pairs, transport_days=transport,
        offers={code: tuple(sorted(items, key=lambda x: x.supplier_code)) for code, items in offers.items()})
