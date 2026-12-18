"""경로 위치 s 기준 정렬과 구간 나누기 (41번 계획서 3장).

실차와 시뮬레이션은 속도가 달라 시간축이 어긋나므로, 기준 경로에 투영한 거리 s(출발선부터의 거리)로 맞춘다.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import yaml


def arc_length(path_xy) -> np.ndarray:
    """경로점 (N, 2) → 각 점까지의 누적 거리 [m]."""
    p = np.asarray(path_xy, dtype=float)
    if p.ndim != 2 or p.shape[1] != 2 or p.shape[0] < 2:
        raise ValueError("경로는 (N, 2) 배열이고 점이 2개 이상이어야 합니다")
    return np.concatenate([[0.0], np.cumsum(np.hypot(*np.diff(p, axis=0).T))])


def project(path_xy, points_xy) -> tuple[np.ndarray, np.ndarray]:
    """점들을 경로에 투영해 (s [m], 부호 있는 횡거리 [m], 경로 왼쪽 +) 를 돌려준다.

    가장 가까운 선분을 고른다. 경로가 자기와 겹치는 코스(8자 등)는 전역 최근접이라 틀릴 수 있다.
    """
    p = np.asarray(path_xy, dtype=float)
    q = np.atleast_2d(np.asarray(points_xy, dtype=float))
    s0 = arc_length(p)
    a = p[:-1]  # (M, 2) 선분 시작
    d = p[1:] - a  # (M, 2) 선분 방향
    seg_len2 = np.sum(d * d, axis=1)
    seg_len2[seg_len2 == 0] = 1e-12
    # (K, M) 각 점 × 각 선분의 투영 비율
    rel = q[:, None, :] - a[None, :, :]
    u = np.clip(np.sum(rel * d[None], axis=2) / seg_len2[None], 0.0, 1.0)
    foot = a[None] + u[..., None] * d[None]
    dist2 = np.sum((q[:, None, :] - foot) ** 2, axis=2)
    idx = np.argmin(dist2, axis=1)
    rows = np.arange(q.shape[0])
    s = s0[idx] + u[rows, idx] * np.sqrt(seg_len2[idx])
    cross = d[idx, 0] * rel[rows, idx, 1] - d[idx, 1] * rel[rows, idx, 0]
    lateral = np.sign(cross) * np.sqrt(dist2[rows, idx])
    return s, lateral


def resample_by_s(s, values, grid) -> np.ndarray:
    """s 기준으로 값을 grid 위에 보간. s 가 뒤로 가는 표본(정지 중 떨림)은 빼고 단조 증가만 쓴다."""
    s = np.asarray(s, dtype=float)
    v = np.asarray(values, dtype=float)
    keep = np.concatenate([[True], s[1:] > np.maximum.accumulate(s)[:-1]])
    return np.interp(grid, s[keep], v[keep], left=np.nan, right=np.nan)


@dataclass(frozen=True)
class Segment:
    """코스 구간. kind = straight / curve / intersection / signal_approach 등."""

    name: str
    kind: str
    s_start: float
    s_end: float

    def mask(self, s) -> np.ndarray:
        s = np.asarray(s, dtype=float)
        return (s >= self.s_start) & (s < self.s_end)


def load_segments(path: str) -> list[Segment]:
    """구간 파일(yaml) 읽기. 형식은 config/segments_example.yaml 참고."""
    with open(path, encoding="utf-8") as f:
        data = yaml.safe_load(f) or {}
    segments = []
    for item in data.get("segments") or []:
        seg = Segment(str(item["name"]), str(item.get("kind", "")), float(item["s_start"]), float(item["s_end"]))
        if seg.s_end <= seg.s_start:
            raise ValueError(f"구간 {seg.name}: s_end({seg.s_end}) 가 s_start({seg.s_start}) 보다 커야 합니다")
        segments.append(seg)
    return segments
