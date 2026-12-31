from pathlib import Path

import pytest

from mad_fusion.inputs import InputTracker, load_inputs

CONFIG = """
inputs:
  - {name: lane, team: camera, topic: /lane, type: std_msgs/msg/String, timeout_sec: 0.2}
  - {name: gps, team: gps, topic: /gps/fix, type: sensor_msgs/msg/NavSatFix, timeout_sec: 0.5}
  - {name: debug, team: lidar, topic: /dbg, type: std_msgs/msg/String, required: false, qos: sensor_data}
"""


def write(tmp_path, text):
    path = tmp_path / "inputs.yaml"
    path.write_text(text, encoding="utf-8")
    return str(path)


def test_load_inputs(tmp_path):
    inputs = load_inputs(write(tmp_path, CONFIG))
    assert [i.name for i in inputs] == ["lane", "gps", "debug"]
    assert inputs[2].required is False and inputs[2].timeout_sec == 0.5
    assert [i.qos for i in inputs] == ["reliable", "reliable", "sensor_data"]


def test_default_config_is_empty_list(tmp_path):
    assert load_inputs(write(tmp_path, "inputs: []\n")) == []


def test_missing_key_rejected(tmp_path):
    with pytest.raises(ValueError):
        load_inputs(write(tmp_path, "inputs:\n  - {name: lane, team: camera, topic: /lane}\n"))


@pytest.mark.parametrize(
    "item",
    [
        "{name: lane, team: camera, topic: /lane, type: LaneInfo}",  # 패키지/msg 누락
        "{name: lane, team: camera, topic: /lane, type: mad_interfaces/LaneInfo}",
        "{name: lane, team: camera, topic: lane, type: std_msgs/msg/String}",  # 상대 토픽
        "{name: lane, team: camera, topic: /lane, type: std_msgs/msg/String, qos: best_effort}",  # 모르는 QoS
        "{name: lane, team: camera, topic: /lane, type: std_msgs/msg/String, timeout_sec: -1}",  # 음수 timeout
    ],
)
def test_malformed_type_or_topic_rejected(tmp_path, item):
    with pytest.raises(ValueError):
        load_inputs(write(tmp_path, f"inputs:\n  - {item}\n"))


# ── 저장소에 실제로 들어 있는 fusion_inputs.yaml 검사 (센서 팀 출력 계약) ──
SHIPPED = Path(__file__).resolve().parent.parent / "config" / "fusion_inputs.yaml"


def test_shipped_inputs_valid():
    load_inputs(str(SHIPPED))


def test_shipped_inputs_listed_in_interfaces():
    """입력 토픽이 docs/INTERFACES.md 표에 있는지 (표가 팀 사이의 약속)."""
    interfaces = (Path(__file__).resolve().parents[4] / "docs" / "INTERFACES.md").read_text(encoding="utf-8")
    missing = [i.topic for i in load_inputs(str(SHIPPED)) if f"`{i.topic}`" not in interfaces]
    assert not missing, f"docs/INTERFACES.md 표에 없는 입력 토픽: {missing}"


def test_shipped_input_types_resolvable():
    """메시지 타입이 실제로 존재하는지 (타입 오타를 CI 에서 잡는다).

    공용 이미지에 이미 설치된 메시지 패키지(sensor_msgs 등)는 package.xml 에 의존성이 빠져도 통과하므로,
    새 메시지 패키지를 쓰면 package.xml 의 exec_depend 는 리뷰에서 확인한다.
    """
    utilities = pytest.importorskip("rosidl_runtime_py.utilities", reason="ROS2 환경(컨테이너/CI)에서만 실행")
    for item in load_inputs(str(SHIPPED)):
        try:
            utilities.get_message(item.type)
        except (AttributeError, ModuleNotFoundError, ValueError) as e:
            pytest.fail(
                f"{item.name}: 메시지 타입 {item.type} 를 찾을 수 없습니다 ({e}). "
                "타입 이름 오타 또는 package.xml 의존성 확인"
            )


def test_ready_only_when_required_inputs_fresh(tmp_path):
    tracker = InputTracker(load_inputs(write(tmp_path, CONFIG)))
    assert not tracker.ready(now=0.0)
    tracker.update("lane", "L", now=1.0)
    assert not tracker.ready(now=1.0)  # gps 아직 없음
    tracker.update("gps", "G", now=1.0)
    assert tracker.ready(now=1.1)  # debug 는 required 아님
    assert not tracker.ready(now=1.3)  # lane 0.2초 초과
    assert set(tracker.stale(now=1.3)) == {"lane", "debug"}
    assert tracker.latest(now=1.3)["gps"] == "G"


def test_timeout_zero_stays_fresh_once_received(tmp_path):
    """timeout_sec 0 (예: /gps/route, transient_local) 은 한 번 받으면 계속 유효."""
    text = "inputs:\n  - {name: route, team: gps, topic: /gps/route, type: std_msgs/msg/String, timeout_sec: 0, qos: transient_local}\n"
    tracker = InputTracker(load_inputs(write(tmp_path, text)))
    assert tracker.stale(now=0.0) == ["route"]
    tracker.update("route", "R", now=1.0)
    assert tracker.stale(now=1000.0) == []
    assert tracker.ready(now=1000.0)


def test_latest_hides_stale_optional_input(tmp_path):
    """선택 입력이 끊겨도 fuse() 는 계속 불리므로, 옛 메시지 대신 None 을 준다."""
    text = (
        "inputs:\n"
        "  - {name: lane, team: camera, topic: /a, type: std_msgs/msg/String, timeout_sec: 0.2}\n"
        "  - {name: light, team: camera, topic: /b, type: std_msgs/msg/String, timeout_sec: 0.2, required: false}\n"
        "  - {name: route, team: gps, topic: /c, type: std_msgs/msg/String, timeout_sec: 0, required: false}\n"
    )
    tracker = InputTracker(load_inputs(write(tmp_path, text)))
    tracker.update("light", "GREEN", now=1.0)
    tracker.update("route", "R", now=1.0)
    tracker.update("lane", "L", now=9.0)
    assert tracker.ready(now=9.1)
    assert tracker.latest(now=9.1) == {"lane": "L", "light": None, "route": "R"}
