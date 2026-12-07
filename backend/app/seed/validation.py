"""Data-quality checks and a content fingerprint for reproducibility tests."""

import hashlib
from datetime import date

from sqlalchemy import func, inspect, select, text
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
from app.seed.catalog import HISTORY_DAYS

# Fixed order so the fingerprint never depends on iteration order.
FINGERPRINT_MODELS = (
    Facility, Medicine, Supplier, SupplierMedicine, TransportLink,
    StockPolicy, InventoryBatch, ConsumptionRecord, Shipment,
)


def validate_dataset(session: Session, as_of: date) -> list[str]:
    """Return a list of human-readable problems. An empty list means the data is clean."""
    problems: list[str] = []

    if session.get_bind().dialect.name == "sqlite":
        broken = session.execute(text("PRAGMA foreign_key_check")).all()
        if broken:
            problems.append(f"{len(broken)} rows violate foreign keys")

    def count(statement) -> int:
        return int(session.scalar(statement) or 0)

    negative = count(select(func.count()).select_from(InventoryBatch)
                     .where(InventoryBatch.quantity_available < 0))
    if negative:
        problems.append(f"{negative} batches have negative quantity")

    bad_dates = count(select(func.count()).select_from(InventoryBatch)
                      .where(InventoryBatch.expiry_date <= InventoryBatch.manufacturing_date))
    if bad_dates:
        problems.append(f"{bad_dates} batches expire on or before manufacture")

    expired = count(select(func.count()).select_from(InventoryBatch)
                    .where(InventoryBatch.expiry_date <= as_of))
    if expired:
        problems.append(f"{expired} batches are already expired on {as_of}")

    duplicates = count(select(func.count()).select_from(
        select(InventoryBatch.batch_number).group_by(InventoryBatch.batch_number)
        .having(func.count() > 1).subquery()))
    if duplicates:
        problems.append(f"{duplicates} duplicate batch numbers")

    wrong_history = count(select(func.count()).select_from(
        select(ConsumptionRecord.facility_id, ConsumptionRecord.medicine_id)
        .group_by(ConsumptionRecord.facility_id, ConsumptionRecord.medicine_id)
        .having(func.count() != HISTORY_DAYS).subquery()))
    if wrong_history:
        problems.append(f"{wrong_history} facility-medicine pairs do not have {HISTORY_DAYS} days of history")

    return problems


def dataset_fingerprint(session: Session) -> str:
    """SHA-256 over every row of every table. Equal data gives equal fingerprints."""
    digest = hashlib.sha256()
    for model in FINGERPRINT_MODELS:
        keys = [attr.key for attr in inspect(model).column_attrs]
        digest.update(model.__tablename__.encode())
        for row in session.execute(select(model).order_by(model.id)).scalars():
            digest.update(repr([getattr(row, key) for key in keys]).encode())
    return digest.hexdigest()
