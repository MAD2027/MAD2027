"""./mad record 가 녹화할 토픽 목록을 만든다 (ROS 없이 동작, 한 줄에 토픽 하나 출력).

  python3 src/bringup/mad_bringup/mad_bringup/record_topics.py [--raw]

목록 = config/record_topics.yaml 의 common + drivers (+ --raw 면 raw)
     + src/fusion/mad_fusion/config/fusion_inputs.yaml 의 입력 + 환경 변수 EXTRA_TOPICS(공백 구분). 중복은 뺀다.
"""

from __future__ import annotations

import argparse
import os
import sys

import yaml

PKG_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPO_DIR = os.path.dirname(os.path.dirname(os.path.dirname(PKG_DIR)))
RECORD_FILE = os.path.join(PKG_DIR, "config", "record_topics.yaml")
FUSION_INPUTS = os.path.join(REPO_DIR, "src", "fusion", "mad_fusion", "config", "fusion_inputs.yaml")
GROUPS = ("common", "drivers", "raw")


def _load(path: str) -> dict:
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def load_groups(path: str = RECORD_FILE) -> dict[str, list[str]]:
    data = _load(path)
    groups = {}
    for name in GROUPS:
        topics = data.get(name) or []
        bad = [t for t in topics if not isinstance(t, str) or not t.startswith("/")]
        if bad:
            raise ValueError(f"{path}: {name} 의 토픽은 / 로 시작하는 문자열이어야 합니다: {bad}")
        groups[name] = list(topics)
    return groups


def fusion_topics(path: str = FUSION_INPUTS) -> list[str]:
    if not os.path.isfile(path):
        return []
    return [str(item["topic"]) for item in _load(path).get("inputs") or []]


def record_topics(raw: bool = False, extra: str = "", record_file: str = RECORD_FILE, inputs_file: str = FUSION_INPUTS) -> list[str]:
    groups = load_groups(record_file)
    topics = groups["common"] + groups["drivers"] + (groups["raw"] if raw else [])
    topics += fusion_topics(inputs_file) + extra.split()
    seen, out = set(), []
    for topic in topics:
        if topic and topic not in seen:
            seen.add(topic)
            out.append(topic)
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="./mad record 녹화 토픽 목록")
    parser.add_argument("--raw", action="store_true", help="원본 영상·점군도 넣는다")
    args = parser.parse_args(argv)
    for topic in record_topics(args.raw, os.environ.get("EXTRA_TOPICS", "")):
        print(topic)
    return 0


if __name__ == "__main__":
    sys.exit(main())
