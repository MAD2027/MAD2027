"""한 번 주행(녹화 하나)의 지표를 모아 한 줄로 만든다 (41번 계획서 3장, 5.2절 3번).

입력은 RunLog (공통 메시지 ControlDebug·EgoState 에서 뽑은 배열). ROS 없이 동작한다.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from mad_metrics import metrics
from mad_metrics.alignment import Segment, arc_length, project


@dataclass
class RunLog:
    """주행 한 번의 시계열. 제어 쪽(ControlDebug)과 차량 상태(EgoState)는 시각이 달라 따로 둔다."""

    # ControlDebug
    t: np.ndarray
    cte: np.ndarray
    heading_error: np.ndarray
    target_steer: np.ndarray
    actual_steer: np.ndarray
    target_speed: np.ndarray
    actual_speed: np.ndarray
    param_version: str = ""
    # EgoState (없으면 빈 배열)
    ego_t: np.ndarray = field(default_factory=lambda: np.array([]))
    ego_xy: np.ndarray = field(default_factory=lambda: np.zeros((0, 2)))
    ego_speed: np.ndarray = field(default_factory=lambda: np.array([]))
    ego_yaw_rate: np.ndarray = field(default_factory=lambda: np.array([]))


def station(log: RunLog, path_xy=None) -> np.ndarray:
    """제어 시각마다의 경로 위치 s [m].

    기준 경로(path_xy)가 있으면 차량 위치를 투영하고, 없으면 차량이 달린 누적 거리를 쓴다.
    EgoState 가 없으면 실제 속도를 적분한다.
    """
    if log.ego_t.size >= 2:
        if path_xy is not None:
            s_ego, _ = project(path_xy, log.ego_xy)
        else:
            s_ego = arc_length(log.ego_xy)
        return np.interp(log.t, log.ego_t, s_ego)
    dt = np.diff(log.t, prepend=log.t[0])
    return np.cumsum(np.asarray(log.actual_speed, dtype=float) * dt)


def _block(log: RunLog, mask: np.ndarray, steer_limit: float, cte_deadband: float) -> dict:
    t = log.t[mask]
    out = {}
    cte = metrics.error_stats(log.cte[mask])
    out.update({f"cte_{k}": v for k, v in cte.as_dict().items() if k != "count"})
    out["heading_error_rms"] = metrics.error_stats(log.heading_error[mask]).rms
    out["cte_sign_changes"] = metrics.sign_changes(log.cte[mask], cte_deadband)
    steer_rate = metrics.rate_stats(t, log.actual_steer[mask]) if t.size >= 2 else metrics.error_stats([])
    out["steer_rate_rms"] = steer_rate.rms
    out["steer_rate_max"] = steer_rate.max
    out["steer_saturation_ratio"] = metrics.saturation_ratio(log.actual_steer[mask], steer_limit)
    if t.size >= 3:
        out.update(metrics.longitudinal(t, log.target_speed[mask], log.actual_speed[mask]))
    else:
        out.update({"speed_error_rms": float("nan"), "max_decel": float("nan"), "jerk_rms": float("nan")})
    out["time"] = metrics.lap_time(t)
    out["samples"] = int(t.size)
    return out


def run_metrics(
    log: RunLog,
    steer_limit: float,
    segments: list[Segment] | None = None,
    path_xy=None,
    cte_deadband: float = 0.05,
) -> dict:
    """주행 전체와 구간별 지표.

    steer_limit: 최대 조향각 [rad] (차량 제원 파일의 값). cte_deadband: 부호 반전에서 무시할 CTE [m].
    반환: {"param_version", "total": {...}, "segments": {이름: {...}}}
    """
    n = log.t.size
    total = _block(log, np.ones(n, dtype=bool), steer_limit, cte_deadband)
    if n >= 10:
        total["steer_delay"] = metrics.estimate_delay(log.t, log.target_steer, log.actual_steer)
    else:
        total["steer_delay"] = float("nan")
    if log.ego_t.size >= 2 and log.ego_speed.size == log.ego_t.size and log.ego_yaw_rate.size == log.ego_t.size:
        # 횡가속도 ≈ 속도 × 요레이트 (IMU 횡가속도가 녹화에 없을 때의 근사)
        lat = np.asarray(log.ego_speed) * np.asarray(log.ego_yaw_rate)
        total["lateral_accel_max"] = metrics.error_stats(lat).max
        total["yaw_rate_max"] = metrics.error_stats(log.ego_yaw_rate).max

    result = {"param_version": log.param_version, "total": total, "segments": {}}
    if segments:
        s = station(log, path_xy)
        for seg in segments:
            mask = seg.mask(s)
            block = _block(log, mask, steer_limit, cte_deadband)
            block["kind"] = seg.kind
            result["segments"][seg.name] = block
    return result


def flatten(result: dict, conditions: dict | None = None) -> dict:
    """CSV 한 줄용 평탄화: 조건 + 파라미터 버전 + 전체 지표 + 구간 지표(<구간>.<지표>)."""
    row = dict(conditions or {})
    row["param_version"] = result.get("param_version", "")
    row.update(result["total"])
    for name, block in result.get("segments", {}).items():
        for key, value in block.items():
            row[f"{name}.{key}"] = value
    return row
