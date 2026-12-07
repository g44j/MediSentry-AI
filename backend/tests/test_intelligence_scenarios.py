"""Demonstration scenarios A-G, discovered from the Milestone 2 seed data (nothing hardcoded)."""

from datetime import date

import pytest
from sqlalchemy import func, select

from app.models import InventoryBatch, Shipment
from app.schemas.intelligence import RiskLevel
from app.services.config import DEFAULT_CONFIG
from app.services.engine import analyze, analyze_snapshot
from app.services.redistribution import evaluate_transfer
from app.services.snapshot import load_snapshot
from app.services.stockout import assess_all
from tests.conftest import AS_OF


@pytest.fixture(scope="module")
def snapshot(seeded_session):
    return load_snapshot(seeded_session, as_of=AS_OF)


@pytest.fixture(scope="module")
def assessments(snapshot):
    return assess_all(snapshot)


@pytest.fixture(scope="module")
def report(snapshot):
    return analyze_snapshot(snapshot)


def stock(report, fac, med):
    return next(a for a in report.stockout if (a.facility_code, a.medicine_code) == (fac, med))


def outcome(report, fac, med):
    return next(o for o in report.redistribution if (o.recipient_code, o.medicine_code) == (fac, med))


def batch(report, fac, med, number):
    return next(b for b in report.expiry.batches
                if (b.facility_code, b.medicine_code, b.batch_number) == (fac, med, number))


def test_a_eastfield_amoxicillin_stockout_risk(report):
    a = stock(report, "FAC-005", "MED-001")
    assert a.current_stock == 360
    assert 5.0 <= a.days_of_cover_without_incoming <= 8.0  # approximately 6 days
    assert a.incoming_shipments == [] and a.incoming_stock == 0
    assert a.risk_level == RiskLevel.CRITICAL
    assert "no incoming shipment" in a.explanation
    assert a.shortage_to_reorder_level > 0
    o = outcome(report, "FAC-005", "MED-001")
    assert o.status == "fully_addressed" and o.transfers  # a safe donor exists


def test_b_riverside_is_a_safe_donor_with_large_surplus(snapshot, assessments, report):
    a = stock(report, "FAC-001", "MED-001")
    assert a.current_stock - a.safety_stock > 5000
    assert a.risk_level == RiskLevel.LOW and a.shortage_to_reorder_level == 0
    ev = evaluate_transfer(snapshot, assessments, "FAC-001", "FAC-005", "MED-001", need=900)
    assert ev.quantity == 900
    assert ev.donor_min_projected >= a.safety_stock
    assert ev.donor_stock_after >= a.safety_stock
    assert any(f.facility_code == "FAC-001" for f in outcome(report, "FAC-005", "MED-001").feasible_donors)


def test_c_harbor_city_metformin_near_expiry_to_southvale(snapshot, assessments, report):
    near = batch(report, "FAC-006", "MED-004", "LOT-006-004-01")
    assert near.days_to_expiry == 20
    assert 500 < near.quantity_at_risk < 1000  # FEFO use cannot consume the whole 5,000-unit batch
    assert near.redistributable is True
    ev = evaluate_transfer(snapshot, assessments, "FAC-006", "FAC-008", "MED-004")
    assert ev.transport_days == 2
    assert ev.quantity > 0
    first = ev.lines[0]
    assert first.batch.batch_number == "LOT-006-004-01"  # FEFO picks the near-expiry batch first
    assert first.days_to_expiry_at_arrival == 18  # 20 days minus 2 days transport
    assert ev.rescued == pytest.approx(near.quantity_at_risk, rel=0.01)
    southvale = outcome(report, "FAC-008", "MED-004")
    assert southvale.shortage > 0
    assert any(f.facility_code == "FAC-006" and f.transport_days == 2 for f in southvale.feasible_donors)


def test_d_hillcrest_ors_two_day_batch_is_never_transferred(snapshot, assessments, report):
    near = batch(report, "FAC-004", "MED-003", "LOT-004-003-01")
    assert near.days_to_expiry == 2 and near.redistributable is False
    assert "cannot safely be redistributed" in near.redistribution_note
    ev = evaluate_transfer(snapshot, assessments, "FAC-004", "FAC-008", "MED-003", need=300)
    assert "LOT-004-003-01" not in [l.batch.batch_number for l in ev.lines]
    assert any(r.batch_number == "LOT-004-003-01" for r in ev.rejected_batches)
    used = [b.batch_number for o in report.redistribution for t in o.transfers for b in t.batches]
    assert "LOT-004-003-01" not in used


