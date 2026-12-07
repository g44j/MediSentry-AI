"""Checks that the DATA supports each demo story. No recommendations are computed here."""

from datetime import timedelta

from sqlalchemy import func, select

from app.models import (
    ConsumptionRecord, Facility, InventoryBatch, Medicine, Shipment, StockPolicy, TransportLink,
)


def on_hand(session, fac, med) -> int:
    return session.scalar(
        select(func.coalesce(func.sum(InventoryBatch.quantity_available), 0))
        .join(Facility, InventoryBatch.facility_id == Facility.id)
        .join(Medicine, InventoryBatch.medicine_id == Medicine.id)
        .where(Facility.code == fac, Medicine.code == med))


def avg_daily(session, fac, med) -> float:
    return session.scalar(
        select(func.avg(ConsumptionRecord.quantity_consumed))
        .join(Facility, ConsumptionRecord.facility_id == Facility.id)
        .join(Medicine, ConsumptionRecord.medicine_id == Medicine.id)
        .where(Facility.code == fac, Medicine.code == med))


def safety(session, fac, med) -> int:
    return session.scalar(
        select(StockPolicy.safety_stock)
        .join(Facility, StockPolicy.facility_id == Facility.id)
        .join(Medicine, StockPolicy.medicine_id == Medicine.id)
        .where(Facility.code == fac, Medicine.code == med))


def inbound(session, fac, med) -> list[Shipment]:
    return list(session.scalars(
        select(Shipment)
        .join(Facility, Shipment.facility_id == Facility.id)
        .join(Medicine, Shipment.medicine_id == Medicine.id)
        .where(Facility.code == fac, Medicine.code == med,
               Shipment.status.in_(("ordered", "in_transit", "delayed")))))


def transport_days(session, origin, destination) -> int:
    origin_id = session.scalar(select(Facility.id).where(Facility.code == origin))
    destination_id = session.scalar(select(Facility.id).where(Facility.code == destination))
    return session.scalar(
        select(TransportLink.transport_days)
        .where(TransportLink.from_facility_id == origin_id, TransportLink.to_facility_id == destination_id))


def test_a_facility_close_to_stockout_with_nothing_inbound(seeded_session):
    cover = on_hand(seeded_session, "FAC-005", "MED-001") / avg_daily(seeded_session, "FAC-005", "MED-001")
    assert cover < 10
    assert inbound(seeded_session, "FAC-005", "MED-001") == []


def test_b_another_facility_has_safe_surplus_of_the_same_medicine(seeded_session):
    stock = on_hand(seeded_session, "FAC-001", "MED-001")
    assert stock - safety(seeded_session, "FAC-001", "MED-001") > 5000
    assert stock / avg_daily(seeded_session, "FAC-001", "MED-001") > 30


def test_c_near_expiry_batch_exceeds_what_fefo_consumption_can_use(seeded_session, as_of):
    batch = seeded_session.scalars(
        select(InventoryBatch).join(Facility, InventoryBatch.facility_id == Facility.id)
        .join(Medicine, InventoryBatch.medicine_id == Medicine.id)
        .where(Facility.code == "FAC-006", Medicine.code == "MED-004")
        .order_by(InventoryBatch.expiry_date)).first()
    days_left = (batch.expiry_date - as_of).days
    assert days_left <= 30
    assert batch.quantity_available > avg_daily(seeded_session, "FAC-006", "MED-004") * days_left
    # a facility that is short of the same medicine can be reached before expiry
    recipient_cover = (on_hand(seeded_session, "FAC-008", "MED-004")
                       / avg_daily(seeded_session, "FAC-008", "MED-004"))
    assert recipient_cover < 10
    assert transport_days(seeded_session, "FAC-006", "FAC-008") < days_left


def test_c_some_batches_are_too_close_to_expiry_to_move(seeded_session, as_of):
    batch = seeded_session.scalars(
        select(InventoryBatch).join(Facility, InventoryBatch.facility_id == Facility.id)
        .join(Medicine, InventoryBatch.medicine_id == Medicine.id)
        .where(Facility.code == "FAC-004", Medicine.code == "MED-003")
        .order_by(InventoryBatch.expiry_date)).first()
    assert (batch.expiry_date - as_of) <= timedelta(days=3)
    assert batch.quantity_available > 0


def test_d_network_surplus_cannot_cover_one_facilitys_shortfall(seeded_session):
    recipient = "FAC-007"
    shortfall = (safety(seeded_session, recipient, "MED-015")
                 - on_hand(seeded_session, recipient, "MED-015"))
    assert shortfall > 0
    donors = ("FAC-001", "FAC-002", "FAC-006")
    surplus = sum(max(0, on_hand(seeded_session, d, "MED-015") - safety(seeded_session, d, "MED-015"))
                  for d in donors)
    assert 0 < surplus < shortfall
    assert inbound(seeded_session, recipient, "MED-015") == []


def test_e_apparent_surplus_that_would_breach_safety_stock(seeded_session):
    stock = on_hand(seeded_session, "FAC-003", "MED-001")
    assert stock > on_hand(seeded_session, "FAC-005", "MED-001")  # looks like plenty
    headroom = stock - safety(seeded_session, "FAC-003", "MED-001")
    assert 0 <= headroom < avg_daily(seeded_session, "FAC-003", "MED-001")  # under one day of use


def test_f_a_shipment_is_on_its_way_for_delay_simulations(seeded_session, as_of):
    shipments = inbound(seeded_session, "FAC-006", "MED-008")
    assert len(shipments) == 1
    assert shipments[0].status == "in_transit"
    assert shipments[0].expected_arrival_date == as_of + timedelta(days=6)


def test_transport_times_are_realistic(seeded_session):
    days = list(seeded_session.scalars(select(TransportLink.transport_days)))
    assert min(days) >= 1 and max(days) <= 5
    assert len(set(days)) >= 2
