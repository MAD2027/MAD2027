"""융합 입력(센서 팀 출력) 목록과 수신 상태 추적. ROS 의존성 없음 → 단위 테스트 용이."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

import yaml

REQUIRED_KEYS = ("name", "team", "topic", "type")
# ROS2 메시지 타입 표기: <패키지>/msg/<메시지> (예: sensor_msgs/msg/NavSatFix)
TYPE_RE = re.compile(r"^[a-z][a-z0-9_]*/msg/[A-Z][A-Za-z0-9]*$")
# 구독 QoS: reliable(기본, 팀 노드) / sensor_data(BEST_EFFORT, 센서 드라이버. 예: Ouster use_system_default_qos=false)
# / transient_local(한 번만 발행하고 남겨 두는 토픽. 예: /gps/route). 늦게 뜬 구독자도 마지막 메시지를 받는다.
# 발행 쪽이 BEST_EFFORT 인데 reliable 로 구독하면 메시지가 하나도 오지 않는다.
QOS_CHOICES = ("reliable", "sensor_data", "transient_local")


@dataclass
class FusionInput:
    name: str
    team: str
    topic: str
    type: str
    timeout_sec: float = 0.5
    required: bool = True
    qos: str = "reliable"
    last_time: float | None = None
    last_msg: Any = field(default=None, repr=False)


def load_inputs(path: str) -> list[FusionInput]:
    with open(path, encoding="utf-8") as f:
        data = yaml.safe_load(f) or {}
    inputs = []
    names = set()
    for i, item in enumerate(data.get("inputs") or []):
        missing = [k for k in REQUIRED_KEYS if k not in item]
        if missing:
            raise ValueError(f"inputs[{i}] 에 {missing} 가 없습니다")
        if item["name"] in names:
            raise ValueError(f"입력 이름 중복: {item['name']}")
        if not TYPE_RE.match(str(item["type"])):
            raise ValueError(f"inputs[{i}].type '{item['type']}' 형식 오류 - 예: sensor_msgs/msg/NavSatFix")
        if not str(item["topic"]).startswith("/"):
            raise ValueError(f"inputs[{i}].topic '{item['topic']}' 은 / 로 시작하는 절대 이름이어야 합니다")
        qos = str(item.get("qos", "reliable"))
        if qos not in QOS_CHOICES:
            raise ValueError(f"inputs[{i}].qos '{qos}' 는 {QOS_CHOICES} 중 하나여야 합니다")
        timeout_sec = float(item.get("timeout_sec", 0.5))
        if timeout_sec < 0:
            raise ValueError(f"inputs[{i}].timeout_sec 는 0 이상이어야 합니다 (0 = 한 번 받으면 계속 유효)")
        names.add(item["name"])
        inputs.append(
            FusionInput(
                name=item["name"],
                team=item["team"],
                topic=item["topic"],
                type=item["type"],
                timeout_sec=timeout_sec,
                required=bool(item.get("required", True)),
                qos=qos,
            )
        )
    return inputs


class InputTracker:
    def __init__(self, inputs: list[FusionInput]) -> None:
        self.inputs = {i.name: i for i in inputs}

    def update(self, name: str, msg: Any, now: float) -> None:
        item = self.inputs[name]
        item.last_msg = msg
        item.last_time = now

    def stale(self, now: float) -> list[str]:
        """아직 안 들어왔거나 timeout_sec 보다 오래된 입력 이름. timeout_sec 0 은 한 번 받으면 계속 유효."""
        return [
            i.name
            for i in self.inputs.values()
            if i.last_time is None or (i.timeout_sec > 0 and now - i.last_time > i.timeout_sec)
        ]

    def ready(self, now: float) -> bool:
        """required 입력이 모두 신선하면 True."""
        stale = set(self.stale(now))
        return all(not (i.required and i.name in stale) for i in self.inputs.values())

    def stale_text(self, stale: list[str]) -> str:
        """stale() 결과를 상태 문구로. 필수 입력이 빠졌는지(fuse 멈춤) 선택 입력만 빠졌는지 나눠 적는다."""
        required = ", ".join(n for n in stale if self.inputs[n].required)
        optional = ", ".join(n for n in stale if not self.inputs[n].required)
        if not required:
            return f"선택 입력 없음/지연: {optional} (없어도 fuse() 는 실행)"
        text = f"필수 입력 없음/지연: {required} → fuse() 멈춤"
        return f"{text} | 선택 입력 없음/지연: {optional}" if optional else text

    def latest(self, now: float) -> dict[str, Any]:
        """입력별 마지막 메시지. 아직 안 들어왔거나 timeout_sec 보다 오래되면 None."""
        stale = set(self.stale(now))
        return {name: None if name in stale else i.last_msg for name, i in self.inputs.items()}
