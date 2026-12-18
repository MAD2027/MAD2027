import math

import numpy as np
import pytest

from mad_metrics import metrics


def test_error_stats_basic():
    s = metrics.error_stats([1.0, -1.0, 3.0, -3.0])
    assert s.mean == pytest.approx(2.0)
    assert s.rms == pytest.approx(math.sqrt(5.0))
    assert s.max == pytest.approx(3.0)
    assert s.count == 4


def test_error_stats_ignores_nan_and_empty():
    assert metrics.error_stats([np.nan, 2.0]).count == 1
    empty = metrics.error_stats([])
    assert empty.count == 0 and math.isnan(empty.rms)


def test_sign_changes_with_deadband():
    assert metrics.sign_changes([0.2, -0.2, 0.2, -0.2]) == 3
    # 0.01 은 불감대 안이라 무시 → +, +, - 한 번만 바뀜
    assert metrics.sign_changes([0.2, 0.01, -0.01, 0.3, -0.2], deadband=0.05) == 1


def test_rate_stats_constant_slope():
    t = np.linspace(0, 1, 11)
    s = metrics.rate_stats(t, 0.5 * t)
    assert s.rms == pytest.approx(0.5)
    assert s.max == pytest.approx(0.5)


def test_derivative_length_mismatch():
    with pytest.raises(ValueError):
        metrics.derivative([0, 1, 2], [0, 1])


def test_saturation_ratio():
    assert metrics.saturation_ratio([0.0, 0.4, -0.4, 0.1], limit=0.4) == pytest.approx(0.5)
    with pytest.raises(ValueError):
        metrics.saturation_ratio([0.1], limit=0.0)


def test_estimate_delay_recovers_known_lag():
    t = np.arange(0, 10, 0.02)
    target = np.sin(2 * np.pi * 0.5 * t) + 0.3 * np.sin(2 * np.pi * 1.3 * t)
    lag = 0.12
    actual = np.interp(t - lag, t, target)
    assert metrics.estimate_delay(t, target, actual, max_delay=0.5) == pytest.approx(lag, abs=0.011)


def test_estimate_delay_flat_input_is_nan():
    t = np.arange(0, 2, 0.02)
    assert math.isnan(metrics.estimate_delay(t, np.zeros_like(t), np.zeros_like(t)))


def test_longitudinal():
    t = np.linspace(0, 4, 41)
    actual = np.clip(10 - 2.0 * t, 0, None)  # 2 m/s² 로 감속
    out = metrics.longitudinal(t, actual + 0.1, actual)
    assert out["speed_error_rms"] == pytest.approx(0.1)
    assert out["max_decel"] == pytest.approx(2.0)


def test_latency_and_lap_time():
    assert metrics.latency_stats([0.0, 1.0], [0.05, 1.07]).max == pytest.approx(0.07)
    assert metrics.lap_time([3.0, 4.0, 10.0]) == pytest.approx(7.0)
