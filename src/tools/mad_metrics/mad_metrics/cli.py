"""녹화 파일의 공통 지표를 계산해 보여 주고 CSV 에 한 줄씩 쌓는다.

  ros2 run mad_metrics mad_metrics bags/20270301_101500_school_loop_20kmh_v3 --vehicle xe26
  ros2 run mad_metrics mad_metrics <bag> --vehicle xe26 --segments segs.yaml --path route.csv --csv runs.csv \\
      --condition source=real --condition target_kmh=20

같은 CSV 에 실차(source=real)·시뮬레이션(source=carmaker) 결과를 쌓아 비교한다 (41번 계획서 10장).
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import os
import sys

import numpy as np

from mad_metrics.alignment import load_segments
from mad_metrics.report import flatten, run_metrics


def load_path(path: str) -> np.ndarray:
    """기준 경로 CSV (헤더에 x, y 열, map 좌표 [m])."""
    with open(path, encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    return np.array([[float(r["x"]), float(r["y"])] for r in rows])


def steer_limit_for(vehicle: str) -> float:
    from mad_bringup.vehicle import load_vehicle  # 차량 제원 파일 (mad_bringup/config/vehicle)

    return load_vehicle(vehicle).max_steer_rad


def append_csv(path: str, row: dict) -> None:
    """CSV 에 한 줄 추가. 열이 늘어나면 기존 줄을 다시 쓴다."""
    rows, fields = [], list(row.keys())
    if os.path.exists(path):
        with open(path, encoding="utf-8", newline="") as f:
            reader = csv.DictReader(f)
            rows = list(reader)
            fields = list(reader.fieldnames or []) + [k for k in row if k not in (reader.fieldnames or [])]
    rows.append(row)
    with open(path, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def parse_conditions(items: list[str]) -> dict:
    out = {}
    for item in items:
        if "=" not in item:
            raise SystemExit(f"--condition 은 이름=값 형식입니다: {item}")
        key, value = item.split("=", 1)
        out[key.strip()] = value.strip()
    return out


def _fmt(value) -> str:
    if isinstance(value, float):
        return "-" if math.isnan(value) else f"{value:.4g}"
    return str(value)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="녹화 파일의 공통 지표 계산 (41번 계획서 3장)")
    parser.add_argument("bag", help="녹화 폴더 (mcap)")
    parser.add_argument("--vehicle", default="xe26", help="차량 제원 이름 (scale5 / xe26). 조향 포화 판단에 쓴다")
    parser.add_argument("--steer-limit", type=float, help="최대 조향각 [rad]. 주면 --vehicle 대신 쓴다")
    parser.add_argument("--segments", help="구간 파일 (yaml, config/segments_example.yaml 참고)")
    parser.add_argument("--path", help="기준 경로 CSV (x, y 열). 없으면 달린 누적 거리를 s 로 쓴다")
    parser.add_argument("--csv", help="결과를 한 줄 추가할 CSV")
    parser.add_argument("--json", action="store_true", help="결과를 JSON 으로 출력")
    parser.add_argument("--condition", action="append", default=[], help="조건 열 (이름=값, 여러 번)")
    args = parser.parse_args(argv)

    from mad_metrics.bag import load_run  # ROS 가 필요한 부분은 여기서만 읽는다

    log = load_run(args.bag)
    limit = args.steer_limit if args.steer_limit is not None else steer_limit_for(args.vehicle)
    segments = load_segments(args.segments) if args.segments else None
    path_xy = load_path(args.path) if args.path else None
    result = run_metrics(log, limit, segments, path_xy)

    for topic in result["missing_topics"]:
        print(f"⚠️  녹화에 {topic} 가 없어 그 토픽으로 계산하는 지표는 비어 있습니다", file=sys.stderr)
    if result["nonfinite"]:
        detail = ", ".join(f"{name} {count}개" for name, count in result["nonfinite"].items())
        print(f"⚠️  NaN·inf 가 든 값은 빼고 계산했습니다: {detail}", file=sys.stderr)

    if result["time_problem"] == "reversed":
        print("⚠️  header.stamp 가 되돌아갑니다. 여러 주행이 섞인 녹화로 보고 모든 지표를 비웁니다. 주행별로 나눠 녹화하세요", file=sys.stderr)
    elif result["time_problem"] == "zero":
        print("⚠️  header.stamp 가 0 인 메시지가 있어 시각이 필요한 지표와 구간 지표를 비웁니다", file=sys.stderr)

    if result.get("unlocated_samples"):
        print(
            f"⚠️  위치를 알 수 없는 표본 {result['unlocated_samples']}개가 있어 다음 구간의 지표를 비웁니다: "
            f"{', '.join(result['incomplete_segments']) or '없음'}",
            file=sys.stderr,
        )
        if result["incomplete_segments"] and not args.path:
            print("    --path 를 주면 빈틈 뒤의 구간은 계산할 수 있습니다", file=sys.stderr)

    conditions = {"bag": os.path.basename(os.path.normpath(args.bag)), **parse_conditions(args.condition)}
    if args.json:
        json.dump({"conditions": conditions, **result}, sys.stdout, ensure_ascii=False, indent=2, default=float)
        print()
    else:
        print(f"녹화: {conditions['bag']}  파라미터 버전: {result['param_version'] or '-'}")
        for key, value in result["total"].items():
            print(f"  {key:24s} {_fmt(value)}")
        for name, block in result["segments"].items():
            print(f"[{name}] " + "  ".join(f"{k}={_fmt(v)}" for k, v in block.items() if k.startswith(("cte_rms", "time", "kind"))))
    if args.csv:
        append_csv(args.csv, flatten(result, conditions))
        print(f"CSV 에 추가: {args.csv}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
