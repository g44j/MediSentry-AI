"""Demand forecasting: exponentially weighted moving average of recent daily use."""

from dataclasses import dataclass

import numpy as np
import pandas as pd

from app.services.config import DEFAULT_CONFIG, EngineConfig


class ForecastDataError(ValueError):
    """Base class for data problems that stop a forecast."""


class InsufficientDataError(ForecastDataError):
    """Too little history to forecast."""


class InvalidDataError(ForecastDataError):
    """History contains negative or missing values."""


@dataclass(frozen=True)
class DemandForecast:
    average_daily: float
    std_daily: float
    observations_used: int
    method: str
    horizon_demand: dict[int, float]


def forecast_demand(consumption: pd.Series, config: EngineConfig = DEFAULT_CONFIG) -> DemandForecast:
    """Forecast average daily demand.

    Method: take the last `forecast_window_days` observations and weight each by
    0.5 ** (age_in_days / half_life). The result is a flat daily forecast, so a
    horizon of h days needs average_daily * h units. Weekday patterns are not modelled.
    """
    if consumption is None or len(consumption) == 0:
        raise InsufficientDataError("no consumption history is available")
    values = np.asarray(consumption.sort_index().to_numpy(), dtype=float)
    if np.isnan(values).any() or (values < 0).any():
        raise InvalidDataError("consumption history contains negative or missing values")
    window = values[-config.forecast_window_days:]
    if len(window) < config.min_history_days:
        raise InsufficientDataError(
            f"only {len(window)} days of history; at least {config.min_history_days} are required")

    ages = np.arange(len(window) - 1, -1, -1, dtype=float)  # 0 = most recent day
    weights = 0.5 ** (ages / config.forecast_half_life_days)
    average = float(np.average(window, weights=weights))
    std = float(np.sqrt(np.average((window - average) ** 2, weights=weights)))
    return DemandForecast(
        average_daily=average, std_daily=std, observations_used=len(window),
        method=(f"exponentially weighted moving average over the last {len(window)} days "
                f"(half-life {config.forecast_half_life_days:g} days)"),
        horizon_demand={h: average * h for h in config.horizons},
    )
