from datetime import timedelta

import pytest
from sqlalchemy import func, select

from app.db.init_db import init_db
from app.db.session import build_engine, get_session_factory
from app.models import (
    ConsumptionRecord, Facility, InventoryBatch, Medicine, Shipment, StockPolicy,
    Supplier, SupplierMedicine, TransportLink,
)
from app.seed.catalog import FACILITIES, HISTORY_DAYS, MEDICINES
from app.seed.generator import generate_dataset
from app.seed.validation import dataset_fingerprint, validate_dataset

EXPECTED_PAIRS = sum(1 for f in FACILITIES for m in MEDICINES if f.formulary_level >= m.level)


def count(session, model) -> int:
    return session.scalar(select(func.count()).select_from(model))


def test_minimum_dataset_counts(seeded_session):
    assert count(seeded_session, Facility) >= 8
    assert count(seeded_session, Medicine) >= 20
    assert count(seeded_session, Supplier) >= 5
    assert count(seeded_session, SupplierMedicine) >= 20
    assert count(seeded_session, TransportLink) == 8 * 7
    assert count(seeded_session, StockPolicy) == EXPECTED_PAIRS
    assert count(seeded_session, Shipment) >= 5


def test_exactly_90_days_per_facility_medicine_pair(seeded_session, as_of):
    pairs = seeded_session.execute(
        select(ConsumptionRecord.facility_id, ConsumptionRecord.medicine_id,
               func.count(), func.min(ConsumptionRecord.consumption_date),
               func.max(ConsumptionRecord.consumption_date))
        .group_by(ConsumptionRecord.facility_id, ConsumptionRecord.medicine_id)).all()
    assert len(pairs) == EXPECTED_PAIRS
    for _, _, rows, first, last in pairs:
        assert rows == HISTORY_DAYS == 90
        assert first == as_of - timedelta(days=90)
        assert last == as_of - timedelta(days=1)
    assert count(seeded_session, ConsumptionRecord) == EXPECTED_PAIRS * 90


def test_consumption_is_nonnegative_and_varies(seeded_session):
    low, high = seeded_session.execute(
        select(func.min(ConsumptionRecord.quantity_consumed), func.max(ConsumptionRecord.quantity_consumed))).one()
    assert low >= 0 and high > 50


def test_batches_have_valid_quantities_and_dates(seeded_session, as_of):
    for batch in seeded_session.scalars(select(InventoryBatch)):
        assert batch.quantity_available >= 0
        assert batch.unit_cost >= 0
        assert batch.manufacturing_date < batch.expiry_date
        assert batch.expiry_date > as_of
        assert batch.manufacturing_date <= as_of


def test_batch_numbers_are_unique(seeded_session):
    numbers = list(seeded_session.scalars(select(InventoryBatch.batch_number)))
    assert len(numbers) == len(set(numbers))


def test_every_pair_has_multiple_batches_with_different_expiries(seeded_session):
    rows = seeded_session.execute(
        select(InventoryBatch.facility_id, InventoryBatch.medicine_id,
               func.count(), func.count(func.distinct(InventoryBatch.expiry_date)))
        .group_by(InventoryBatch.facility_id, InventoryBatch.medicine_id)).all()
    assert len(rows) == EXPECTED_PAIRS
    assert all(batches >= 2 and expiries >= 2 for _, _, batches, expiries in rows)


def test_some_batches_are_near_expiry(seeded_session, as_of):
    near = seeded_session.scalar(
        select(func.count()).select_from(InventoryBatch)
        .where(InventoryBatch.expiry_date <= as_of + timedelta(days=45)))
    assert near >= 5


def test_policies_and_supplier_terms_vary_and_are_valid(seeded_session):
    for policy in seeded_session.scalars(select(StockPolicy)):
        assert 0 <= policy.safety_stock <= policy.reorder_level
    offers = list(seeded_session.scalars(select(SupplierMedicine)))
    assert len({o.lead_time_days for o in offers}) >= 5
    assert len({round(o.unit_price, 4) for o in offers}) > 20
    assert all(o.lead_time_days > 0 and o.minimum_order_quantity > 0 for o in offers)
    medicines_with_offers = {o.medicine_id for o in offers}
    assert len(medicines_with_offers) == count(seeded_session, Medicine)


def test_validate_dataset_reports_no_problems(seeded_session, as_of):
    assert validate_dataset(seeded_session, as_of) == []


def _fresh_fingerprint(seed, as_of):
    engine = build_engine("sqlite://")
    init_db(engine)
    with get_session_factory(engine)() as session:
        generate_dataset(session, seed=seed, as_of=as_of)
        return dataset_fingerprint(session)


def test_same_seed_gives_identical_dataset(as_of):
    assert _fresh_fingerprint(42, as_of) == _fresh_fingerprint(42, as_of)


def test_different_seed_gives_different_dataset(as_of):
    assert _fresh_fingerprint(42, as_of) != _fresh_fingerprint(43, as_of)


def test_seeding_a_non_empty_database_is_refused(empty_session, as_of):
    generate_dataset(empty_session, seed=1, as_of=as_of)
    with pytest.raises(ValueError):
        generate_dataset(empty_session, seed=1, as_of=as_of)
