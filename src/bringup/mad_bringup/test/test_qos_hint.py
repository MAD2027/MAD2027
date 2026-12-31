"""QoS 가 안 맞는 조합에만 원인이 붙고, 맞는 조합에는 붙지 않는지 확인한다."""

import pytest
import rclpy
from mad_bringup.topic_monitor import TopicMonitor
from mad_interfaces.msg import NodeStatus
from rclpy.qos import DurabilityPolicy, QoSProfile, ReliabilityPolicy

TOPIC = "/qos_hint_test"


def qos(reliability="RELIABLE", durability="VOLATILE"):
    return QoSProfile(depth=1, reliability=ReliabilityPolicy[reliability], durability=DurabilityPolicy[durability])


def status_of(tmp_path, watch_qos, *offered, broken_graph=False):
    watch = tmp_path / "watch.yaml"
    watch.write_text(
        f"topics:\n  - {{name: t, team: lidar, topic: {TOPIC}, type: mad_interfaces/msg/NodeStatus, min_hz: 1.0, qos: {watch_qos}}}\n",
        encoding="utf-8",
    )
    rclpy.init(args=["--ros-args", "-p", f"watch_file:={watch}"])
    try:
        node = TopicMonitor()
        for profile in offered:
            if profile is not None:
                node.create_publisher(NodeStatus, TOPIC, profile)
        if broken_graph:
            def fail(_topic):
                raise RuntimeError("graph")

            node.get_publishers_info_by_topic = fail
        sent = []
        node.status_pub.publish = sent.append
        node._publish_status()
        node.destroy_node()
        return sent[0].message
    finally:
        rclpy.shutdown()


@pytest.mark.parametrize("watch_qos,offered,hinted", [
    ("reliable", qos("BEST_EFFORT"), True),
    ("reliable", qos("RELIABLE"), False),
    ("reliable", None, False),  # 발행자가 없는 것은 QoS 문제가 아니다
    ("sensor_data", qos("BEST_EFFORT"), False),
    ("sensor_data", qos("RELIABLE"), False),
])
def test_monitor_status_names_the_cause(tmp_path, watch_qos, offered, hinted):
    message = status_of(tmp_path, watch_qos, offered)
    assert message.startswith(f"{TOPIC} 아직 수신 없음")
    assert ("QoS 불일치" in message) == hinted


@pytest.mark.parametrize("offered", [("BEST_EFFORT", "RELIABLE"), ("RELIABLE", "BEST_EFFORT")])
def test_no_cause_when_a_receivable_publisher_exists(tmp_path, offered):
    """맞는 발행자가 느리거나 끊긴 것을 QoS 탓으로 알리지 않는다."""
    assert "QoS" not in status_of(tmp_path, "reliable", *map(qos, offered))


def test_status_is_still_published_when_graph_query_fails(tmp_path):
    message = status_of(tmp_path, "reliable", qos("BEST_EFFORT"), broken_graph=True)
    assert message == f"{TOPIC} 아직 수신 없음"
