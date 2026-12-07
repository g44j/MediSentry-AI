from datetime import date, timedelta

import pytest

from app.models import ConsumptionRecord
from app.schemas.intelligence import RiskLevel
from app.services.config import EngineConfig
from app.services.snapshot import load_snapshot
from app.services.stockout import assess_pair, counted_shipments
from tests.intel_helpers import AS_OF, make_pair, series
from tests.test_database import make_batch, make_facility, make_medicine


def assess(**kwargs):
    return assess_pair(make_pair(**kwargs), AS_OF)


def test_days_until_stockout_and_projections_with_known_data():
    a = assess(demand=10, batches=((100, 365),), safety=30, reorder=50)
    assert a.current_stock == 100
    assert a.average_daily_demand == pytest.approx(10)
    assert a.days_until_stockout == pytest.approx(10.0)
    assert a.estimated_stockout_date == AS_OF + timedelta(days=10)
    projected = {p.horizon_days: p.projected_stock for p in a.projections}
    assert projected == {7: pytest.approx(30), 14: 0, 30: 0}
    assert {p.horizon_days: p.forecast_demand for p in a.projections}[14] == pytest.approx(140)


def test_no_stockout_inside_simulation_gives_none():
    a = assess(demand=10, batches=((5000, 3000),), safety=100, reorder=200)
    assert a.days_until_stockout is None and a.estimated_stockout_date is None
    assert a.risk_level == RiskLevel.LOW


def test_incoming_shipment_extends_cover_on_its_arrival_date():
    a = assess(demand=10, batches=((100, 365),), shipments=((200, 5, "in_transit"),))
    assert a.incoming_stock == 200
    assert a.days_of_cover_without_incoming == pytest.approx(10.0)
    assert a.days_until_stockout == pytest.approx(30.0)
    assert a.incoming_shipments[0].effective_arrival_date == AS_OF + timedelta(days=5)


def test_shipment_arriving_after_stockout_does_not_prevent_it():
    a = assess(demand=10, batches=((100, 365),), shipments=((200, 15, "in_transit"),))
    assert a.days_until_stockout == pytest.approx(10.0)


def test_delivered_and_cancelled_shipments_are_ignored():
    a = assess(demand=10, batches=((100, 365),), shipments=((200, 5, "delivered"), (300, 5, "cancelled")))
    assert a.incoming_stock == 0 and a.incoming_shipments == []
    assert a.days_until_stockout == pytest.approx(10.0)


def test_ordered_shipments_count_too():
    assert assess(shipments=((50, 3, "ordered"),)).incoming_stock == 50


def test_delayed_shipment_gets_buffer_days():
    pair = make_pair(demand=10, batches=((100, 365),), shipments=((200, 5, "delayed"),))
    shipment = counted_shipments(pair, AS_OF, EngineConfig(delayed_shipment_buffer_days=3))[0]
    assert shipment.effective_arrival_date == AS_OF + timedelta(days=8)
    assert assess_pair(pair, AS_OF).days_until_stockout == pytest.approx(30.0)


def test_overdue_shipment_is_treated_as_arriving_today():
    pair = make_pair(shipments=((200, -3, "in_transit"),))
    assert counted_shipments(pair, AS_OF, EngineConfig())[0].effective_arrival_date == AS_OF


def test_expired_batches_are_not_usable_stock():
    a = assess(batches=((100, 365), (40, -2), (7, 0)))
    assert a.current_stock == 100
    assert a.expired_stock_excluded == 47


def test_expiry_losses_reduce_the_stock_position_and_create_a_shortage():
    a = assess(demand=10, batches=((500, 5),), safety=10, reorder=300)
    assert a.expected_expiry_loss_planning_horizon == pytest.approx(450)
    assert a.stock_position == pytest.approx(50)
    assert a.shortage_to_reorder_level == 250


def test_shortage_against_reorder_level_matches_scenario_a_shape():
    a = assess(demand=60, batches=((360, 300),), safety=840, reorder=1260)
    assert a.days_until_stockout == pytest.approx(6.0)
    assert a.shortage_to_reorder_level == 900
    assert "approximately 6.0 days" in a.explanation
    assert "no incoming shipment" in a.explanation


@pytest.mark.parametrize("stock, level", [
    (50, RiskLevel.CRITICAL),   # 5 days
    (70, RiskLevel.CRITICAL),   # exactly 7 days
    (100, RiskLevel.HIGH),      # 10 days
    (140, RiskLevel.HIGH),      # exactly 14 days
    (250, RiskLevel.MEDIUM),    # 25 days
    (5000, RiskLevel.LOW)])
def test_risk_levels_follow_days_until_stockout(stock, level):
    assert assess(demand=10, batches=((stock, 3000),), safety=30, reorder=50).risk_level == level


def test_projected_safety_breach_on_day_14_is_high():
    a = assess(demand=10, batches=((300, 3000),), safety=200, reorder=100)  # day-14 stock 160 < 200
    assert a.days_until_stockout == pytest.approx(30.0)
    assert a.risk_level == RiskLevel.HIGH


def test_position_below_reorder_level_is_medium():
    a = assess(demand=10, batches=((600, 3000),), safety=100, reorder=700)
    assert a.risk_level == RiskLevel.MEDIUM
    assert any("reorder level" in r for r in a.risk_reasons)


def test_safety_stock_and_reorder_level_come_from_the_pair():
    a = assess(safety=123, reorder=456)
    assert (a.safety_stock, a.reorder_level) == (123, 456)


def test_missing_history_gives_unknown_risk_not_a_crash():
    a = assess(history_days=5)
    assert a.risk_level == RiskLevel.UNKNOWN
    assert "cannot be assessed" in a.explanation
    assert a.current_stock == 100


def test_negative_history_gives_unknown_risk():
    a = assess_pair(make_pair(consumption=series([5] * 20 + [-3])), AS_OF)
    assert a.risk_level == RiskLevel.UNKNOWN


def test_zero_demand_never_stocks_out():
    a = assess(demand=0)
    assert a.days_until_stockout is None


def test_snapshot_ignores_consumption_from_today_and_uses_policy_defaults(empty_session):
    facility, medicine = make_facility(), make_medicine()
    empty_session.add(make_batch(facility, medicine, expiry=date(2027, 1, 1)))
    for offset in range(0, 21):  # last record falls on as_of itself
        empty_session.add(ConsumptionRecord(facility=facility, medicine=medicine,
                                            consumption_date=AS_OF - timedelta(days=20 - offset),
                                            quantity_consumed=4))
    empty_session.commit()
    snapshot = load_snapshot(empty_session, AS_OF)
    pair = snapshot.pairs[("FAC-T1", "MED-T1")]
    assert len(pair.consumption) == 20 and pair.consumption.index.max().date() < AS_OF
    assert (pair.safety_stock, pair.reorder_level) == (medicine.safety_stock, medicine.min_stock_threshold)
