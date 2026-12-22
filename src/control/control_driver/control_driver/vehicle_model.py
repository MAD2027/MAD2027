"""구동 명령(SI) → ESC·서보 PWM(µs) 변환 (ROS 의존성 없음 → 단위 테스트 용이).

가정: 구동은 RC 용 ESC, 조향은 RC 서보. 둘 다 1000~2000 µs 펄스(중립 약 1500 µs)로 움직인다.
ESC 는 속도를 직접 재지 않으므로 속도 → 펄스는 열린 루프(비례) 변환이다. 엔코더가 생기면 속도 제어를 더한다.
실제 값은 config/<차량>.yaml 에서 실측해 맞춘다 (아래 DEFAULTS 는 시작값).
"""

from __future__ import annotations

import math
from dataclasses import dataclass, fields

# ROS 파라미터 이름 = 이 표의 키. control_node 가 그대로 declare_parameter 한다.
DEFAULTS: dict[str, float | bool] = {
    # 조향 (서보)
    "steer_center_us": 1500.0,  # 바퀴가 곧게 서는 펄스 (직진 트림)
    "steer_range_us": 400.0,  # 최대 조향각일 때 중심에서 더하거나 빼는 펄스
    "max_steer_rad": 0.40,  # 바퀴 최대 조향각 [rad] (약 23°). 실측
    "steer_invert": False,  # true 면 왼쪽(+)이 펄스 감소 쪽
    # 구동 (ESC)
    "drive_neutral_us": 1500.0,  # 정지(중립) 펄스
    "drive_us_per_mps": 60.0,  # 1 m/s 당 더하는 펄스. 실측해 맞춘다 (열린 루프)
    "drive_deadband_us": 30.0,  # ESC 가 실제로 굴리기 시작하는 펄스 차이 (작은 속도도 움직이게)
    "drive_forward_max_us": 300.0,  # 전진 때 중립에서 더할 수 있는 최대 펄스 (안전 상한)
    "drive_reverse_max_us": 300.0,  # 후진 때 중립에서 뺄 수 있는 최대 펄스 (allow_reverse 일 때만)
    "drive_invert": False,  # true 면 전진이 펄스 감소 쪽
    "max_speed_mps": 3.0,  # 명령 속도 상한 [m/s]
    "max_accel_mps2": 2.0,  # 가속 제한 [m/s²] (감속·정지는 제한하지 않는다)
    "allow_reverse": False,  # 후진 허용
}


@dataclass(frozen=True)
class ScaleModel:
    steer_center_us: float = 1500.0
    steer_range_us: float = 400.0
    max_steer_rad: float = 0.40
    steer_invert: bool = False
    drive_neutral_us: float = 1500.0
    drive_us_per_mps: float = 60.0
    drive_deadband_us: float = 30.0
    drive_forward_max_us: float = 300.0
    drive_reverse_max_us: float = 300.0
    drive_invert: bool = False
    max_speed_mps: float = 3.0
    max_accel_mps2: float = 2.0
    allow_reverse: bool = False

    @classmethod
    def from_dict(cls, values: dict) -> ScaleModel:
        names = {f.name for f in fields(cls)}
        unknown = set(values) - names
        if unknown:
            raise ValueError(f"모르는 설정: {', '.join(sorted(unknown))}")
        model = cls(**values)
        model.validate()
        return model

    def validate(self) -> None:
        for f in fields(self):
            if not math.isfinite(getattr(self, f.name)):  # NaN 은 아래 크기 비교를 모두 통과한다
                raise ValueError(f"{f.name} 는 유한한 값이어야 합니다")
        if self.max_steer_rad <= 0 or self.steer_range_us <= 0:
            raise ValueError("max_steer_rad, steer_range_us 는 0 보다 커야 합니다")
        if self.drive_us_per_mps <= 0 or self.max_speed_mps <= 0 or self.max_accel_mps2 <= 0:
            raise ValueError("drive_us_per_mps, max_speed_mps, max_accel_mps2 는 0 보다 커야 합니다")
        if self.drive_deadband_us < 0 or self.drive_forward_max_us <= 0 or self.drive_reverse_max_us <= 0:
            raise ValueError("drive_deadband_us 는 0 이상, drive_*_max_us 는 0 보다 커야 합니다")
        # 출력 펄스가 RC 펄스 범위(800~2200 µs)를 벗어나지 않게
        for center, half in (
            (self.steer_center_us, self.steer_range_us),
            (self.drive_neutral_us, max(self.drive_forward_max_us, self.drive_reverse_max_us)),
        ):
            if center - half < 800.0 or center + half > 2200.0:
                raise ValueError(f"펄스 범위 {center - half:.0f}~{center + half:.0f} µs 가 800~2200 µs 를 벗어납니다")

    # ── 조향 ──
    def steer_us(self, steering_angle: float) -> int:
        """조향각 [rad, 왼쪽 +] → 서보 펄스 [µs]. 최대 조향각에서 자른다."""
        if not math.isfinite(steering_angle):
            steering_angle = 0.0
        ratio = max(-1.0, min(1.0, steering_angle / self.max_steer_rad))
        sign = -1.0 if self.steer_invert else 1.0
        return round(self.steer_center_us + sign * ratio * self.steer_range_us)

    # ── 구동 ──
    def limit_speed(self, speed: float) -> float:
        """명령 속도를 허용 범위로 자른다 (후진 미허용이면 0 이상)."""
        if not math.isfinite(speed):
            return 0.0
        low = -self.max_speed_mps if self.allow_reverse else 0.0
        return max(low, min(self.max_speed_mps, speed))

    def ramp(self, current: float, target: float, dt: float) -> float:
        """가속만 제한한다. 크기가 줄어드는 쪽(감속·정지)은 바로 따른다 (안전)."""
        if target * current < 0:
            return 0.0  # 방향이 바뀌면 한 번 0 을 거친다
        if abs(target) <= abs(current):
            return target
        step = self.max_accel_mps2 * max(0.0, dt)
        return current + max(-step, min(step, target - current))

    def drive_us(self, speed: float) -> int:
        """속도 [m/s] → ESC 펄스 [µs]. 0 이면 중립, 그 밖에는 불감대를 넘겨 실제로 굴러가게 한다."""
        speed = self.limit_speed(speed)
        if abs(speed) < 1e-3:
            return round(self.drive_neutral_us)
        limit = self.drive_forward_max_us if speed > 0 else self.drive_reverse_max_us
        offset = min(limit, self.drive_deadband_us + abs(speed) * self.drive_us_per_mps)
        sign = 1.0 if speed > 0 else -1.0
        if self.drive_invert:
            sign = -sign
        return round(self.drive_neutral_us + sign * offset)
