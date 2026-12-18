"""외부 드라이버 토픽 감시 설정과 판정 (ROS 의존성 없음 → 단위 테스트 용이).

nmea_navsat_driver, usb_cam, ouster 드라이버처럼 우리가 고치지 않는 노드는 /system/status 를 내지 않는다.
topic_monitor 가 이 노드들의 출력 토픽 주기를 보고 대신 NodeStatus 를 낸다.
"""

from __future__ import annotations

import re
from collections import deque
from dataclasses import dataclass, field

import yaml

TYPE_RE = re.compile(r"^[a-z][a-z0-9_]*/msg/[A-Z][A-Za-z0-9]*$")
QOS_CHOICES = ("reliable", "sensor_data")
OK, WARN, ERROR = 0, 1, 2  # mad_interfaces/NodeStatus 와 같은 값


@dataclass
class WatchedTopic:
    name: str
    team: str
    topic: str
    type: str
    min_hz: float
    qos: str = "sensor_data"
    timeout_sec: float = 1.0
    stamps: deque = field(default_factory=lambda: deque(maxlen=200), repr=False)
    ever: bool = False

    def received(self, now: float) -> None:
        self.stamps.append(now)
        self.ever = True

    def rate(self, now: float, window: float = 2.0) -> float:
        """최근 window 초 동안의 수신 주기 [Hz]."""
        recent = [t for t in self.stamps if now - t <= window]
        return len(recent) / window

    def status(self, now: float) -> tuple[int, str]:
        """(level, message). 한 번도 안 들어옴 = WARN(미연결일 수 있음), 들어오다 끊김 = ERROR."""
        if not self.ever:
            return WARN, f"{self.topic} 아직 수신 없음"
        age = now - self.stamps[-1]
        if age > self.timeout_sec:
            return ERROR, f"{self.topic} 끊김 ({age:.1f}s)"
        hz = self.rate(now)
        if hz < self.min_hz:
            return WARN, f"{self.topic} {hz:.1f}Hz < 기대 {self.min_hz:g}Hz"
        return OK, f"{self.topic} {hz:.1f}Hz"


def load_watched(path: str) -> list[WatchedTopic]:
    with open(path, encoding="utf-8") as f:
        data = yaml.safe_load(f) or {}
    out, names = [], set()
    for i, item in enumerate(data.get("topics") or []):
        missing = [k for k in ("name", "team", "topic", "type", "min_hz") if k not in item]
        if missing:
            raise ValueError(f"topics[{i}] 에 {missing} 가 없습니다")
        if item["name"] in names:
            raise ValueError(f"감시 이름 중복: {item['name']}")
        if not TYPE_RE.match(str(item["type"])):
            raise ValueError(f"topics[{i}].type '{item['type']}' 형식 오류 - 예: sensor_msgs/msg/NavSatFix")
        if not str(item["topic"]).startswith("/"):
            raise ValueError(f"topics[{i}].topic '{item['topic']}' 은 / 로 시작해야 합니다")
        qos = str(item.get("qos", "sensor_data"))
        if qos not in QOS_CHOICES:
            raise ValueError(f"topics[{i}].qos '{qos}' 는 {QOS_CHOICES} 중 하나")
        min_hz = float(item["min_hz"])
        if min_hz <= 0:
            raise ValueError(f"topics[{i}].min_hz 는 0 보다 커야 합니다")
        names.add(item["name"])
        out.append(
            WatchedTopic(
                name=str(item["name"]),
                team=str(item["team"]),
                topic=str(item["topic"]),
                type=str(item["type"]),
                min_hz=min_hz,
                qos=qos,
                timeout_sec=float(item.get("timeout_sec", 1.0)),
            )
        )
    return out
