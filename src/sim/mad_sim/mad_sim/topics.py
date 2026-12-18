"""시뮬레이터 토픽 목록(config/sim_topics.yaml) 읽기. ROS 의존성 없음."""

from __future__ import annotations

from dataclasses import dataclass

import yaml

SOURCES = ("real", "sim", "hil")  # system.launch.py 의 source:= 값


@dataclass(frozen=True)
class SimTopic:
    name: str
    topic: str
    type: str
    stage: int
    modes: tuple[str, ...] = ("sim", "hil")


def _items(data: dict, key: str, path: str) -> list[SimTopic]:
    out = []
    for item in data.get(key) or []:
        modes = tuple(str(m) for m in item.get("modes", ("sim", "hil")))
        topic = SimTopic(str(item["name"]), str(item["topic"]), str(item["type"]), int(item.get("stage", 1)), modes)
        if not modes or any(m not in ("sim", "hil") for m in modes):
            raise ValueError(f"{path}: {key}.{topic.name} 의 modes 는 sim, hil 중에서 고릅니다")
        if not topic.topic.startswith("/") or topic.type.count("/") != 2:
            raise ValueError(f"{path}: {key}.{topic.name} 의 topic 은 / 로 시작하고 type 은 패키지/msg/이름 형식이어야 합니다")
        if topic.stage not in (1, 2, 3):
            raise ValueError(f"{path}: {key}.{topic.name} 의 stage 는 1~3 입니다 (계획서 5.3절)")
        out.append(topic)
    return out


def load_sim_topics(path: str) -> tuple[list[SimTopic], list[SimTopic]]:
    """(발행 목록, 구독 목록)."""
    with open(path, encoding="utf-8") as f:
        data = yaml.safe_load(f) or {}
    publish, subscribe = _items(data, "publish", path), _items(data, "subscribe", path)
    names = [t.name for t in publish + subscribe]
    dup = sorted({n for n in names if names.count(n) > 1})
    if dup:
        raise ValueError(f"{path}: 이름이 겹칩니다: {', '.join(dup)}")
    return publish, subscribe


def up_to_stage(topics: list[SimTopic], stage: int, mode: str | None = None) -> list[SimTopic]:
    """stage 까지의 토픽. mode 를 주면 그 모드가 맡는 것만."""
    return [t for t in topics if t.stage <= stage and (mode is None or mode in t.modes)]
