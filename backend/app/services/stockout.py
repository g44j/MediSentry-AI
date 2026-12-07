"""Stockout prediction and risk classification."""

import math
from datetime import date, timedelta

from app.schemas.intelligence import HorizonProjection, IncomingShipment, RiskLevel, StockoutAssessment
from app.services.config import DEFAULT_CONFIG, EngineConfig
from app.services.explanations import explain_stockout
from app.services.forecasting import DemandForecast, ForecastDataError, forecast_demand
from app.services.simulation import Arrival, Lot, simulate
from app.services.snapshot import PairData, Snapshot

ACTIVE_SHIPMENT_STATUSES = ("ordered", "in_transit", "delayed")  # delivered/cancelled never count
RISK_ORDER = {RiskLevel.LOW: 0, RiskLevel.MEDIUM: 1, RiskLevel.HIGH: 2, RiskLevel.CRITICAL: 3}


def usable_lots(pair: PairData, as_of: date) -> list[Lot]:
    """Batches that are not expired on `as_of` and hold stock."""
    return [Lot(b.batch_number, b.quantity, b.expiry_date)
            for b in pair.batches if b.quantity > 0 and b.expiry_date > as_of]


def counted_shipments(pair: PairData, as_of: date, config: EngineConfig) -> list[IncomingShipment]:
    """Shipments that will add stock. Delivered and cancelled shipments are ignored.

    Arrival date = expected date (never earlier than today). Shipments marked
    "delayed" get `delayed_shipment_buffer_days` added.
    """
    counted = []
    for s in pair.shipments:
        if s.status not in ACTIVE_SHIPMENT_STATUSES or s.quantity <= 0:
            continue
        arrival = s.expected_arrival_date
        if s.status == "delayed":
            arrival += timedelta(days=config.delayed_shipment_buffer_days)
        counted.append(IncomingShipment(
            reference=s.reference, quantity=s.quantity, status=s.status, supplier_code=s.supplier_code,
            expected_arrival_date=s.expected_arrival_date, effective_arrival_date=max(arrival, as_of)))
    return counted


def to_arrivals(shipments: list[IncomingShipment]) -> list[Arrival]:
    return [Arrival(s.reference, s.quantity, s.effective_arrival_date) for s in shipments]


def classify_risk(*, days_until_stockout: float | None, current_stock: float, safety_stock: int,
                  projected_day14: float, min_projected: float, stock_position: float,
                  reorder_level: int, config: EngineConfig) -> tuple[RiskLevel, list[str]]:
    """Rules (highest matching level wins):

    CRITICAL: stockout within `critical_days` (7).
    HIGH:     stockout within `high_days` (14), or projected stock on day 14 below safety stock.
    MEDIUM:   stockout within `medium_days` (30), usable stock below safety stock now,
              projected stock below safety stock at any point in the planning horizon,
              or stock position below the reorder level.
    LOW:      none of the above.
    """
    level, reasons = RiskLevel.LOW, []

    def raise_to(new: RiskLevel, reason: str) -> None:
        nonlocal level
        if RISK_ORDER[new] > RISK_ORDER[level]:
            level = new
        reasons.append(reason)

    if days_until_stockout is not None:
        if days_until_stockout <= config.critical_days:
            raise_to(RiskLevel.CRITICAL, f"stockout projected within {days_until_stockout:.1f} days")
        elif days_until_stockout <= config.high_days:
            raise_to(RiskLevel.HIGH, f"stockout projected within {days_until_stockout:.1f} days")
        elif days_until_stockout <= config.medium_days:
            raise_to(RiskLevel.MEDIUM, f"stockout projected within {days_until_stockout:.1f} days")
    if projected_day14 < safety_stock:
        raise_to(RiskLevel.HIGH, f"projected stock of {projected_day14:,.0f} on day {config.high_days:g} "
                                 f"is below the safety stock of {safety_stock:,}")
    if current_stock < safety_stock:
        raise_to(RiskLevel.MEDIUM, f"usable stock of {current_stock:,.0f} is below the safety stock of {safety_stock:,}")
    elif min_projected < safety_stock:
        raise_to(RiskLevel.MEDIUM, f"projected stock falls to {min_projected:,.0f}, below the safety stock "
                                   f"of {safety_stock:,}, within {config.planning_horizon_days} days")
    if stock_position < reorder_level:
        raise_to(RiskLevel.MEDIUM, f"stock position of {stock_position:,.0f} is below the reorder level "
                                   f"of {reorder_level:,}")
    return level, reasons


