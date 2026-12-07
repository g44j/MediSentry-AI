"""Tunable parameters for the intelligence engine (all deterministic)."""

from dataclasses import dataclass


@dataclass(frozen=True)
class EngineConfig:
    # --- forecasting ---
    forecast_window_days: int = 28  # most recent days used to estimate demand
    forecast_half_life_days: float = 10.0  # a day's weight halves every 10 days of age
    min_history_days: int = 14  # fewer observations than this => cannot forecast
    horizons: tuple[int, ...] = (7, 14, 30)
    # --- stock simulation / risk ---
    simulation_days: int = 120
    planning_horizon_days: int = 30
    critical_days: float = 7.0
    high_days: float = 14.0
    medium_days: float = 30.0
    delayed_shipment_buffer_days: int = 3  # extra days assumed for shipments marked "delayed"
    # --- expiry ---
    expiry_windows: tuple[int, ...] = (30, 60, 90)
    expiry_simulation_cap_days: int = 1100
    min_shelf_life_at_arrival_days: int = 14  # a transferred batch must still have this long
    # --- redistribution ---
    default_donor_protection_days: int = 7  # used when a medicine has no supplier lead time
    # --- procurement ---
    procurement_cover_days: int = 30  # extra days of demand ordered above the reorder level
    weights_normal: tuple[float, float, float] = (0.40, 0.30, 0.30)  # lead time, reliability, price
    weights_urgent: tuple[float, float, float] = (0.60, 0.25, 0.15)

    def __post_init__(self) -> None:
        if self.forecast_window_days < 1 or self.min_history_days < 1:
            raise ValueError("forecast window and minimum history must be positive")
        if self.min_history_days > self.forecast_window_days:
            raise ValueError("min_history_days cannot exceed forecast_window_days")
        if self.forecast_half_life_days <= 0:
            raise ValueError("forecast half-life must be positive")
        if not self.horizons or any(h < 1 for h in self.horizons):
            raise ValueError("horizons must be positive")
        if not (0 < self.critical_days <= self.high_days <= self.medium_days):
            raise ValueError("risk thresholds must satisfy 0 < critical <= high <= medium")
        if self.simulation_days < max(self.horizons):
            raise ValueError("simulation_days must cover the longest horizon")
        if self.min_shelf_life_at_arrival_days < 0 or self.delayed_shipment_buffer_days < 0:
            raise ValueError("shelf-life and delay buffers cannot be negative")


DEFAULT_CONFIG = EngineConfig()
