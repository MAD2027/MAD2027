"""연산 장치 상태(녹화 폴더 남은 용량, 온도, 부하, 메모리) 읽기와 판정. ROS 의존성 없음.

41번 계획서 8.1절(상태 감시: 사용률·온도를 앱과 로그에 기록), 8.3절 5번(남은 용량 100 GB 아래면 경고).
Orin 의 GPU 사용률은 tegrastats 가 필요해 아직 넣지 않았다.
"""

from __future__ import annotations

import glob
import os
from dataclasses import dataclass

OK, WARN, ERROR = 0, 1, 2  # mad_interfaces/NodeStatus 와 같은 값


@dataclass
class Resources:
    free_gb: float | None = None  # 녹화 폴더가 있는 디스크의 남은 용량
    temp_c: float | None = None  # 가장 뜨거운 온도 센서
    load: float | None = None  # 1분 평균 부하 / CPU 수 (1.0 = 모든 코어 사용)
    mem_used: float | None = None  # 메모리 사용 비율 0~1


def existing_parent(path: str) -> str:
    """아직 없는 폴더(처음 녹화 전의 bags/)면 있는 상위 폴더."""
    path = os.path.abspath(path)
    while not os.path.exists(path) and os.path.dirname(path) != path:
        path = os.path.dirname(path)
    return path


def free_gb(path: str) -> float:
    st = os.statvfs(existing_parent(path))
    return st.f_bavail * st.f_frsize / 1e9


def max_temp_c(thermal_root: str = "/sys/class/thermal") -> float | None:
    temps = []
    for path in glob.glob(os.path.join(thermal_root, "thermal_zone*", "temp")):
        try:
            with open(path, encoding="ascii") as f:
                value = int(f.read().strip())
        except (OSError, ValueError):
            continue
        if value > 0:
            temps.append(value / 1000.0)  # 밀리도
    return max(temps) if temps else None


def parse_load(loadavg_text: str, cpus: int) -> float:
    return float(loadavg_text.split()[0]) / max(cpus, 1)


def parse_mem_used(meminfo_text: str) -> float | None:
    info = {}
    for line in meminfo_text.splitlines():
        key, _, rest = line.partition(":")
        if rest.strip():
            info[key] = float(rest.split()[0])
    if "MemTotal" not in info or "MemAvailable" not in info or info["MemTotal"] <= 0:
        return None
    return 1.0 - info["MemAvailable"] / info["MemTotal"]


def _read(path: str) -> str | None:
    try:
        with open(path, encoding="ascii") as f:
            return f.read()
    except OSError:
        return None


def read_resources(bag_dir: str) -> Resources:
    res = Resources()
    try:
        res.free_gb = free_gb(bag_dir)
    except OSError:
        pass
    res.temp_c = max_temp_c()
    text = _read("/proc/loadavg")
    if text:
        res.load = parse_load(text, os.cpu_count() or 1)
    text = _read("/proc/meminfo")
    if text:
        res.mem_used = parse_mem_used(text)
    return res


def judge(res: Resources, min_free_gb: float, temp_warn_c: float, mem_warn: float = 0.9) -> tuple[int, str]:
    """(level, 앱에 보일 한 줄). 기준을 넘는 항목이 있으면 WARN 과 그 사유를 앞에 쓴다."""
    parts, warns = [], []
    if res.free_gb is not None:
        parts.append(f"녹화 공간 {res.free_gb:.0f}GB")
        if res.free_gb < min_free_gb:
            warns.append(f"녹화 공간 {res.free_gb:.0f}GB < {min_free_gb:.0f}GB: 녹화 파일을 옮기고 지우세요")
    if res.temp_c is not None:
        parts.append(f"온도 {res.temp_c:.0f}°C")
        if res.temp_c >= temp_warn_c:
            warns.append(f"온도 {res.temp_c:.0f}°C ≥ {temp_warn_c:.0f}°C")
    if res.load is not None:
        parts.append(f"부하 {res.load * 100:.0f}%")
    if res.mem_used is not None:
        parts.append(f"메모리 {res.mem_used * 100:.0f}%")
        if res.mem_used >= mem_warn:
            warns.append(f"메모리 {res.mem_used * 100:.0f}%")
    summary = ", ".join(parts) or "정보 없음"
    if warns:
        return WARN, "; ".join(warns) + f" ({summary})"
    return OK, summary
