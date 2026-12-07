from datetime import timedelta

import pytest

from app.services.expiry import (
    analyse_pair_batches, build_expiry_report, can_survive_transport, earliest_window,
)
from app.services.simulation import Lot, simulate
from tests.intel_helpers import AS_OF, make_pair, make_snapshot


def test_fefo_consumes_the_earliest_expiring_batch_first():
    lots = [Lot("late", 200, AS_OF + timedelta(days=100)), Lot("early", 100, AS_OF + timedelta(days=10))]
    result = simulate(lots, [], 20, AS_OF, 8)
    assert result.consumed["early"] == pytest.approx(100)  # five days at 20/day
    assert result.consumed["late"] == pytest.approx(60)    # the remaining three days


def test_unused_units_of_an_expiring_batch_are_written_off():
    result = simulate([Lot("a", 500, AS_OF + timedelta(days=10))], [], 20, AS_OF, 30)
    assert result.consumed["a"] == pytest.approx(200)
    assert result.expired["a"] == pytest.approx(300)


def test_quantity_at_risk_per_batch_uses_fefo():
    pair = make_pair(demand=20, batches=((500, 10), (1000, 300)), unit_cost=2.0)
    other = make_pair("FAC-Y", demand=5)
    rows = analyse_pair_batches(pair, make_snapshot([pair, other]))
    first, second = rows
    assert first.expected_consumed_before_expiry == pytest.approx(200)
    assert first.quantity_at_risk == pytest.approx(300)
    assert first.value_at_risk == pytest.approx(600)
    assert second.quantity_at_risk == pytest.approx(0)  # later batch is fully used before expiry
    assert first.days_to_expiry == 10 and first.earliest_window_days == 30


def test_batches_are_judged_individually_not_by_total_stock():
    pair = make_pair(demand=10, batches=((100, 5), (100, 400)))
    rows = analyse_pair_batches(pair, make_snapshot([pair, make_pair("FAC-Y")]))
    assert rows[0].quantity_at_risk == pytest.approx(50)
    assert rows[1].quantity_at_risk == pytest.approx(0)


def test_already_expired_batch_is_fully_at_risk():
    pair = make_pair(demand=10, batches=((80, -3), (500, 400)))
    rows = analyse_pair_batches(pair, make_snapshot([pair, make_pair("FAC-Y")]))
    expired = rows[0]
    assert expired.days_to_expiry == -3
    assert expired.quantity_at_risk == pytest.approx(80)
    assert "already past its expiry" in expired.explanation


@pytest.mark.parametrize("days, window", [(0, 30), (25, 30), (30, 30), (31, 60), (90, 90), (91, None)])
def test_expiry_windows(days, window):
    assert earliest_window(days, (90, 30, 60)) == window


def test_transport_must_leave_enough_shelf_life():
    arrival = AS_OF + timedelta(days=1)
    assert can_survive_transport(AS_OF + timedelta(days=15), arrival, 14)[0]       # exactly 14 days left
    assert not can_survive_transport(AS_OF + timedelta(days=14), arrival, 14)[0]   # 13 days left
    assert not can_survive_transport(AS_OF + timedelta(days=1), arrival, 14)[0]    # expires on arrival
    assert not can_survive_transport(AS_OF, arrival, 0)[0]                         # already expired


def test_batch_close_to_expiry_is_flagged_not_redistributable():
    pair = make_pair(demand=2, batches=((300, 2), (300, 200)))
    rows = analyse_pair_batches(pair, make_snapshot([pair, make_pair("FAC-Y")], transport_days=1))
    assert rows[0].redistributable is False and "cannot safely be redistributed" in rows[0].redistribution_note
    assert rows[1].redistributable is True


def test_longer_transport_makes_a_batch_unsafe():
    pair = make_pair(demand=2, batches=((300, 20),))
    fast = analyse_pair_batches(pair, make_snapshot([pair, make_pair("FAC-Y")], transport_days=2))[0]
    slow = analyse_pair_batches(pair, make_snapshot([pair, make_pair("FAC-Y")], transport_days=8))[0]
    assert fast.redistributable and not slow.redistributable
    assert slow.fastest_transport_days == 8


def test_no_other_facility_means_not_redistributable():
    pair = make_pair()
    row = analyse_pair_batches(pair, make_snapshot([pair]))[0]
    assert row.redistributable is False and row.fastest_transport_days is None


def test_facility_and_medicine_summaries_add_up():
    a1 = make_pair("FAC-A", "MED-1", demand=10, batches=((100, 5), (500, 400)), unit_cost=1.0)
    a2 = make_pair("FAC-A", "MED-2", demand=10, batches=((100, 50),), unit_cost=3.0)
    b1 = make_pair("FAC-B", "MED-1", demand=10, batches=((100, 5),), unit_cost=1.0)
    report = build_expiry_report(make_snapshot([a1, a2, b1]), windows=(30, 90))
    assert report.windows == [30, 90] and len(report.batches) == 4
    by_fac = {r.key: r for r in report.by_facility}
    by_med = {r.key: r for r in report.by_medicine}
    assert by_fac["FAC-A"].batches == 3 and by_fac["FAC-B"].batches == 1
    assert by_fac["FAC-A"].quantity_at_risk == pytest.approx(50)  # only the 5-day batch loses stock
    assert by_med["MED-1"].batches_expiring_within == {30: 2, 90: 2}
    assert by_med["MED-2"].batches_expiring_within == {30: 0, 90: 1}
    total_risk = sum(b.quantity_at_risk for b in report.batches)
    assert sum(r.quantity_at_risk for r in report.by_facility) == pytest.approx(total_risk)
    assert sum(r.quantity_at_risk for r in report.by_medicine) == pytest.approx(total_risk)
    assert sum(r.total_quantity for r in report.by_facility) == 800


def test_pairs_without_forecastable_history_are_skipped_and_reported():
    good = make_pair("FAC-A")
    bad = make_pair("FAC-B", history_days=3)
    report = build_expiry_report(make_snapshot([good, bad]))
    assert {b.facility_code for b in report.batches} == {"FAC-A"}
    assert len(report.skipped) == 1 and "FAC-B" in report.skipped[0]
