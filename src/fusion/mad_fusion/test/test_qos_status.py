"""받지 못하는 융합 입력의 원인이 QoS 면 상태 문구에 나오는지 확인한다."""

import pytest
import rclpy
from mad_fusion.fusion_node import FusionNode
from mad_interfaces.msg import NodeStatus, ObstacleArray
from rclpy.qos import DurabilityPolicy, QoSProfile, ReliabilityPolicy

TOPIC = "/qos_status_test"


@pytest.mark.parametrize("input_qos,reliability,durability,cause", [
    ("reliable", "BEST_EFFORT", "VOLATILE", "발행 BEST_EFFORT, 구독 RELIABLE"),
    ("transient_local", "RELIABLE", "VOLATILE", "발행 VOLATILE, 구독 TRANSIENT_LOCAL"),
    ("reliable", "RELIABLE", "VOLATILE", None),
    ("reliable", "RELIABLE", "TRANSIENT_LOCAL", None),
    ("sensor_data", "BEST_EFFORT", "VOLATILE", None),
])
def test_status_names_the_cause(tmp_path, input_qos, reliability, durability, cause):
    inputs = tmp_path / "inputs.yaml"
    inputs.write_text(
        f"inputs:\n  - {{name: obstacles, team: lidar, topic: {TOPIC}, type: mad_interfaces/msg/ObstacleArray, qos: {input_qos}}}\n",
        encoding="utf-8",
    )
    rclpy.init(args=["--ros-args", "-p", f"inputs_file:={inputs}"])
    try:
        node = FusionNode()
        node.create_publisher(ObstacleArray, TOPIC, QoSProfile(
            depth=1, reliability=ReliabilityPolicy[reliability], durability=DurabilityPolicy[durability]))
        sent = []
        node.status_pub.publish = sent.append
        node._publish_status()
        node.destroy_node()
    finally:
        rclpy.shutdown()
    message = sent[0].message
    assert message.startswith("필수 입력 없음/지연: obstacles → fuse() 멈춤")
    assert (cause in message) if cause else ("QoS" not in message)


@pytest.mark.parametrize("received,expected", [
    ((), "필수 입력 없음/지연: lane → fuse() 멈춤 | 선택 입력 없음/지연: stop_line"),
    (("lane",), "선택 입력 없음/지연: stop_line (없어도 fuse() 는 실행)"),
    (("stop_line",), "필수 입력 없음/지연: lane → fuse() 멈춤"),
])
def test_status_separates_required_from_optional(tmp_path, received, expected):
    """문구가 fuse() 가 실제로 도는지와 맞아야 한다. 수준은 어느 쪽이든 WARN 그대로."""
    inputs = tmp_path / "inputs.yaml"
    inputs.write_text(
        "inputs:\n"
        "  - {name: lane, team: camera, topic: /status_test/lane, type: mad_interfaces/msg/LaneInfo}\n"
        "  - {name: stop_line, team: camera, topic: /status_test/stop, type: mad_interfaces/msg/StopLine, required: false}\n",
        encoding="utf-8",
    )
    rclpy.init(args=["--ros-args", "-p", f"inputs_file:={inputs}"])
    try:
        node = FusionNode()
        for name in received:
            node.tracker.update(name, object(), node.now())
        sent, fused = [], []
        node.status_pub.publish = sent.append
        node.fuse = fused.append
        node._on_timer()
        node._publish_status()
        node.destroy_node()
    finally:
        rclpy.shutdown()
    assert (sent[0].level, sent[0].message) == (NodeStatus.WARN, expected)
    assert bool(fused) == ("fuse() 멈춤" not in expected)


def test_status_names_the_cause_of_optional_input(tmp_path):
    """선택 입력도 QoS 가 틀리면 고장이므로 원인을 함께 알린다."""
    inputs = tmp_path / "inputs.yaml"
    inputs.write_text(
        f"inputs:\n  - {{name: obstacles, team: lidar, topic: {TOPIC}, type: mad_interfaces/msg/ObstacleArray, required: false}}\n",
        encoding="utf-8",
    )
    rclpy.init(args=["--ros-args", "-p", f"inputs_file:={inputs}"])
    try:
        node = FusionNode()
        node.create_publisher(ObstacleArray, TOPIC, QoSProfile(depth=1, reliability=ReliabilityPolicy.BEST_EFFORT))
        sent = []
        node.status_pub.publish = sent.append
        node._publish_status()
        node.destroy_node()
    finally:
        rclpy.shutdown()
    message = sent[0].message
    assert message.startswith("선택 입력 없음/지연: obstacles (없어도 fuse() 는 실행)")
    assert "발행 BEST_EFFORT, 구독 RELIABLE" in message
