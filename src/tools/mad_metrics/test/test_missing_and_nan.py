"""빠진 값(NaN)과 빠진 토픽이 있을 때 좋아 보이는 틀린 숫자를 내지 않는지 (ROS 없이)."""

import math

import numpy as np
import pytest

from mad_metrics import metrics
from mad_metrics.alignment import Segment
from mad_metrics.report import RunLog, flatten, run_metrics

NAN = float("nan")


def signals():
    t = np.arange(0, 10, 0.05)
    target = 0.2 * np.sin(t)
    actual = 0.2 * np.sin(t - 0.1)
    return t, target, actual


def make_log(**change):
    t, target, actual = signals()
    speed = np.clip(2.0 - np.maximum(0, np.arange(t.size) - 150) * 0.1, 0, None)
    values = dict(
        t=t, cte=0.1 * np.sin(3 * t), heading_error=np.zeros_like(t), target_steer=target, actual_steer=actual,
        target_speed=np.full_like(t, 2.0), actual_speed=speed, ego_t=t,
        ego_xy=np.column_stack([2.0 * t, np.zeros_like(t)]), ego_speed=np.full_like(t, 2.0), ego_yaw_rate=np.full_like(t, 0.5),
    )
    values.update(change)
    return RunLog(**values)


def with_nan(values, index):
    out = np.array(values, dtype=float)
    out[index] = NAN
    return out


@pytest.mark.parametrize("name", ["target", "actual"])
def test_delay_with_one_nan_is_still_right(name):
    t, target, actual = signals()
    if name == "target":
        target = with_nan(target, 0)
    else:
        actual = with_nan(actual, 50)
    assert metrics.estimate_delay(t, target, actual) == pytest.approx(0.1, abs=0.011)


@pytest.mark.parametrize("index", [slice(None), slice(0, 150), slice(50, None), slice(0, None, 2)])
def test_delay_is_nan_when_mostly_missing(index):
    t, target, actual = signals()
    assert math.isnan(metrics.estimate_delay(t, target, with_nan(actual, index)))


def test_max_decel_with_nan_is_not_zero():
    log = make_log()
    result = run_metrics(make_log(actual_speed=with_nan(log.actual_speed, 20)), 0.4)
    assert result["total"]["max_decel"] == pytest.approx(2.0)


def test_all_nan_is_not_reported_as_no_oscillation():
    result = run_metrics(make_log(cte=with_nan(make_log().cte, slice(None))), 0.4)
    assert math.isnan(result["total"]["cte_sign_changes"])


@pytest.mark.parametrize("ego", [True, False])
def test_one_nan_does_not_empty_later_segments(ego):
    segments = [Segment("a", "straight", 0.0, 10.0), Segment("b", "curve", 10.0, 30.0)]
    log = make_log()
    if ego:
        change = {"ego_xy": with_nan(log.ego_xy, (20, 0))}
    else:
        change = {"ego_t": np.array([]), "ego_xy": np.zeros((0, 2)), "actual_speed": with_nan(log.actual_speed, 20)}
    expected = run_metrics(make_log(**{k: v for k, v in change.items() if k == "ego_t"}), 0.4, segments)
    result = run_metrics(make_log(**change), 0.4, segments)
    if ego:
        assert [b["samples"] for b in result["segments"].values()] == [b["samples"] for b in expected["segments"].values()]
    else:
        assert result["segments"]["b"]["samples"] > 50


def test_nonfinite_values_are_counted():
    log = make_log()
    result = run_metrics(make_log(actual_steer=with_nan(log.actual_steer, [1, 2]), ego_yaw_rate=with_nan(log.ego_yaw_rate, 3)), 0.4)
    assert result["nonfinite"] == {"/control/debug actual_steer": 2, "/ego_state yaw_rate": 1}
    assert flatten(result)["nonfinite_samples"] == 3
    clean = run_metrics(make_log(), 0.4)
    assert clean["nonfinite"] == {} and flatten(clean)["nonfinite_samples"] == 0


def test_without_control_debug_ego_metrics_remain():
    empty = np.array([])
    log = make_log(t=empty, cte=empty, heading_error=empty, target_steer=empty, actual_steer=empty,
                   target_speed=empty, actual_speed=empty)
    result = run_metrics(log, 0.4, [Segment("a", "straight", 0.0, 10.0)])
    assert result["total"]["lateral_accel_max"] == pytest.approx(1.0)
    assert math.isnan(result["total"]["cte_rms"]) and math.isnan(result["total"]["cte_sign_changes"])
    assert result["segments"]["a"]["samples"] == 0


SEGMENTS = [Segment("a", "straight", 0.0, 10.0), Segment("b", "curve", 10.0, 30.0)]  # 2 m/s: a 는 0~5초, b 는 5~10초


def position_lost(rows, path=None):
    log = make_log()
    return run_metrics(make_log(ego_xy=with_nan(log.ego_xy, (rows, 0))), 0.4, SEGMENTS, path)


PATH = np.column_stack([np.arange(0.0, 41.0), np.zeros(41)])


@pytest.mark.parametrize("path", [None, PATH])
def test_position_lost_until_end_is_not_counted_into_last_segment(path):
    result = position_lost(slice(60, None), path)  # 3초부터 끝까지
    a, b = result["segments"]["a"], result["segments"]["b"]
    assert a["samples"] <= 63 and b["samples"] == 0
    assert math.isnan(a["time"])  # 중간에 잘린 구간 시간은 내지 않는다
    assert result["unlocated_samples"] >= 135


