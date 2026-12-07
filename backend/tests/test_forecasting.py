import numpy as np
import pytest

from app.services.config import EngineConfig
from app.services.forecasting import InsufficientDataError, InvalidDataError, forecast_demand
from tests.intel_helpers import series


def test_constant_history_forecasts_the_constant():
    f = forecast_demand(series([10] * 30))
    assert f.average_daily == pytest.approx(10.0)
    assert f.std_daily == pytest.approx(0.0)
    assert f.observations_used == 28  # only the last 28 days are used


def test_horizons_are_average_times_days():
    f = forecast_demand(series([12] * 30))
    assert set(f.horizon_demand) == {7, 14, 30}
    assert f.horizon_demand[7] == pytest.approx(84)
    assert f.horizon_demand[14] == pytest.approx(168)
    assert f.horizon_demand[30] == pytest.approx(360)


def test_recent_days_weigh_more_known_values():
    values = [10] * 14 + [20] * 14
    expected_num = expected_den = 0.0
    for position, value in enumerate(values):  # independent hand calculation
        weight = 0.5 ** ((len(values) - 1 - position) / 10.0)
        expected_num += weight * value
        expected_den += weight
    result = forecast_demand(series(values)).average_daily
    assert result == pytest.approx(expected_num / expected_den)
    assert result > np.mean(values)  # leans towards the recent, higher demand


def test_only_the_recent_window_is_used():
    f = forecast_demand(series([1000] * 40 + [5] * 28))
    assert f.average_daily == pytest.approx(5.0)


def test_exactly_minimum_history_is_accepted():
    assert forecast_demand(series([3] * 14)).average_daily == pytest.approx(3.0)


@pytest.mark.parametrize("length", [0, 1, 13])
def test_too_little_history_is_rejected(length):
    with pytest.raises(InsufficientDataError):
        forecast_demand(series([5] * length))


def test_none_input_is_rejected():
    with pytest.raises(InsufficientDataError):
        forecast_demand(None)


def test_negative_or_missing_values_are_rejected():
    with pytest.raises(InvalidDataError):
        forecast_demand(series([5] * 20 + [-1]))
    with pytest.raises(InvalidDataError):
        forecast_demand(series([5] * 20 + [float("nan")]))


def test_unsorted_history_is_sorted_first():
    s = series([1] * 20 + [9] * 8)
    assert forecast_demand(s.sample(frac=1, random_state=1)).average_daily == pytest.approx(
        forecast_demand(s).average_daily)


@pytest.mark.parametrize("kwargs", [
    {"forecast_window_days": 0}, {"forecast_half_life_days": 0}, {"min_history_days": 99},
    {"horizons": ()}, {"critical_days": 20.0}, {"simulation_days": 10}])
def test_invalid_config_is_rejected(kwargs):
    with pytest.raises(ValueError):
        EngineConfig(**kwargs)
