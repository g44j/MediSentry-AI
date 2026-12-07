from datetime import date

from sqlalchemy import func, select

from app.models import (
    ConsumptionRecord, Facility, InventoryBatch, Medicine, Shipment, Supplier, SupplierMedicine,
)
from tests.test_database import make_batch, make_facility, make_medicine


def test_batch_links_both_ways(empty_session):
    facility, medicine = make_facility(), make_medicine()
    batch = make_batch(facility, medicine)
    empty_session.add(batch)
    empty_session.commit()
    assert batch.facility.name == "Test Facility"
    assert batch.medicine.code == "MED-T1"
    assert facility.inventory_batches == [batch]
    assert medicine.inventory_batches == [batch]


def test_consumption_links_both_ways(empty_session):
    facility, medicine = make_facility(), make_medicine()
    record = ConsumptionRecord(facility=facility, medicine=medicine,
                               consumption_date=date(2026, 1, 1), quantity_consumed=5)
    empty_session.add(record)
    empty_session.commit()
    assert facility.consumption_records[0].quantity_consumed == 5
    assert medicine.consumption_records[0].facility is facility


def test_supplier_offer_and_shipment_links(empty_session):
    facility, medicine = make_facility(), make_medicine()
    supplier = Supplier(code="SUP-T1", name="Test Supplier", contact_name="X", contact_email="x@test.example",
                        contact_phone="000", location="Nowhere", reliability_score=0.9)
    offer = SupplierMedicine(supplier=supplier, medicine=medicine, lead_time_days=5,
                             minimum_order_quantity=100, unit_price=0.5)
    shipment = Shipment(reference="SHP-T1", facility=facility, medicine=medicine, supplier=supplier,
                        quantity=200, expected_arrival_date=date(2026, 2, 1), status="in_transit")
    empty_session.add_all([offer, shipment])
    empty_session.commit()
    assert supplier.offers[0].medicine is medicine
    assert medicine.supplier_offers[0].lead_time_days == 5
    assert facility.shipments[0].supplier.name == "Test Supplier"


def test_deleting_facility_removes_its_batches(empty_session):
    facility, medicine = make_facility(), make_medicine()
    empty_session.add(make_batch(facility, medicine))
    empty_session.commit()
    empty_session.delete(facility)
    empty_session.commit()
    assert empty_session.scalar(select(func.count()).select_from(InventoryBatch)) == 0
    assert empty_session.scalar(select(func.count()).select_from(Medicine)) == 1


def test_seeded_relationships_work(seeded_session):
    facility = seeded_session.scalars(select(Facility).where(Facility.code == "FAC-001")).one()
    assert len(facility.inventory_batches) > 20
    assert all(b.facility is facility for b in facility.inventory_batches)
    assert len(facility.consumption_records) == len(facility.stock_policies) * 90