def test_position_lost_at_start():
    with_path = position_lost(slice(0, 150), PATH)["segments"]  # 처음 7.5초
    assert with_path["a"]["samples"] == 0 and 48 <= with_path["b"]["samples"] <= 53
    assert math.isnan(with_path["b"]["time"])
    without = position_lost(slice(0, 150))["segments"]  # 출발점부터의 거리를 알 수 없다
    assert [b["samples"] for b in without.values()] == [0, 0]


def test_long_gap_in_the_middle():
    without = position_lost(slice(40, 140))["segments"]  # 2~7초, 경로 없음: 그 뒤 누적 거리는 모른다
    assert without["a"]["samples"] <= 43 and without["b"]["samples"] == 0
    with_path = position_lost(slice(40, 140), PATH)["segments"]  # 경로가 있으면 위치가 돌아온 뒤는 안다
    assert 58 <= with_path["b"]["samples"] <= 62


def test_speed_integration_stops_at_long_gap():
    log = make_log()
    speed = with_nan(np.full_like(log.t, 2.0), slice(60, None))
    change = dict(ego_t=np.array([]), ego_xy=np.zeros((0, 2)), actual_speed=speed)
    result = run_metrics(make_log(**change), 0.4, SEGMENTS)
    assert result["segments"]["a"]["samples"] <= 63 and result["segments"]["b"]["samples"] == 0


def test_short_gap_is_bridged():
    result = position_lost(slice(90, 98))  # 0.4초
    assert [b["samples"] for b in result["segments"].values()] == [100, 100]
    assert result["segments"]["a"]["time"] == pytest.approx(4.95)
    assert result["unlocated_samples"] == 0


def decel_log():
    t = np.arange(600) * 0.05
    speed = np.clip(2.0 - np.maximum(0, np.arange(600) - 300) * 0.05, 0, None)  # 1 m/s^2 감속
    return t, np.full(600, 2.0), speed


def test_max_decel_with_every_other_sample_missing():
    t, target, speed = decel_log()
    assert metrics.longitudinal(t, target, with_nan(speed, slice(301, 340, 2)))["max_decel"] == pytest.approx(1.0)


@pytest.mark.parametrize("rows", [slice(300, 340), slice(0, 340), slice(300, None)])
def test_max_decel_is_nan_when_long_stretch_missing(rows):
    t, target, speed = decel_log()
    assert math.isnan(metrics.longitudinal(t, target, with_nan(speed, rows))["max_decel"])


@pytest.mark.parametrize("path", [None, PATH])
def test_all_positions_nan_is_not_replaced_by_speed_integration(path):
    result = position_lost(slice(None), path)
    assert [b["samples"] for b in result["segments"].values()] == [0, 0]
    assert result["unlocated_samples"] == 200


def test_ego_starting_late_loses_only_the_early_samples():
    log = make_log()
    late = dict(ego_t=log.ego_t[20:], ego_xy=log.ego_xy[20:] - log.ego_xy[20],
                ego_speed=log.ego_speed[20:], ego_yaw_rate=log.ego_yaw_rate[20:])  # 1초 뒤부터
    result = run_metrics(make_log(**late), 0.4, SEGMENTS)
    a, b = result["segments"]["a"], result["segments"]["b"]
    assert result["unlocated_samples"] == 18 and a["samples"] > 90 and b["samples"] > 70
    assert math.isnan(a["time"])


@pytest.mark.parametrize("kind", ["메시지 없음", "NaN"])
def test_hole_inside_a_segment_blanks_that_segment(kind):
    """구간 한가운데를 모르면 남은 표본만으로 낸 값이 정상처럼 보이면 안 된다."""
    t = np.arange(0, 16, 0.05)
    hole = (t >= 9) & (t < 12)
    cte = np.where((t >= 10) & (t < 11), 1.05, 0.05)
    speed = 3.0 - np.clip(t - 10, 0, 0.5) * 3.0  # 10초부터 3 m/s^2 감속
    x = np.concatenate([[0.0], np.cumsum(speed[1:] * 0.05)])
    xy = np.column_stack([x, np.zeros_like(x)])
    ego_t = t
    if kind == "NaN":
        xy = with_nan(xy, (hole, 0))
    else:
        ego_t, xy = t[~hole], xy[~hole]
    zero = np.zeros_like(t)
    log = make_log(t=t, cte=cte, heading_error=zero, target_steer=zero, actual_steer=zero, target_speed=np.full_like(t, 3.0),
                   actual_speed=speed, ego_t=ego_t, ego_xy=xy, ego_speed=np.full(ego_t.size, 2.0), ego_yaw_rate=np.zeros(ego_t.size))
    segments = [Segment("a", "straight", 0.0, 10.0), Segment("b", "curve", 10.0, 40.0)]
    result = run_metrics(log, 0.4, segments, PATH)
    b = result["segments"]["b"]
    for key in ("cte_rms", "cte_max", "max_decel", "jerk_rms", "cte_sign_changes", "speed_error_rms", "time"):
        assert math.isnan(b[key]), key
    assert b["samples"] > 0 and b["kind"] == "curve"
    assert result["incomplete_segments"] == ["b"] and flatten(result)["incomplete_segments"] == "b"
    assert result["segments"]["a"]["cte_max"] == pytest.approx(0.05)


def test_clean_run_has_no_incomplete_segment():
    assert run_metrics(make_log(), 0.4, SEGMENTS)["incomplete_segments"] == []


@pytest.mark.parametrize("rows", [slice(300, 340), slice(None)])
def test_jerk_is_blank_when_max_decel_is(rows):
    t, target, speed = decel_log()
    result = metrics.longitudinal(t, target, with_nan(speed, rows))
    assert math.isnan(result["max_decel"]) and math.isnan(result["jerk_rms"])
