from datetime import timedelta

import pytest

from app.services.redistribution import evaluate_transfer, plan_redistribution
from app.services.stockout import assess_all
from tests.intel_helpers import AS_OF, make_pair, make_snapshot, offer

MED = "MED-X"
OFFERS = {MED: (offer(lead=5),)}  # donor protection period = transport + 5 days


def build(donor_kwargs, recipient_kwargs=None, *, transport_days=1, extra=()):
    donor = make_pair("DON", MED, **donor_kwargs)
    recipient = make_pair("REC", MED, **(recipient_kwargs or dict(
        demand=50, batches=((100, 365),), safety=50, reorder=400)))
    snapshot = make_snapshot([donor, recipient, *extra], transport_days=transport_days, offers=OFFERS)
    return snapshot, assess_all(snapshot)


DONOR = dict(demand=10, batches=((1000, 365),), safety=800, reorder=900)


def test_donor_safety_stock_is_protected_exactly():
    snapshot, assessments = build(DONOR)
    ev = evaluate_transfer(snapshot, assessments, "DON", "REC", MED, need=500)
    # protection period = 1 day transport + 5 days lead time = 6 days at 10/day = 60 units of demand
    assert ev.protection_days == 6
    assert ev.quantity == 140  # 1000 - 60 - 800
    assert ev.donor_min_projected == pytest.approx(800)
    assert ev.donor_stock_after == 860
    # asking for more than the safe headroom still yields only 140: the 141st unit would breach safety stock
    assert evaluate_transfer(snapshot, assessments, "DON", "REC", MED, need=141).quantity == 140


def test_donor_without_surplus_is_rejected_with_reason():
    snapshot, assessments = build(dict(DONOR, batches=((850, 365),)))
    ev = evaluate_transfer(snapshot, assessments, "DON", "REC", MED, need=100)
    assert ev.quantity == 0
    assert "safety stock of 800" in ev.rejection_reason


def test_donor_exactly_at_safety_stock_gives_nothing():
    snapshot, assessments = build(dict(DONOR, batches=((800, 365),)))
    assert evaluate_transfer(snapshot, assessments, "DON", "REC", MED, need=100).quantity == 0


def test_transfer_is_limited_by_recipient_need():
    snapshot, assessments = build(DONOR)
    assert evaluate_transfer(snapshot, assessments, "DON", "REC", MED, need=50).quantity == 50


def test_donor_incoming_shipment_creates_more_headroom():
    without, a1 = build(DONOR)
    with_incoming, a2 = build(dict(DONOR, shipments=((500, 2, "in_transit"),)))
    q1 = evaluate_transfer(without, a1, "DON", "REC", MED, need=900).quantity
    q2 = evaluate_transfer(with_incoming, a2, "DON", "REC", MED, need=900).quantity
    assert q2 > q1


def test_batches_are_taken_fefo_across_batches():
    snapshot, assessments = build(dict(demand=10, batches=((500, 200), (100, 40), (400, 300)), safety=100, reorder=200))
    ev = evaluate_transfer(snapshot, assessments, "DON", "REC", MED, need=300)
    assert [(l.batch.batch_number, l.quantity) for l in ev.lines] == [("DON-MED-X-02", 100), ("DON-MED-X-01", 200)]
    assert ev.quantity == 300


def test_batch_without_enough_shelf_life_is_skipped():
    snapshot, assessments = build(dict(demand=2, batches=((400, 2), (600, 300)), safety=100, reorder=200))
    ev = evaluate_transfer(snapshot, assessments, "DON", "REC", MED, need=300)
    assert [l.batch.batch_number for l in ev.lines] == ["DON-MED-X-02"]
    assert ev.rejected_batches[0].batch_number == "DON-MED-X-01"
    assert "below the required 14" in ev.rejected_batches[0].reason


def test_expired_batch_is_never_transferred():
    snapshot, assessments = build(dict(demand=2, batches=((400, -1), (600, 300)), safety=100, reorder=200))
    ev = evaluate_transfer(snapshot, assessments, "DON", "REC", MED, need=300)
    assert all(l.batch.batch_number != "DON-MED-X-01" for l in ev.lines)
    assert ev.rejected_batches[0].reason == "already expired"


def test_transport_time_decides_whether_a_batch_survives():
    donor = dict(demand=2, batches=((500, 15),), safety=0, reorder=100)
    fast, a_fast = build(donor, transport_days=1)
    slow, a_slow = build(donor, transport_days=3)
    assert evaluate_transfer(fast, a_fast, "DON", "REC", MED, need=100).quantity == 100   # 14 days left
    ev = evaluate_transfer(slow, a_slow, "DON", "REC", MED, need=100)                    # 12 days left
    assert ev.quantity == 0 and "no batch would keep enough shelf life" in ev.rejection_reason


def test_arrival_date_uses_transport_days():
    snapshot, assessments = build(DONOR, transport_days=3)
    ev = evaluate_transfer(snapshot, assessments, "DON", "REC", MED, need=100)
    assert ev.transport_days == 3 and ev.arrival_date == AS_OF + timedelta(days=3)


