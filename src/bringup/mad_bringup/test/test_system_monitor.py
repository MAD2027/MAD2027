"""끊긴 노드가 로그뿐 아니라 /system/status 에도 나오는지 확인한다."""

import pytest
import rclpy
from mad_bringup import system_monitor
from mad_interfaces.msg import NodeStatus


@pytest.fixture
def monitor(monkeypatch):
    resource = [NodeStatus.OK, "자원 정상"]
    monkeypatch.setattr(system_monitor, "read_resources", lambda _dir: None)
    monkeypatch.setattr(system_monitor, "judge", lambda *_: tuple(resource))
    rclpy.init()
    node = system_monitor.SystemMonitor()
    node.clock = 100.0
    node.now = lambda: node.clock
    node.resource = resource
    node.sent = []
    node.status_pub.publish = node.sent.append
    yield node
    node.destroy_node()
    rclpy.shutdown()


def heartbeat(node, team, name):
    msg = NodeStatus()
    msg.team, msg.node_name, msg.level, msg.message = team, name, NodeStatus.OK, "정상"
    node.on_status(msg)


def publish_after(node, seconds):
    node.clock += seconds
    node.on_timer()
    node.on_resources()
    return node.sent[-1]


def test_lost_node_stays_in_status_until_it_returns(monitor):
    heartbeat(monitor, "fusion", "fusion_node")
    assert publish_after(monitor, 1.0).level == NodeStatus.OK

    for _ in range(3):  # 한 번만 알리면 나중에 보기 시작한 사람이 놓친다
        sent = publish_after(monitor, 3.0)
        assert sent.node_name == "system_monitor"  # 끊긴 노드의 이름으로 내면 살아 있는 것처럼 보인다
        assert sent.level == NodeStatus.ERROR
        assert sent.message == "하트비트 끊김: [fusion] fusion_node / 자원 정상"

    heartbeat(monitor, "fusion", "fusion_node")
    sent = publish_after(monitor, 0.5)
    assert (sent.level, sent.message) == (NodeStatus.OK, "자원 정상")


def test_own_status_is_not_watched(monitor):
    monitor.on_status(publish_after(monitor, 1.0))
    sent = publish_after(monitor, 3.0)
    assert (sent.level, sent.message) == (NodeStatus.OK, "자원 정상")


def test_resource_warning_is_logged_while_a_node_is_lost(monitor, monkeypatch):
    warned = []
    monkeypatch.setattr(monitor.get_logger(), "warn", warned.append)
    heartbeat(monitor, "lidar", "lidar_obstacle_node")
    publish_after(monitor, 3.0)

    monitor.resource[:] = [NodeStatus.WARN, "녹화 공간 부족"]
    publish_after(monitor, 1.0)

    assert warned == ["[system] 녹화 공간 부족"]
