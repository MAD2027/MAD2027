import math

import numpy as np
import pytest

from mad_metrics.alignment import Segment
from mad_metrics.report import RunLog, flatten, run_metrics, station


def make_log(with_ego=True):
    t = np.arange(0, 10, 0.05)
    speed = np.full_like(t, 2.0)
    steer = 0.2 * np.sin(t)
    log = RunLog(
        t=t,
        cte=0.1 * np.sin(3 * t),
        heading_error=np.full_like(t, 0.02),
        target_steer=steer,
        actual_steer=np.interp(t - 0.1, t, steer),
        target_speed=speed,
        actual_speed=speed,
        param_version="v3",
    )
    if with_ego:
        log.ego_t = t
        log.ego_xy = np.stack([2.0 * t, np.zeros_like(t)], axis=1)
        log.ego_speed = speed
        log.ego_yaw_rate = np.full_like(t, 0.5)
    return log


def test_station_from_ego_and_from_speed():
    log = make_log()
    assert station(log)[-1] == pytest.approx(2.0 * log.t[-1])
    no_ego = make_log(with_ego=False)
    assert station(no_ego)[-1] == pytest.approx(2.0 * no_ego.t[-1], rel=0.01)


def test_run_metrics_total_and_segments():
    log = make_log()
    segs = [Segment("a", "straight", 0.0, 10.0), Segment("b", "curve", 10.0, 100.0)]
    out = run_metrics(log, steer_limit=0.4, segments=segs)
    total = out["total"]
    assert out["param_version"] == "v3"
    assert total["cte_max"] == pytest.approx(0.1, abs=1e-3)
    assert total["steer_delay"] == pytest.approx(0.1, abs=0.011)
    assert total["lateral_accel_max"] == pytest.approx(1.0)
    assert total["steer_saturation_ratio"] == 0.0
    assert out["segments"]["a"]["samples"] == 100  # s < 10 m = 5 s
    assert out["segments"]["b"]["kind"] == "curve"


def test_empty_segment_gives_nan():
    out = run_metrics(make_log(), 0.4, [Segment("far", "straight", 1000.0, 2000.0)])
    assert out["segments"]["far"]["samples"] == 0
    assert math.isnan(out["segments"]["far"]["cte_rms"])


def test_flatten():
    out = run_metrics(make_log(), 0.4, [Segment("a", "straight", 0.0, 10.0)])
    row = flatten(out, {"source": "real"})
    assert row["source"] == "real" and row["param_version"] == "v3"
    assert "cte_rms" in row and "a.cte_rms" in row
