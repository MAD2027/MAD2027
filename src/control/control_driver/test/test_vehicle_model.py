"""속도·조향 → 펄스 변환 (ROS 없이 확인)."""

from dataclasses import fields

import pytest
from control_driver.vehicle_model import DEFAULTS, ScaleModel


def model(**kw) -> ScaleModel:
    return ScaleModel.from_dict({**DEFAULTS, **kw})


def test_defaults_match_dataclass():
    assert set(DEFAULTS) == {f.name for f in fields(ScaleModel)}
    assert ScaleModel.from_dict(DEFAULTS) == ScaleModel()


def test_steer_mapping_and_clamp():
    m = model()
    assert m.steer_us(0.0) == 1500
    assert m.steer_us(0.40) == 1900  # 왼쪽 최대
    assert m.steer_us(-0.20) == 1300
    assert m.steer_us(5.0) == 1900  # 최대 조향각에서 자른다
    assert m.steer_us(float("nan")) == 1500


def test_steer_invert_and_trim():
    m = model(steer_invert=True, steer_center_us=1520.0)
    assert m.steer_us(0.0) == 1520
    assert m.steer_us(0.40) == 1120


def test_drive_neutral_deadband_and_cap():
    m = model()
    assert m.drive_us(0.0) == 1500
    assert m.drive_us(0.5) == 1500 + 30 + 30  # 불감대 + 0.5 m/s × 60
    assert m.drive_us(100.0) == 1500 + 30 + 180  # max_speed_mps 3.0 에서 자른다
    assert model(max_speed_mps=10.0).drive_us(10.0) == 1800  # drive_forward_max_us 상한


def test_reverse_blocked_unless_allowed():
    assert model().drive_us(-1.0) == 1500
    assert model(allow_reverse=True).drive_us(-1.0) == 1500 - 90
    assert model(drive_invert=True).drive_us(1.0) == 1500 - 90


def test_ramp_limits_only_acceleration():
    m = model(max_accel_mps2=2.0)
    assert m.ramp(0.0, 3.0, 0.1) == pytest.approx(0.2)
    assert m.ramp(2.0, 0.0, 0.1) == 0.0  # 감속·정지는 바로
    assert m.ramp(1.0, 0.5, 0.1) == 0.5
    assert m.ramp(1.0, -1.0, 0.1) == 0.0  # 방향 전환은 0 을 거친다
    assert m.ramp(0.0, 1.0, -1.0) == 0.0  # 시간이 거꾸로 가도 가속하지 않는다


@pytest.mark.parametrize(
    "bad",
    [
        {"max_steer_rad": 0.0},
        {"drive_us_per_mps": -1.0},
        {"drive_deadband_us": -5.0},
        {"steer_range_us": 800.0},  # 700~2300 µs → 범위 밖
        {"max_speed_mps": float("nan")},
        {"drive_us_per_mps": float("inf")},
        {"drive_neutral_us": 2000.0},  # 2300 µs 까지 → 범위 밖
    ],
)
def test_validation_rejects(bad):
    with pytest.raises(ValueError):
        model(**bad)


def test_unknown_key_rejected():
    with pytest.raises(ValueError, match="모르는 설정"):
        ScaleModel.from_dict({**DEFAULTS, "steer_centre_us": 1500.0})
