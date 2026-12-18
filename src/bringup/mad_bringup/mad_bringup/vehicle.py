"""차량 제원 파일(config/vehicle/<차량>.yaml) 읽기. ROS 의존성 없음.

차량 제원은 제어(조향 한계), 지표(조향 포화), 시뮬레이터 차량 모델, 뷰어 차체 모양이 함께 쓴다.
1/5 스케일카와 실차는 파일을 나눈다 (41번 계획서 6.3절).
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field

import yaml

REQUIRED = ("wheelbase_m", "max_steer_rad", "max_speed_mps")
BODY_KEYS = ("length", "width", "height", "rear_overhang")


@dataclass(frozen=True)
class Vehicle:
    name: str
    wheelbase_m: float
    max_steer_rad: float
    max_speed_mps: float
    body: dict = field(default_factory=dict)
    # 실측 전(null)이면 None
    extra: dict = field(default_factory=dict)

    def get(self, key: str):
        """실측 항목(track_m, mass_kg 등). 없거나 null 이면 None."""
        return self.extra.get(key)


def vehicle_dir() -> str:
    """설치된 패키지의 config/vehicle (없으면 소스 폴더)."""
    try:
        from ament_index_python.packages import get_package_share_directory

        return os.path.join(get_package_share_directory("mad_bringup"), "config", "vehicle")
    except (ImportError, LookupError):  # ROS 없이 (단위 테스트, 스크립트)
        return os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "config", "vehicle")


def available(directory: str | None = None) -> list[str]:
    directory = directory or vehicle_dir()
    return sorted(f[: -len(".yaml")] for f in os.listdir(directory) if f.endswith(".yaml"))


def load_vehicle_file(path: str) -> Vehicle:
    with open(path, encoding="utf-8") as f:
        data = yaml.safe_load(f) or {}
    name = str(data.get("name", ""))
    stem = os.path.splitext(os.path.basename(path))[0]
    if name != stem:
        raise ValueError(f"{path}: name({name}) 이 파일 이름({stem}) 과 다릅니다")
    values = {}
    for key in REQUIRED:
        value = data.get(key)
        if value is None or float(value) <= 0:
            raise ValueError(f"{path}: {key} 는 0 보다 큰 숫자여야 합니다 (현재 {value})")
        values[key] = float(value)
    body = data.get("body") or {}
    missing = [k for k in BODY_KEYS if k not in body]
    if missing:
        raise ValueError(f"{path}: body 에 {', '.join(missing)} 가 없습니다")
    body = {k: float(body[k]) for k in BODY_KEYS}
    if min(body["length"], body["width"], body["height"]) <= 0:
        raise ValueError(f"{path}: body 길이·폭·높이는 0 보다 커야 합니다")
    extra = {k: v for k, v in data.items() if k not in (*REQUIRED, "name", "body", "description")}
    return Vehicle(name=name, body=body, extra=extra, **values)


def load_vehicle(name: str, directory: str | None = None) -> Vehicle:
    directory = directory or vehicle_dir()
    path = os.path.join(directory, f"{name}.yaml")
    if not os.path.isfile(path):
        raise ValueError(f"차량 제원 파일이 없습니다: {name}. 쓸 수 있는 값: {', '.join(available(directory))}")
    return load_vehicle_file(path)
