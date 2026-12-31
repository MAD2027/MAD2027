"""주행 지표 계산 (41번 계획서 3장). ROS 없이 numpy 배열만 받는다.

실차 녹화와 시뮬레이션 녹화에 같은 함수를 써야 비교가 의미 있다. 지표를 바꾸면 양쪽 결과를 모두 다시 낸다.
단위는 SI (m, rad, s, m/s). 시간 배열 t 는 초 단위, 오름차순.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass

import numpy as np


# 빠진 값(NaN)을 이웃 값으로 이어도 되는 가장 긴 시간 [s]. 0.5초면 10~20Hz 토픽에서 몇 개가 빠진 정도이고,
# 20km/h 에서 약 3m 라 구간(수십 m) 경계가 크게 어긋나지 않는다. 더 길면 그 사이에 무슨 일이 있었는지 알 수 없다.
MAX_GAP_SEC = 0.5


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
    if arr.size == 0:
        return float("nan")  # 값이 하나도 없는데 0 이면 흔들림이 없는 것처럼 보인다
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
    NaN·inf 가 낀 구간은 상관에서 뺀다. 남은 구간이 전체 시간의 절반보다 짧으면 NaN.
    """
    t = np.asarray(t, dtype=float)
    target = np.asarray(target, dtype=float)
    actual = np.asarray(actual, dtype=float)
    finite = np.isfinite(target) & np.isfinite(actual)
    if np.count_nonzero(finite) < 2:
        return float("nan")
    grid, a = resample(t[finite], target[finite], dt)
    _, b = resample(t[finite], actual[finite], dt)
    ok = np.interp(grid, t, finite.astype(float)) > 1.0 - 1e-9  # 빠진 값을 보간으로 메운 곳은 쓰지 않는다
    if np.count_nonzero(ok) < 0.5 * (t[-1] - t[0]) / dt:  # 녹화 전체 시간의 절반
        return float("nan")
    a = a - a[ok].mean()
    b = b - b[ok].mean()
    if np.std(a[ok]) < 1e-9 or np.std(b[ok]) < 1e-9:
        return float("nan")
    max_lag = min(round(max_delay / dt), a.size - 2)
    best_lag, best = 0, -np.inf
    for lag in range(max_lag + 1):
        both = ok[: a.size - lag] & ok[lag:]
        x = a[: a.size - lag][both]
        y = b[lag:][both]
        denom = np.sqrt(np.sum(x * x) * np.sum(y * y))
        if denom <= 0:
            continue
        corr = float(np.sum(x * y) / denom)
        if corr > best:
            best, best_lag = corr, lag
    return best_lag * dt if np.isfinite(best) else float("nan")  # 견줄 구간이 없으면 0 이 아니라 NaN


def _long_nan_run(t: np.ndarray, known: np.ndarray) -> bool:
    """NaN 때문에 MAX_GAP_SEC 보다 길게 값이 없는 곳이 있는지 (처음·끝 포함)."""
    if known.all() or not known.any():
        return False
    i = np.flatnonzero(known)
    if t[i[0]] - t[0] > MAX_GAP_SEC or t[-1] - t[i[-1]] > MAX_GAP_SEC:
        return True
    return bool(np.any((np.diff(i) > 1) & (np.diff(t[i]) > MAX_GAP_SEC)))


def longitudinal(t, target_speed, actual_speed) -> dict:
    """종방향 지표: 속도 추종 오차 RMS [m/s], 최대 감속도 [m/s², 양수], 저크 RMS [m/s³]."""
    err = np.asarray(actual_speed, dtype=float) - np.asarray(target_speed, dtype=float)
    t = np.asarray(t, dtype=float)
    speed = np.asarray(actual_speed, dtype=float)
    known = np.isfinite(speed)
    mid, accel = derivative(t[known], speed[known])  # NaN 을 두면 max(0.0, nan) 이 0.0 이 된다
    max_decel = float(max(0.0, -accel.min())) if accel.size else float("nan")
    jerk = derivative(mid, accel)[1] if accel.size >= 2 else np.array([])
    if _long_nan_run(t, known):
        max_decel, jerk = float("nan"), np.array([])  # 긴 빈틈 안의 감속·저크는 알 수 없다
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
