"""Day-by-day stock simulation with FEFO consumption, expiry and incoming shipments.

Conventions
-----------
* Day 0 is `as_of` (today). Stock counted is the stock at the start of day 0.
* A batch's expiry_date is the first day it can NOT be used (conservative):
  it is usable on day D only if expiry_date > D.
* Shipments arrive at the start of their arrival day. They have no recorded expiry,
  so they are treated as non-expiring and consumed after existing batches.
* Each day, expired lots are written off, then demand is served First-Expiry-First-Out.
"""

from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, timedelta

_EPS = 1e-9


@dataclass(frozen=True)
class Lot:
    key: str
    quantity: float
    expiry_date: date | None  # None = no expiry known


@dataclass(frozen=True)
class Arrival:
    key: str
    quantity: float
    arrival_date: date


@dataclass
class SimulationResult:
    end_of_day_stock: list[float]
    cumulative_expired: list[float]
    stockout_in_days: float | None  # fractional days from today, None if never short
    consumed: dict[str, float] = field(default_factory=dict)
    expired: dict[str, float] = field(default_factory=dict)
    unmet_demand: float = 0.0


def simulate(lots: list[Lot], arrivals: list[Arrival], daily_demand: float,
             as_of: date, days: int) -> SimulationResult:
    if daily_demand < 0:
        raise ValueError("daily_demand cannot be negative")
    if days < 0:
        raise ValueError("days cannot be negative")

    ordered = sorted((lot for lot in lots if lot.quantity > 0),
                     key=lambda lot: (lot.expiry_date or date.max, lot.key))
    quantity = {lot.key: float(lot.quantity) for lot in ordered}
    expiry: dict[str, date | None] = {lot.key: lot.expiry_date for lot in ordered}
    active = [lot.key for lot in ordered]  # FEFO order
    pending = sorted(arrivals, key=lambda a: (a.arrival_date, a.key))
    next_arrival = 0

    consumed: dict[str, float] = defaultdict(float)
    expired: dict[str, float] = defaultdict(float)
    end_stock: list[float] = []
    cumulative: list[float] = []
    expired_total = 0.0
    unmet = 0.0
    stockout: float | None = None

    for day in range(days):
        today = as_of + timedelta(days=day)
        while next_arrival < len(pending) and pending[next_arrival].arrival_date <= today:
            arrival = pending[next_arrival]
            next_arrival += 1
            if arrival.quantity > 0:
                quantity[arrival.key] = float(arrival.quantity)
                expiry[arrival.key] = None
                active.append(arrival.key)
        for key in active:
            limit = expiry[key]
            if limit is not None and limit <= today and quantity[key] > 0:
                expired[key] += quantity[key]
                expired_total += quantity[key]
                quantity[key] = 0.0

        available = sum(quantity[key] for key in active)
        if daily_demand > 0 and available < daily_demand - _EPS:
            if stockout is None:
                stockout = day + available / daily_demand
            unmet += daily_demand - available
        take = min(daily_demand, available)
        remaining = take
        for key in active:
            if remaining <= _EPS:
                break
            used = min(quantity[key], remaining)
            quantity[key] -= used
            consumed[key] += used
            remaining -= used
        end_stock.append(max(available - take, 0.0))
        cumulative.append(expired_total)

    return SimulationResult(end_stock, cumulative, stockout, dict(consumed), dict(expired), unmet)
