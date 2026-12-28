"""문서에 적힌 재생 명령이 녹화된 제어 명령과 상태를 원래 토픽으로 내보내지 않는지 확인한다."""

from pathlib import Path

import pytest

DOCS = Path(__file__).resolve().parents[4] / "docs"
# /control/cmd: 떠 있는 control_node 가 받으면 바퀴가 돈다. /system/status: 없는 노드가 정상으로 보인다.
REMAPS = ("/control/cmd:=/replay/control/cmd", "/system/status:=/replay/system/status")


def play_commands() -> list[str]:
    commands = []
    for path in sorted(DOCS.glob("*.md")):
        text = path.read_text(encoding="utf-8").replace("\\\n", " ")  # 줄 이어쓰기
        commands += [line.strip() for line in text.splitlines() if line.startswith("ros2 bag play ")]
    return commands


@pytest.mark.skipif(not DOCS.is_dir(), reason="저장소 문서가 없는 곳(설치본)")
def test_documented_replay_keeps_recorded_commands_apart():
    commands = play_commands()
    assert commands, "docs 에서 재생 명령을 찾지 못함"
    for command in commands:
        assert "--remap" in command and all(r in command for r in REMAPS), command
