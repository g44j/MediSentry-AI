"""Batch-level expiry intelligence using FEFO consumption."""

from datetime import date, timedelta

import pandas as pd

from app.schemas.intelligence import BatchExpiryAssessment, ExpiryReport, ExpirySummaryRow
from app.services.config import DEFAULT_CONFIG, EngineConfig
from app.services.explanations import explain_expiry_batch
from app.services.forecasting import ForecastDataError, forecast_demand
from app.services.simulation import Lot, simulate
from app.services.snapshot import PairData, Snapshot


def fastest_transport_days(snapshot: Snapshot, facility_code: str, medicine_code: str) -> int | None:
    """Shortest transport time to any other facility that stocks the same medicine."""
    times = [days for (origin, dest), days in snapshot.transport_days.items()
             if origin == facility_code and (dest, medicine_code) in snapshot.pairs]
    return min(times) if times else None


def can_survive_transport(expiry_date: date, arrival: date, min_shelf_life_days: int) -> tuple[bool, str]:
    """A batch may be moved only if it keeps `min_shelf_life_days` of life on arrival."""
    remaining = (expiry_date - arrival).days
    if remaining <= 0:
        return False, f"it would expire on or before arrival ({arrival})"
    if remaining < min_shelf_life_days:
        return False, (f"only {remaining} day(s) of shelf life would remain on arrival, "
                       f"below the required {min_shelf_life_days}")
    return True, f"{remaining} days of shelf life would remain on arrival"


def earliest_window(days_to_expiry: int, windows: tuple[int, ...]) -> int | None:
    for window in sorted(windows):
        if days_to_expiry <= window:
            return window
    return None


def fefo_at_risk(batches, demand: float, as_of: date, config: EngineConfig = DEFAULT_CONFIG) -> dict[str, float]:
    """Units of each batch that FEFO consumption at `demand`/day will NOT use before expiry."""
    live = [b for b in batches if b.quantity > 0]
    if not live:
        return {}
    horizon = min(max((b.expiry_date - as_of).days for b in live), config.expiry_simulation_cap_days)
    result = simulate([Lot(b.batch_number, b.quantity, b.expiry_date) for b in live],
                      [], demand, as_of, max(horizon, 1))
    return {b.batch_number: max(0.0, b.quantity - result.consumed.get(b.batch_number, 0.0)) for b in live}


def analyse_pair_batches(pair: PairData, snapshot: Snapshot, config: EngineConfig = DEFAULT_CONFIG,
                         windows: tuple[int, ...] | None = None) -> list[BatchExpiryAssessment]:
    """FEFO simulation of the forecast demand against every batch of one pair.

    Raises ForecastDataError if demand cannot be forecast. Incoming shipments are
    ignored here: under FEFO they are consumed after the existing batches.
    """
    windows = windows or config.expiry_windows
    as_of = snapshot.as_of
    demand = forecast_demand(pair.consumption, config).average_daily
    batches = [b for b in pair.batches if b.quantity > 0]
    if not batches:
        return []
    horizon = min(max((b.expiry_date - as_of).days for b in batches), config.expiry_simulation_cap_days)
    result = simulate([Lot(b.batch_number, b.quantity, b.expiry_date) for b in batches],
                      [], demand, as_of, max(horizon, 1))
    fastest = fastest_transport_days(snapshot, pair.facility_code, pair.medicine_code)

    rows = []
    for b in sorted(batches, key=lambda x: (x.expiry_date, x.batch_number)):
        days_to_expiry = (b.expiry_date - as_of).days
        consumed = result.consumed.get(b.batch_number, 0.0)
        at_risk = max(0.0, b.quantity - consumed)
        if fastest is None:
            ok, note = False, "No other facility stocks this medicine, so redistribution is not possible."
        else:
            ok, why = can_survive_transport(b.expiry_date, as_of + timedelta(days=fastest),
                                            config.min_shelf_life_at_arrival_days)
            note = (f"Even the fastest transfer ({fastest} day(s)) is safe: {why}." if ok else
                    f"It cannot safely be redistributed: with the fastest transfer ({fastest} day(s)) {why}.")
        row = BatchExpiryAssessment(
            as_of=as_of, facility_code=pair.facility_code, facility_name=pair.facility_name,
            medicine_code=pair.medicine_code, medicine_name=pair.medicine_name,
            batch_number=b.batch_number, quantity=b.quantity, unit_cost=b.unit_cost,
            expiry_date=b.expiry_date, days_to_expiry=days_to_expiry,
            expected_consumed_before_expiry=consumed, quantity_at_risk=at_risk,
            value_at_risk=at_risk * b.unit_cost, earliest_window_days=earliest_window(days_to_expiry, windows),
            fastest_transport_days=fastest, redistributable=ok, redistribution_note=note, explanation="")
        row.explanation = explain_expiry_batch(row)
        rows.append(row)
    return rows


def _summaries(frame: pd.DataFrame, key: str, name: str, windows: tuple[int, ...]) -> list[ExpirySummaryRow]:
    out = []
    for (code, label), group in frame.groupby([key, name], sort=True):
        out.append(ExpirySummaryRow(
            key=str(code), name=str(label), batches=int(len(group)), total_quantity=int(group["quantity"].sum()),
            quantity_at_risk=float(group["quantity_at_risk"].sum()), value_at_risk=float(group["value_at_risk"].sum()),
            batches_expiring_within={w: int((group["days_to_expiry"] <= w).sum()) for w in windows},
            at_risk_not_redistributable=float(group.loc[~group["redistributable"], "quantity_at_risk"].sum())))
    return out


def build_expiry_report(snapshot: Snapshot, config: EngineConfig = DEFAULT_CONFIG,
                        windows: tuple[int, ...] | None = None) -> ExpiryReport:
    windows = tuple(sorted(windows or config.expiry_windows))
    batches: list[BatchExpiryAssessment] = []
    skipped: list[str] = []
    for key, pair in snapshot.pairs.items():
        try:
            batches.extend(analyse_pair_batches(pair, snapshot, config, windows))
        except ForecastDataError as error:
            skipped.append(f"{pair.facility_code}/{pair.medicine_code}: {error}")
    if batches:
        frame = pd.DataFrame([b.model_dump() for b in batches])
        by_facility = _summaries(frame, "facility_code", "facility_name", windows)
        by_medicine = _summaries(frame, "medicine_code", "medicine_name", windows)
    else:
        by_facility, by_medicine = [], []
    return ExpiryReport(as_of=snapshot.as_of, windows=list(windows), batches=batches,
                        by_facility=by_facility, by_medicine=by_medicine, skipped=skipped)
