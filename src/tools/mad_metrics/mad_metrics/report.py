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
    # 녹화에 없던 토픽
    missing_topics: list[str] = field(default_factory=list)
    # header.stamp 의 문제: "", "reversed", "zero" (bag.time_problem)
    time_problem: str = ""


# 위치를 아는 첫 시각 앞·마지막 시각 뒤로 값을 그대로 늘려 쓰는 한도 [s]. 두 토픽의 시작·끝 어긋남만 메운다.
EDGE_SEC = 0.1


def _on_control_times(t, known_t, values) -> np.ndarray:
    """known_t 의 값을 t 로 보간. 긴 빈틈과 처음·끝 밖은 NaN."""
    out = np.interp(t, known_t, values)
    after = np.searchsorted(known_t, t, side="right")
    inside = (after > 0) & (after < known_t.size)
    lo, hi = np.clip(after - 1, 0, None), np.clip(after, None, known_t.size - 1)
    gap = inside & (known_t[hi] - known_t[lo] > metrics.MAX_GAP_SEC + 1e-6) & (t > known_t[lo])
    outside = (t < known_t[0] - EDGE_SEC) | (t > known_t[-1] + EDGE_SEC)
    out[gap | outside] = np.nan
    return out


def _lost_after(start, known_t) -> float:
    """누적 거리를 알 수 있는 마지막 시각. start(값이 오기 시작한 시각)부터 모르면 -inf."""
    if known_t[0] - start > metrics.MAX_GAP_SEC:
        return -np.inf
    long = np.flatnonzero(np.diff(known_t) > metrics.MAX_GAP_SEC + 1e-6)
    return known_t[long[0]] if long.size else np.inf


def station(log: RunLog, path_xy=None) -> np.ndarray:
    """제어 시각마다의 경로 위치 s [m]. 알 수 없는 곳은 NaN.

    기준 경로(path_xy)가 있으면 차량 위치를 투영하고, 없으면 차량이 달린 누적 거리를 쓴다.
    EgoState 가 없으면 실제 속도를 적분한다. 누적 거리는 긴 빈틈 뒤부터 알 수 없다.
    """
    if log.t.size == 0:
        return np.array([])
    if log.ego_t.size >= 2:
        known = np.isfinite(log.ego_t) & np.isfinite(log.ego_xy).all(axis=1)
        if np.count_nonzero(known) < 2:
            return np.full(log.t.size, np.nan)  # 위치가 녹화됐는데 쓸 수 없으면 속도 적분으로 바꾸지 않는다
        known_t, xy = log.ego_t[known], log.ego_xy[known]
        if path_xy is not None:
            return _on_control_times(log.t, known_t, project(path_xy, xy)[0])
        s = _on_control_times(log.t, known_t, arc_length(xy))
        s[log.t > _lost_after(log.ego_t[0], known_t)] = np.nan
        return s
    speed = np.asarray(log.actual_speed, dtype=float)
    known = np.isfinite(speed)
    if not known.any():
        return np.full(log.t.size, np.nan)
    known_t = log.t[known]
    filled = np.interp(log.t, known_t, speed[known])
    s = np.cumsum(filled * np.diff(log.t, prepend=log.t[0]))
    if not known.all():  # NaN 없이 녹화만 드문 것은 전처럼 적분한다
        end = _lost_after(log.t[0], known_t)
        if log.t[-1] - known_t[-1] > metrics.MAX_GAP_SEC:
            end = min(end, known_t[-1])
        s[log.t > end] = np.nan
    return s


def _incomplete(s: np.ndarray, mask: np.ndarray) -> bool:
    """구간 안이나 바로 앞뒤에 위치를 모르는 표본이 있는지. 남은 표본만으로 낸 값은 정상처럼 보인다.

    표본이 하나도 없으면, 위치를 모르는 곳이 있는 한 지나갔는지 알 수 없다.
    """
    i = np.flatnonzero(mask)
    if i.size == 0:
        return bool(np.isnan(s).any())
    return bool(np.isnan(s[max(i[0] - 1, 0) : i[-1] + 2]).any())


def nonfinite_values(log: RunLog) -> tuple[dict, int]:
    """NaN·inf 가 든 ({토픽 항목: 개수}, 하나라도 든 메시지 수)."""
    topics = {
        "/control/debug": {
            name: getattr(log, name)
            for name in ("cte", "heading_error", "target_steer", "actual_steer", "target_speed", "actual_speed")
        },
        "/ego_state": {"position": log.ego_xy, "speed": log.ego_speed, "yaw_rate": log.ego_yaw_rate},
    }
    counts, messages = {}, 0
    for topic, fields in topics.items():
        rows = None
        for name, values in fields.items():
            bad = ~np.isfinite(np.asarray(values, dtype=float))
            if bad.ndim == 2:
                bad = bad.any(axis=1)
            if bad.any():
                counts[f"{topic} {name}"] = int(bad.sum())
                rows = bad if rows is None else rows | bad
        messages += 0 if rows is None else int(rows.sum())
    return counts, messages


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


# 시각이 있어야 뜻이 있는 지표
TIME_KEYS = ("cte_sign_changes", "time", "steer_delay", "steer_rate_rms", "steer_rate_max", "max_decel", "jerk_rms")


def _blank(block: dict, keys=None) -> dict:
    """keys (없으면 samples·kind 를 뺀 전부) 를 NaN 으로."""
    keys = set(block) - {"samples", "kind"} if keys is None else set(keys)
    return {key: float("nan") if key in keys else value for key, value in block.items()}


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
    else:
        total["lateral_accel_max"] = total["yaw_rate_max"] = float("nan")

    counts, messages = nonfinite_values(log)
    result = {
        "param_version": log.param_version, "missing_topics": list(log.missing_topics), "time_problem": log.time_problem,
        "nonfinite": counts, "nonfinite_samples": messages, "total": total, "segments": {},
    }
    if segments:
        s = station(log, path_xy)
        result["unlocated_samples"] = int(np.isnan(s).sum())
        result["incomplete_segments"] = []
        for seg in segments:
            mask = seg.mask(s)
            block = _block(log, mask, steer_limit, cte_deadband)
            if _incomplete(s, mask):
                block = {key: value if key == "samples" else float("nan") for key, value in block.items()}
                result["incomplete_segments"].append(seg.name)
            block["kind"] = seg.kind
            result["segments"][seg.name] = block
    if log.time_problem:
        # 주행이 섞였으면 어떤 값도 한 주행의 것이 아니다. 0 인 stamp 는 시각·위치 맞추기만 못 믿는다
        result["total"] = _blank(total, None if log.time_problem == "reversed" else TIME_KEYS)
        result["segments"] = {name: _blank(block) for name, block in result["segments"].items()}
    return result


def flatten(result: dict, conditions: dict | None = None) -> dict:
    """CSV 한 줄용 평탄화: 조건 + 파라미터 버전 + 전체 지표 + 구간 지표(<구간>.<지표>)."""
    row = dict(conditions or {})
    row["param_version"] = result.get("param_version", "")
    row["missing_topics"] = " ".join(result.get("missing_topics", []))
    row["nonfinite_samples"] = result.get("nonfinite_samples", 0)
    row["unlocated_samples"] = result.get("unlocated_samples", 0)
    row["incomplete_segments"] = " ".join(result.get("incomplete_segments", []))
    row["time_problem"] = result.get("time_problem", "")
    row.update(result["total"])
    for name, block in result.get("segments", {}).items():
        for key, value in block.items():
            row[f"{name}.{key}"] = value
    return row
