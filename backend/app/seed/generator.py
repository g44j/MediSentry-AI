"""Reproducible simulated dataset generator.

Same seed + same as_of date => identical database contents.
"""

import itertools
import math
from dataclasses import dataclass
from datetime import date, timedelta

import numpy as np
from sqlalchemy import func, insert, select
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
from app.seed.catalog import (
    FACILITIES,
    HISTORY_DAYS,
    MEDICINES,
    SUPPLIERS,
    TRANSPORT_KM_PER_DAY,
    MedicineSpec,
)
from app.seed.scenarios import SCENARIO_LOOKUP, BatchSpec

DEFAULT_SEED = 42


@dataclass(frozen=True)
class SeedSummary:
    seed: int
    as_of: date
    facilities: int
    medicines: int
    suppliers: int
    supplier_offers: int
    transport_links: int
    stock_policies: int
    inventory_batches: int
    consumption_records: int
    shipments: int


def _haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    radius = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    d_phi = p2 - p1
    d_lambda = math.radians(lon2 - lon1)
    a = math.sin(d_phi / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(d_lambda / 2) ** 2
    return 2 * radius * math.asin(math.sqrt(a))


def _create_suppliers(session: Session) -> dict[str, Supplier]:
    suppliers = {}
    for spec in SUPPLIERS:
        supplier = Supplier(
            code=spec.code, name=spec.name, contact_name=spec.contact_name,
            contact_email=spec.contact_email, contact_phone=spec.contact_phone,
            location=spec.location, reliability_score=spec.reliability,
        )
        session.add(supplier)
        suppliers[spec.code] = supplier
    return suppliers


def _create_medicines(session: Session) -> dict[str, Medicine]:
    medicines = {}
    for spec in MEDICINES:
        medicine = Medicine(
            code=spec.code, name=spec.name, generic_name=spec.generic_name,
            category=spec.category, unit=spec.unit,
            min_stock_threshold=math.ceil(spec.std_daily * spec.reorder_days),
            safety_stock=math.ceil(spec.std_daily * spec.safety_days),
            standard_daily_consumption=spec.std_daily,
        )
        session.add(medicine)
        medicines[spec.code] = medicine
    return medicines


def _create_facilities(session: Session) -> dict[str, Facility]:
    facilities = {}
    for spec in FACILITIES:
        facility = Facility(
            code=spec.code, name=spec.name, facility_type=spec.facility_type,
            address=spec.address, latitude=spec.latitude, longitude=spec.longitude,
            storage_capacity=spec.storage_capacity,
        )
        session.add(facility)
        facilities[spec.code] = facility
    return facilities


def _create_transport_links(session: Session, facilities: dict[str, Facility]) -> None:
    for origin in FACILITIES:
        for destination in FACILITIES:
            if origin.code == destination.code:
                continue
            distance = round(
                _haversine_km(origin.latitude, origin.longitude,
                              destination.latitude, destination.longitude), 1)
            session.add(TransportLink(
                origin=facilities[origin.code], destination=facilities[destination.code],
                distance_km=distance,
                transport_days=max(1, math.ceil(distance / TRANSPORT_KM_PER_DAY)),
            ))


def _minimum_order_quantity(rng: np.random.Generator, unit_cost: float) -> int:
    if unit_cost < 0.5:
        options = (500, 1000, 2000)
    elif unit_cost < 3:
        options = (100, 200, 500)
    else:
        options = (10, 20, 50)
    return int(options[int(rng.integers(0, len(options)))])


def _create_supplier_offers(
    session: Session, seed: int,
    suppliers: dict[str, Supplier], medicines: dict[str, Medicine],
) -> dict[str, list[SupplierMedicine]]:
    """Every medicine is offered by three different suppliers."""
    offers: dict[str, list[SupplierMedicine]] = {}
    for index, spec in enumerate(MEDICINES):
        rng = np.random.default_rng([seed, 7000, index])
        offers[spec.code] = []
        for step in (0, 2, 4):
            sup = SUPPLIERS[(index + step) % len(SUPPLIERS)]
            offer = SupplierMedicine(
                supplier=suppliers[sup.code], medicine=medicines[spec.code],
                lead_time_days=sup.base_lead_days + int(rng.integers(0, 4)),
                minimum_order_quantity=_minimum_order_quantity(rng, spec.unit_cost),
                unit_price=round(spec.unit_cost * sup.price_factor * float(rng.uniform(0.97, 1.03)), 4),
            )
            session.add(offer)
            offers[spec.code].append(offer)
    return offers


def _daily_consumption(rng: np.random.Generator, mean_daily: float, dates: list[date]) -> list[int]:
    """Weekly pattern + gentle trend + random noise, never negative."""
    trend = float(rng.uniform(-0.05, 0.10))
    last = len(dates) - 1
    values = []
    for position, day in enumerate(dates):
        weekday_factor = 0.85 if day.weekday() >= 5 else 1.05
        level = mean_daily * weekday_factor * (1 + trend * position / last)
        if level < 30:
            quantity = int(rng.poisson(level))
        else:
            quantity = int(round(float(rng.normal(level, level * 0.10))))
        values.append(max(quantity, 0))
    return values


def _random_batch_specs(rng: np.random.Generator, mean_daily: float, spec: MedicineSpec) -> list[BatchSpec]:
    """Mix of healthy, tight and low stock, split over 2-4 batches with different expiries."""
    roll = float(rng.random())
    if roll < 0.70:
        cover_days = float(rng.uniform(40, 80))
    elif roll < 0.88:
        cover_days = float(rng.uniform(20, 38))
    else:
        cover_days = float(rng.uniform(6, 18))
    on_hand = max(int(round(mean_daily * cover_days)), 10)
    count = int(rng.integers(2, 5))
    weights = rng.dirichlet(np.full(count, 2.0))
    quantities = [max(int(round(float(w) * on_hand)), 1) for w in weights]
    remaining = sorted(float(v) for v in rng.uniform(60, spec.shelf_life_days * 0.9, size=count))
    if float(rng.random()) < 0.12:  # sometimes the oldest batch is close to expiry
        remaining[0] = float(rng.uniform(7, 45))
    return [BatchSpec(q, int(d)) for q, d in zip(quantities, remaining)]


def _create_facility_stock(
    session: Session, seed: int, as_of: date,
    facilities: dict[str, Facility], medicines: dict[str, Medicine],
    suppliers: dict[str, Supplier], offers: dict[str, list[SupplierMedicine]],
) -> None:
    history_start = as_of - timedelta(days=HISTORY_DAYS)
    dates = [history_start + timedelta(days=offset) for offset in range(HISTORY_DAYS)]
    consumption_rows: list[dict] = []
    shipment_numbers = itertools.count(1)

    for f_index, fspec in enumerate(FACILITIES, start=1):
        for m_index, mspec in enumerate(MEDICINES, start=1):
            if fspec.formulary_level < mspec.level:
                continue
            facility, medicine = facilities[fspec.code], medicines[mspec.code]
            rng = np.random.default_rng([seed, f_index, m_index])
            scenario = SCENARIO_LOOKUP.get((fspec.code, mspec.code))
            multiplier = float(rng.uniform(0.9, 1.1))
            mean_daily = (scenario.mean_daily if scenario
                          else mspec.std_daily * fspec.size_factor * multiplier)

            for day, quantity in zip(dates, _daily_consumption(rng, mean_daily, dates)):
                consumption_rows.append({
                    "facility_id": facility.id, "medicine_id": medicine.id,
                    "consumption_date": day, "quantity_consumed": quantity,
                })

            safety = (scenario.safety_stock if scenario and scenario.safety_stock is not None
                      else math.ceil(mean_daily * mspec.safety_days))
            reorder = (scenario.reorder_level if scenario and scenario.reorder_level is not None
                       else math.ceil(mean_daily * mspec.reorder_days))
            session.add(StockPolicy(facility=facility, medicine=medicine,
                                    safety_stock=safety, reorder_level=reorder))

            batch_specs = list(scenario.batches) if scenario else _random_batch_specs(rng, mean_daily, mspec)
            for sequence, bspec in enumerate(batch_specs, start=1):
                expiry = as_of + timedelta(days=bspec.days_to_expiry)
                session.add(InventoryBatch(
                    facility=facility, medicine=medicine,
                    batch_number=f"LOT-{fspec.code[-3:]}-{mspec.code[-3:]}-{sequence:02d}",
                    quantity_available=bspec.quantity,
                    manufacturing_date=expiry - timedelta(days=mspec.shelf_life_days),
                    expiry_date=expiry,
                    unit_cost=round(mspec.unit_cost * float(rng.uniform(0.95, 1.08)), 4),
                ))

            on_hand = sum(b.quantity for b in batch_specs)
            if scenario:
                for ship in scenario.shipments:
                    if not any(o.supplier.code == ship.supplier_code for o in offers[mspec.code]):
                        raise ValueError(f"{ship.supplier_code} does not supply {mspec.code}")
                    session.add(Shipment(
                        reference=f"SHP-{next(shipment_numbers):04d}",
                        facility=facility, medicine=medicine,
                        supplier=suppliers[ship.supplier_code], quantity=ship.quantity,
                        expected_arrival_date=as_of + timedelta(days=ship.days_until_arrival),
                        status=ship.status,
                    ))
            elif on_hand / mean_daily < mspec.reorder_days and float(rng.random()) < 0.7:
                offer = offers[mspec.code][int(rng.integers(0, len(offers[mspec.code])))]
                moq = offer.minimum_order_quantity
                quantity = math.ceil(max(moq, math.ceil(mean_daily * 30)) / moq) * moq
                session.add(Shipment(
                    reference=f"SHP-{next(shipment_numbers):04d}",
                    facility=facility, medicine=medicine, supplier=offer.supplier,
                    quantity=quantity,
                    expected_arrival_date=as_of + timedelta(days=int(rng.integers(1, offer.lead_time_days + 1))),
                    status="delayed" if float(rng.random()) < 0.15 else "in_transit",
                ))

    session.flush()
    session.execute(insert(ConsumptionRecord), consumption_rows)


def _count(session: Session, model) -> int:
    return int(session.scalar(select(func.count()).select_from(model)) or 0)


def generate_dataset(session: Session, *, seed: int = DEFAULT_SEED, as_of: date | None = None) -> SeedSummary:
    """Fill an EMPTY database with the simulated network. Commits on success."""
    if seed < 0:
        raise ValueError("seed must be zero or positive")
    if _count(session, Facility) > 0:
        raise ValueError("Database already contains data. Run with --reset to rebuild it.")
    as_of = as_of or date.today()

    try:
        suppliers = _create_suppliers(session)
        medicines = _create_medicines(session)
        facilities = _create_facilities(session)
        session.flush()
        _create_transport_links(session, facilities)
        offers = _create_supplier_offers(session, seed, suppliers, medicines)
        session.flush()
        _create_facility_stock(session, seed, as_of, facilities, medicines, suppliers, offers)
        session.commit()
    except Exception:
        session.rollback()
        raise

    return SeedSummary(
        seed=seed, as_of=as_of,
        facilities=_count(session, Facility), medicines=_count(session, Medicine),
        suppliers=_count(session, Supplier), supplier_offers=_count(session, SupplierMedicine),
        transport_links=_count(session, TransportLink), stock_policies=_count(session, StockPolicy),
        inventory_batches=_count(session, InventoryBatch),
        consumption_records=_count(session, ConsumptionRecord), shipments=_count(session, Shipment),
    )
