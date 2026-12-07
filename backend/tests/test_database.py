from datetime import date

import pytest
from sqlalchemy import inspect, text
from sqlalchemy.exc import IntegrityError

from app.core.config import DEFAULT_DB_PATH
from app.db.init_db import init_db, reset_db
from app.db.session import build_engine, get_session_factory
from app.models import ConsumptionRecord, Facility, InventoryBatch, Medicine

EXPECTED_TABLES = {
    "facilities", "medicines", "inventory_batches", "consumption_records",
    "suppliers", "supplier_medicines", "shipments", "stock_policies", "transport_links",
}


def make_facility(code="FAC-T1", name="Test Facility") -> Facility:
    return Facility(code=code, name=name, facility_type="clinic", address="Nowhere", storage_capacity=100)


def make_medicine(code="MED-T1", name="Test Medicine") -> Medicine:
    return Medicine(code=code, name=name, generic_name="Test", category="Test", unit="tablet",
                    min_stock_threshold=20, safety_stock=10, standard_daily_consumption=2.0)


def make_batch(facility, medicine, number="LOT-T1", quantity=10, expiry=date(2027, 1, 1)) -> InventoryBatch:
    return InventoryBatch(facility=facility, medicine=medicine, batch_number=number,
                          quantity_available=quantity, manufacturing_date=date(2025, 1, 1),
                          expiry_date=expiry, unit_cost=1.0)


def test_init_db_creates_all_tables(empty_session):
    assert EXPECTED_TABLES <= set(inspect(empty_session.get_bind()).get_table_names())


def test_init_db_is_safe_to_repeat():
    engine = build_engine("sqlite://")
    init_db(engine)
    init_db(engine)
    reset_db(engine)
    assert EXPECTED_TABLES <= set(inspect(engine).get_table_names())


def test_default_database_lives_in_backend_data_folder():
    assert DEFAULT_DB_PATH.parent.name == "data"
    assert DEFAULT_DB_PATH.parent.parent.name == "backend"


def test_foreign_keys_are_enforced(empty_session):
    assert empty_session.execute(text("PRAGMA foreign_keys")).scalar() == 1
    empty_session.add(InventoryBatch(facility_id=999, medicine_id=999, batch_number="BAD",
                                     quantity_available=1, manufacturing_date=date(2025, 1, 1),
                                     expiry_date=date(2026, 1, 1), unit_cost=1.0))
    with pytest.raises(IntegrityError):
        empty_session.commit()


def test_negative_quantity_is_rejected(empty_session):
    empty_session.add(make_batch(make_facility(), make_medicine(), quantity=-5))
    with pytest.raises(IntegrityError):
        empty_session.commit()


def test_expiry_before_manufacture_is_rejected(empty_session):
    empty_session.add(make_batch(make_facility(), make_medicine(), expiry=date(2024, 1, 1)))
    with pytest.raises(IntegrityError):
        empty_session.commit()


def test_duplicate_batch_number_is_rejected(empty_session):
    facility, medicine = make_facility(), make_medicine()
    empty_session.add_all([make_batch(facility, medicine, "LOT-DUP"), make_batch(facility, medicine, "LOT-DUP")])
    with pytest.raises(IntegrityError):
        empty_session.commit()


def test_duplicate_consumption_day_is_rejected(empty_session):
    facility, medicine = make_facility(), make_medicine()
    empty_session.add_all([
        ConsumptionRecord(facility=facility, medicine=medicine, consumption_date=date(2026, 1, 1), quantity_consumed=3),
        ConsumptionRecord(facility=facility, medicine=medicine, consumption_date=date(2026, 1, 1), quantity_consumed=4),
    ])
    with pytest.raises(IntegrityError):
        empty_session.commit()


def test_invalid_facility_type_is_rejected(empty_session):
    facility = make_facility()
    facility.facility_type = "spaceship"
    empty_session.add(facility)
    with pytest.raises(IntegrityError):
        empty_session.commit()
