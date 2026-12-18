"""주행 지표 계산 (41번 계획서 3장). ROS 없이 numpy 배열만 받는다.

실차 녹화와 시뮬레이션 녹화에 같은 함수를 써야 비교가 의미 있다. 지표를 바꾸면 양쪽 결과를 모두 다시 낸다.
단위는 SI (m, rad, s, m/s). 시간 배열 t 는 초 단위, 오름차순.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass

import numpy as np


@dataclass
class ErrorStats:
    """오차 크기 통계. 모두 절댓값 기준 (rms 는 부호와 무관)."""

    mean: float
    rms: float
    p95: float
    max: float
    count: int

    def as_dict(self) -> dict:
        return asdict(self)


def _array(values) -> np.ndarray:
    arr = np.asarray(values, dtype=float).ravel()
    return arr[np.isfinite(arr)]


def error_stats(values) -> ErrorStats:
    """횡오차(CTE)·헤딩 오차 등의 평균(절댓값)·RMS·95%·최대. NaN 은 뺀다. 값이 없으면 모두 NaN."""
    arr = _array(values)
    if arr.size == 0:
        nan = float("nan")
        return ErrorStats(nan, nan, nan, nan, 0)
    absv = np.abs(arr)
    return ErrorStats(
        mean=float(absv.mean()),
        rms=float(np.sqrt(np.mean(arr**2))),
        p95=float(np.percentile(absv, 95)),
        max=float(absv.max()),
        count=int(arr.size),
    )


def sign_changes(values, deadband: float = 0.0) -> int:
    """부호 반전 횟수 (좌우 흔들림). |값| <= deadband 인 표본은 부호가 없는 것으로 보고 건너뛴다."""
    arr = _array(values)
    signs = np.sign(arr[np.abs(arr) > deadband])
    if signs.size < 2:
        return 0
    return int(np.count_nonzero(signs[1:] != signs[:-1]))


def derivative(t, values) -> tuple[np.ndarray, np.ndarray]:
    """수치 미분. (구간 중앙 시각, 변화율). 시간 간격이 0 인 표본은 뺀다."""
    t = np.asarray(t, dtype=float)
    v = np.asarray(values, dtype=float)
    if t.shape != v.shape:
        raise ValueError(f"t 와 값의 길이가 다릅니다 ({t.size} != {v.size})")
    dt = np.diff(t)
    ok = dt > 0
    rate = np.diff(v)[ok] / dt[ok]
    mid = (t[1:][ok] + t[:-1][ok]) / 2.0
    return mid, rate


def rate_stats(t, values) -> ErrorStats:
    """변화율 통계 (예: 조향각 변화율 [rad/s] RMS·최대)."""
    _, rate = derivative(t, values)
    return error_stats(rate)


def saturation_ratio(values, limit: float, margin: float = 0.98) -> float:
    """|값| >= limit*margin 인 표본 비율 (조향 포화 시간 비율). 표본이 고르게 찍혔다고 본다."""
    arr = _array(values)
    if arr.size == 0:
        return float("nan")
    if limit <= 0:
        raise ValueError(f"limit 은 0 보다 커야 합니다 (현재 {limit})")
    return float(np.mean(np.abs(arr) >= limit * margin))


def resample(t, values, dt: float) -> tuple[np.ndarray, np.ndarray]:
    """일정한 간격 dt 로 선형 보간."""
    t = np.asarray(t, dtype=float)
    v = np.asarray(values, dtype=float)
    if t.size < 2:
        raise ValueError("표본이 2개 이상 필요합니다")
    grid = np.arange(t[0], t[-1] + dt / 2, dt)
    return grid, np.interp(grid, t, v)


def estimate_delay(t, target, actual, max_delay: float = 1.0, dt: float = 0.01) -> float:
    """목표 → 실제 지연 [s] 를 상호상관으로 추정 (예: 목표 조향각 → 실제 조향각).

    actual(t) ≈ target(t - delay) 인 delay 를 0 ~ max_delay 에서 찾는다.
    입력이 거의 변하지 않으면(직선 구간만 있으면) NaN.
    """
    _, a = resample(t, target, dt)
    _, b = resample(t, actual, dt)
    a = a - a.mean()
    b = b - b.mean()
    if np.std(a) < 1e-9 or np.std(b) < 1e-9:
        return float("nan")
    max_lag = min(round(max_delay / dt), a.size - 2)
    best_lag, best = 0, -np.inf
    for lag in range(max_lag + 1):
        x = a[: a.size - lag]
        y = b[lag:]
        denom = np.sqrt(np.sum(x * x) * np.sum(y * y))
        if denom <= 0:
            continue
        corr = float(np.sum(x * y) / denom)
        if corr > best:
            best, best_lag = corr, lag
    return best_lag * dt


def longitudinal(t, target_speed, actual_speed) -> dict:
    """종방향 지표: 속도 추종 오차 RMS [m/s], 최대 감속도 [m/s², 양수], 저크 RMS [m/s³]."""
    err = np.asarray(actual_speed, dtype=float) - np.asarray(target_speed, dtype=float)
    mid, accel = derivative(t, actual_speed)
    max_decel = float(max(0.0, -accel.min())) if accel.size else float("nan")
    jerk = derivative(mid, accel)[1] if accel.size >= 2 else np.array([])
    return {
        "speed_error_rms": error_stats(err).rms,
        "max_decel": max_decel,
        "jerk_rms": error_stats(jerk).rms,
    }


def lap_time(t) -> float:
    """전체 시간 [s]."""
    t = _array(t)
    return float(t[-1] - t[0]) if t.size >= 2 else float("nan")


def latency_stats(sensor_stamp, output_stamp) -> ErrorStats:
    """센서 측정 시각(header.stamp) → 출력 시각 지연 통계 [s]."""
    return error_stats(np.asarray(output_stamp, dtype=float) - np.asarray(sensor_stamp, dtype=float))