def _unknown(pair: PairData, as_of: date, config: EngineConfig, problem: str) -> StockoutAssessment:
    stock = float(sum(l.quantity for l in usable_lots(pair, as_of)))
    total = float(sum(b.quantity for b in pair.batches))
    assessment = StockoutAssessment(
        as_of=as_of, facility_code=pair.facility_code, facility_name=pair.facility_name,
        medicine_code=pair.medicine_code, medicine_name=pair.medicine_name, unit=pair.unit,
        current_stock=stock, expired_stock_excluded=total - stock, average_daily_demand=0.0,
        forecast_method="unavailable", incoming_stock=0.0, incoming_shipments=[],
        days_of_cover_without_incoming=None, days_until_stockout=None, estimated_stockout_date=None,
        simulation_days=config.simulation_days, projections=[], min_projected_stock_planning_horizon=stock,
        expected_expiry_loss_planning_horizon=0.0, safety_stock=pair.safety_stock,
        reorder_level=pair.reorder_level, stock_position=stock, shortage_to_reorder_level=0,
        risk_level=RiskLevel.UNKNOWN, risk_reasons=[problem], explanation="")
    assessment.explanation = explain_stockout(assessment)
    return assessment


def assess_pair(pair: PairData, as_of: date, config: EngineConfig = DEFAULT_CONFIG,
                forecast: DemandForecast | None = None) -> StockoutAssessment:
    """Assess one facility-medicine pair. Never raises on bad history: returns risk UNKNOWN."""
    try:
        forecast = forecast or forecast_demand(pair.consumption, config)
    except ForecastDataError as error:
        return _unknown(pair, as_of, config, str(error))

    lots = usable_lots(pair, as_of)
    stock = float(sum(l.quantity for l in lots))
    expired_excluded = float(sum(b.quantity for b in pair.batches)) - stock
    shipments = counted_shipments(pair, as_of, config)
    incoming_total = float(sum(s.quantity for s in shipments))
    demand = forecast.average_daily
    days = max(config.simulation_days, *config.horizons)

    with_incoming = simulate(lots, to_arrivals(shipments), demand, as_of, days)
    without_incoming = simulate(lots, [], demand, as_of, days)

    stockout_days = with_incoming.stockout_in_days
    stockout_date = as_of + timedelta(days=int(math.floor(stockout_days))) if stockout_days is not None else None
    horizon = config.planning_horizon_days
    expiry_loss = with_incoming.cumulative_expired[horizon - 1]
    position = max(0.0, stock + incoming_total - expiry_loss)
    shortage = max(0, math.ceil(pair.reorder_level - position - 1e-9))
    min_projected = min(with_incoming.end_of_day_stock[:horizon])
    day14 = int(config.high_days)
    projected14 = with_incoming.end_of_day_stock[day14 - 1]

    level, reasons = classify_risk(
        days_until_stockout=stockout_days, current_stock=stock, safety_stock=pair.safety_stock,
        projected_day14=projected14, min_projected=min_projected, stock_position=position,
        reorder_level=pair.reorder_level, config=config)

    assessment = StockoutAssessment(
        as_of=as_of, facility_code=pair.facility_code, facility_name=pair.facility_name,
        medicine_code=pair.medicine_code, medicine_name=pair.medicine_name, unit=pair.unit,
        current_stock=stock, expired_stock_excluded=expired_excluded, average_daily_demand=demand,
        forecast_method=forecast.method, incoming_stock=incoming_total, incoming_shipments=shipments,
        days_of_cover_without_incoming=without_incoming.stockout_in_days,
        days_until_stockout=stockout_days, estimated_stockout_date=stockout_date,
        simulation_days=days,
        projections=[HorizonProjection(horizon_days=h, forecast_demand=forecast.horizon_demand[h],
                                       projected_stock=with_incoming.end_of_day_stock[h - 1])
                     for h in config.horizons],
        min_projected_stock_planning_horizon=min_projected,
        expected_expiry_loss_planning_horizon=expiry_loss, safety_stock=pair.safety_stock,
        reorder_level=pair.reorder_level, stock_position=position, shortage_to_reorder_level=shortage,
        risk_level=level, risk_reasons=reasons, explanation="")
    assessment.explanation = explain_stockout(assessment)
    return assessment


def assess_all(snapshot: Snapshot, config: EngineConfig = DEFAULT_CONFIG) -> dict[tuple[str, str], StockoutAssessment]:
    return {key: assess_pair(pair, snapshot.as_of, config) for key, pair in snapshot.pairs.items()}