def test_recipient_cannot_be_sent_more_than_it_can_use_before_expiry():
    snapshot, assessments = build(
        dict(demand=1, batches=((500, 21),), safety=0, reorder=50),
        dict(demand=5, batches=((10, 365),), safety=10, reorder=1000))
    ev = evaluate_transfer(snapshot, assessments, "DON", "REC", MED, need=900)
    assert ev.quantity == 100  # 5/day * (21 - 1) days between arrival and expiry


def test_missing_transport_link_is_rejected():
    donor = make_pair("DON", MED, **DONOR)
    recipient = make_pair("REC", MED, demand=50, batches=((100, 365),), safety=50, reorder=400)
    snapshot = make_snapshot([donor, recipient], transport={}, offers=OFFERS)
    ev = evaluate_transfer(snapshot, assess_all(snapshot), "DON", "REC", MED, need=100)
    assert ev.quantity == 0 and "no transport link" in ev.rejection_reason


def test_unforecastable_donor_is_rejected():
    snapshot, assessments = build(dict(DONOR, history_days=3))
    ev = evaluate_transfer(snapshot, assessments, "DON", "REC", MED, need=100)
    assert ev.quantity == 0 and "insufficient valid data" in ev.rejection_reason


BIG_DONOR = dict(demand=10, batches=((2000, 365),), safety=800, reorder=900)


def test_plan_recommends_safe_transfer_with_complete_details():
    snapshot, assessments = build(BIG_DONOR)
    outcome = plan_redistribution(snapshot, assessments)[0]
    assert outcome.recipient_code == "REC" and outcome.shortage == 300
    assert outcome.status == "fully_addressed" and outcome.remaining_shortage == 0
    t = outcome.transfers[0]
    assert (t.donor_code, t.quantity, t.transport_days) == ("DON", 300, 1)
    assert t.recipient_shortage_before == 300 and t.recipient_shortage_addressed == 300
    assert t.donor_stock_before == 2000 and t.donor_stock_after == 1700
    assert t.expected_arrival_date == AS_OF + timedelta(days=t.transport_days)
    assert t.donor_stock_after >= t.donor_safety_stock
    assert t.batches and t.requires_human_approval is True
    assert "Human approval is required" in t.explanation


def test_plan_reports_not_feasible_when_no_donor_is_safe():
    snapshot, assessments = build(dict(DONOR, batches=((800, 365),)))
    outcome = plan_redistribution(snapshot, assessments)[0]
    assert outcome.status == "not_feasible" and outcome.transfers == []
    assert outcome.remaining_shortage == outcome.shortage == 300
    assert "Redistribution is not feasible" in outcome.explanation
    assert outcome.rejected_donors[0].facility_code == "DON"


def test_donor_that_is_itself_short_is_not_used():
    snapshot, assessments = build(dict(demand=10, batches=((300, 365),), safety=50, reorder=900))
    outcome = plan_redistribution(snapshot, assessments)[0]
    assert outcome.status == "not_feasible"
    assert "itself short" in outcome.rejected_donors[0].reason


def test_one_donor_is_never_promised_the_same_stock_twice():
    r2 = make_pair("RE2", MED, demand=50, batches=((100, 365),), safety=50, reorder=400)
    snapshot, assessments = build(dict(DONOR, batches=((1000, 365),)), extra=[r2])
    outcomes = plan_redistribution(snapshot, assessments)
    total_out = sum(t.quantity for o in outcomes for t in o.transfers if t.donor_code == "DON")
    assert total_out <= 140  # donor headroom shared across both recipients
    assert any(o.status == "partially_addressed" for o in outcomes)


def test_several_donors_can_cover_one_shortage():
    donor_args = dict(demand=10, batches=((1100, 365),), safety=800, reorder=900)  # 240 safe headroom each
    d2 = make_pair("DO2", MED, **donor_args)
    snapshot, assessments = build(donor_args, dict(demand=50, batches=((100, 365),), safety=50, reorder=500),
                                  extra=[d2])
    outcome = plan_redistribution(snapshot, assessments)[0]
    assert outcome.shortage == 400 and outcome.total_transferred == 400
    assert sorted(t.quantity for t in outcome.transfers) == [160, 240]
    assert {t.donor_code for t in outcome.transfers} == {"DON", "DO2"}
    assert outcome.status == "fully_addressed"


def test_planning_never_changes_snapshot_inventory():
    snapshot, assessments = build(DONOR)
    before = {k: p.batches for k, p in snapshot.pairs.items()}
    plan_redistribution(snapshot, assessments)
    assert {k: p.batches for k, p in snapshot.pairs.items()} == before


def test_expiring_stock_is_preferred_and_reported_as_rescued():
    expiring = make_pair("EXP", MED, demand=10, batches=((600, 30), (3000, 400)), safety=100, reorder=200)
    steady = make_pair("STD", MED, demand=10, batches=((3600, 400),), safety=100, reorder=200)
    recipient = make_pair("REC", MED, demand=50, batches=((100, 365),), safety=50, reorder=400)
    snapshot = make_snapshot([expiring, steady, recipient], offers=OFFERS)
    outcome = plan_redistribution(snapshot, assess_all(snapshot))[0]
    transfer = outcome.transfers[0]
    assert transfer.donor_code == "EXP" and transfer.expiry_units_rescued > 0
    assert "would otherwise expire" in transfer.explanation
