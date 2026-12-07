from datetime import timedelta

import pytest

from app.schemas.intelligence import RedistributionOutcome
from app.services.procurement import plan_procurement, rank_suppliers, round_up_to_multiple
from app.services.redistribution import plan_redistribution
from app.services.stockout import assess_all, assess_pair
from tests.intel_helpers import AS_OF, make_pair, make_snapshot, offer


def test_round_up_to_multiple():
    assert round_up_to_multiple(417, 10) == 420
    assert round_up_to_multiple(420, 10) == 420
    assert round_up_to_multiple(1, 500) == 500
    assert round_up_to_multiple(0, 50) == 50
    with pytest.raises(ValueError):
        round_up_to_multiple(10, 0)


def assessment(stock):
    return assess_pair(make_pair(demand=10, batches=((stock, 3000),)), AS_OF)


def test_suppliers_able_to_deliver_before_stockout_rank_first():
    offers = (offer("SUP-A", lead=4, reliability=0.6, price=2.0), offer("SUP-B", lead=12, reliability=0.99, price=0.5))
    ranked = rank_suppliers(offers, assessment(60))  # stockout in 6 days
    assert [o.supplier_code for o in ranked] == ["SUP-A", "SUP-B"]
    assert ranked[0].arrives_before_stockout is True and ranked[1].arrives_before_stockout is False


def test_reliability_and_price_matter_when_not_urgent():
    offers = (offer("SUP-A", lead=5, reliability=0.6, price=1.0), offer("SUP-B", lead=6, reliability=0.99, price=1.0))
    assert rank_suppliers(offers, assessment(5000))[0].supplier_code == "SUP-B"  # reliability outweighs 1 day
    cheap = (offer("SUP-A", lead=5, reliability=0.9, price=1.0), offer("SUP-B", lead=5, reliability=0.9, price=0.5))
    assert rank_suppliers(cheap, assessment(5000))[0].supplier_code == "SUP-B"


def test_ranking_is_deterministic_on_ties():
    offers = (offer("SUP-B"), offer("SUP-A"))
    assert [o.supplier_code for o in rank_suppliers(offers, assessment(5000))] == ["SUP-A", "SUP-B"]


def test_expected_arrival_uses_lead_time():
    ranked = rank_suppliers((offer(lead=7),), assessment(5000))
    assert ranked[0].expected_arrival_date == AS_OF + timedelta(days=7)
    assert ranked[0].arrives_before_stockout is None  # no stockout projected


def test_no_suppliers_gives_empty_ranking():
    assert rank_suppliers((), assessment(100)) == []


def outcome_for(snapshot, remaining):
    pair = snapshot.pairs[("REC", "MED-X")]
    return RedistributionOutcome(
        medicine_code="MED-X", medicine_name=pair.medicine_name, unit=pair.unit, recipient_code="REC",
        recipient_name=pair.facility_name, shortage=remaining, transfers=[], total_transferred=0,
        remaining_shortage=remaining, status="not_feasible", rejected_donors=[], feasible_donors=[], explanation="")


def test_procurement_quantity_covers_shortage_plus_cover_and_respects_moq():
    recipient = make_pair("REC", demand=8, batches=((60, 365),), safety=168, reorder=240)
    snapshot = make_snapshot([recipient], offers={"MED-X": (offer("SUP-A", lead=5, price=2.5, moq=50),)})
    assessments = assess_all(snapshot)
    rec = plan_procurement(snapshot, assessments, [outcome_for(snapshot, 180)])[0]
    assert rec.quantity_needed == 180 + 240  # shortage + 30 days x 8/day
    assert rec.order_quantity == 450         # rounded up to a multiple of 50
    assert rec.estimated_cost == pytest.approx(450 * 2.5)
    assert rec.supplier_code == "SUP-A" and rec.requires_human_approval
    assert "procurement is required" in rec.explanation and "no order has been placed" in rec.explanation


def test_procurement_warns_when_every_supplier_is_too_slow():
    recipient = make_pair("REC", demand=10, batches=((50, 365),), safety=100, reorder=300)
    snapshot = make_snapshot([recipient], offers={"MED-X": (offer("SUP-A", lead=12),)})
    rec = plan_procurement(snapshot, assess_all(snapshot), [outcome_for(snapshot, 250)])[0]
    assert rec.arrives_before_stockout is False and "WARNING" in rec.explanation


def test_missing_supplier_data_is_reported_not_invented():
    recipient = make_pair("REC", demand=10, batches=((50, 365),), safety=100, reorder=300)
    snapshot = make_snapshot([recipient], offers={})
    rec = plan_procurement(snapshot, assess_all(snapshot), [outcome_for(snapshot, 250)])[0]
    assert rec.supplier_code is None and rec.estimated_cost is None and rec.options == []
    assert rec.order_quantity == rec.quantity_needed
    assert "No supplier is on record" in rec.explanation


def test_no_procurement_when_redistribution_covers_the_shortage():
    donor = make_pair("DON", demand=10, batches=((2000, 365),), safety=800, reorder=900)
    recipient = make_pair("REC", demand=50, batches=((100, 365),), safety=50, reorder=400)
    snapshot = make_snapshot([donor, recipient], offers={"MED-X": (offer(lead=5),)})
    assessments = assess_all(snapshot)
    outcomes = plan_redistribution(snapshot, assessments)
    assert outcomes[0].remaining_shortage == 0
    assert plan_procurement(snapshot, assessments, outcomes) == []


def test_procurement_when_redistribution_is_insufficient():
    donor = make_pair("DON", demand=10, batches=((850, 365),), safety=800, reorder=840)  # 50 above safety only
    recipient = make_pair("REC", demand=50, batches=((100, 365),), safety=50, reorder=400)
    snapshot = make_snapshot([donor, recipient], offers={"MED-X": (offer(lead=5),)})
    assessments = assess_all(snapshot)
    outcomes = plan_redistribution(snapshot, assessments)
    recs = plan_procurement(snapshot, assessments, outcomes)
    assert outcomes[0].remaining_shortage > 0 and len(recs) == 1
    assert recs[0].shortage_after_redistribution == outcomes[0].remaining_shortage