def test_e_lakeview_apparent_surplus_is_not_safe_to_donate(snapshot, assessments, report):
    a = stock(report, "FAC-003", "MED-001")
    assert a.current_stock == 1200 and a.safety_stock == 1150
    assert a.risk_level in (RiskLevel.HIGH, RiskLevel.CRITICAL, RiskLevel.MEDIUM)
    assert a.current_stock - a.safety_stock < a.average_daily_demand  # under one day of demand
    ev = evaluate_transfer(snapshot, assessments, "FAC-003", "FAC-005", "MED-001", need=500)
    assert ev.quantity == 0 and "safety stock of 1,150" in ev.rejection_reason
    assert not [t for o in report.redistribution for t in o.transfers
                if t.donor_code == "FAC-003" and t.medicine_code == "MED-001"]


def test_f_westbrook_enoxaparin_needs_procurement(report):
    o = outcome(report, "FAC-007", "MED-015")
    assert o.status == "not_feasible" and o.total_transferred == 0
    assert o.remaining_shortage == o.shortage > 0
    assert {d.facility_code for d in o.rejected_donors} == {"FAC-001", "FAC-002", "FAC-006"}
    assert "Redistribution is not feasible" in o.explanation
    rec = next(p for p in report.procurement if (p.facility_code, p.medicine_code) == ("FAC-007", "MED-015"))
    assert rec.shortage_after_redistribution == o.shortage
    assert rec.order_quantity >= rec.quantity_needed > o.shortage
    assert rec.supplier_code and rec.estimated_cost > 0
    assert rec.order_quantity % next(s.minimum_order_quantity for s in rec.options
                                     if s.supplier_code == rec.supplier_code) == 0
    assert "procurement is required" in rec.explanation


def test_g_harbor_city_ceftriaxone_counts_the_incoming_shipment(report):
    a = stock(report, "FAC-006", "MED-008")
    assert len(a.incoming_shipments) == 1 and a.incoming_stock == 1200
    assert (a.incoming_shipments[0].effective_arrival_date - a.as_of).days == 6
    assert a.days_of_cover_without_incoming < 13  # without the shipment: about 12 days
    assert a.days_until_stockout > a.days_of_cover_without_incoming + 15  # shipment clearly counted
    assert "incoming shipment" in a.explanation


def test_every_transfer_protects_donor_safety_stock_and_batch_shelf_life(report):
    assert report.summary["transfers_recommended"] > 5
    for o in report.redistribution:
        for t in o.transfers:
            assert t.donor_stock_after >= t.donor_safety_stock
            assert t.donor_min_projected_stock >= t.donor_safety_stock - 1e-6
            assert t.requires_human_approval is True
            assert t.quantity == sum(b.quantity for b in t.batches) > 0
            for b in t.batches:
                assert b.days_to_expiry_at_arrival >= DEFAULT_CONFIG.min_shelf_life_at_arrival_days
    for o in report.redistribution:
        assert o.total_transferred <= o.shortage
        assert o.remaining_shortage == o.shortage - o.total_transferred


def test_no_donor_is_promised_more_than_it_holds(report):
    sent = {}
    for o in report.redistribution:
        for t in o.transfers:
            for b in t.batches:
                key = (t.donor_code, t.medicine_code, b.batch_number)
                sent[key] = sent.get(key, 0) + b.quantity
    held = {(b.facility_code, b.medicine_code, b.batch_number): b.quantity for b in report.expiry.batches}
    assert all(quantity <= held[key] for key, quantity in sent.items())


def test_every_result_has_a_grounded_explanation(report):
    assert all(a.explanation for a in report.stockout)
    assert all(b.explanation for b in report.expiry.batches)
    assert all(o.explanation for o in report.redistribution)
    assert all(p.explanation for p in report.procurement)
    assert all(t.explanation for o in report.redistribution for t in o.transfers)


def test_analysis_is_deterministic(snapshot):
    assert analyze_snapshot(snapshot).model_dump_json() == analyze_snapshot(snapshot).model_dump_json()


def test_analysis_never_changes_the_database(seeded_session):
    def totals():
        return (seeded_session.scalar(select(func.sum(InventoryBatch.quantity_available))),
                seeded_session.scalar(select(func.count()).select_from(InventoryBatch)),
                seeded_session.scalar(select(func.count()).select_from(Shipment)))
    before = totals()
    analyze(seeded_session, as_of=AS_OF)
    assert totals() == before
    assert not seeded_session.dirty and not seeded_session.new


def test_summary_counts_match_the_lists(report):
    s = report.summary
    assert s["pairs_analysed"] == len(report.stockout) == 152
    assert sum(s[f"risk_{k}"] for k in ("critical", "high", "medium", "low", "unknown")) == 152
    assert s["shortages"] == len(report.redistribution)
    assert s["procurement_recommendations"] == len(report.procurement)
    assert len(report.procurement) == sum(o.remaining_shortage > 0 for o in report.redistribution)


def test_rescue_sentence_only_appears_when_units_are_actually_rescued(report):
    for o in report.redistribution:
        for tr in o.transfers:
            assert ("would otherwise expire" in tr.explanation) == (round(tr.expiry_units_rescued) >= 1)
            assert " 0 of these units" not in tr.explanation
