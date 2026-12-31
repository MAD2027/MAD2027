"""뼈대인 sim_bridge 가 제어 명령을 받지 않는다는 것을 상태 메시지에 적는지."""

from pathlib import Path

import pytest

rclpy = pytest.importorskip("rclpy", reason="ROS2 환경(컨테이너/CI)에서만 실행")

TOPICS = Path(__file__).resolve().parent.parent / "config" / "sim_topics.yaml"


@pytest.mark.parametrize("mode,listeners,expected", [("sim", 0, True), ("sim", 1, True), ("hil", 0, False)])
def test_says_it_does_not_receive_commands(mode, listeners, expected):
    """녹화(./mad record)나 ros2 topic echo 가 구독해도 문구는 남아야 한다."""
    from mad_sim.sim_bridge import SimBridge

    rclpy.init(args=["--ros-args", "-p", f"topics_file:={TOPICS}", "-p", f"mode:={mode}"])
    node = SimBridge()
    node.count_subscribers = lambda topic: listeners
    sent = []
    node.status_pub.publish = sent.append
    node.publish_status()
    node.destroy_node()
    rclpy.try_shutdown()
    assert ("sim_bridge 는 아직 /control/cmd 를 받지 않음" in sent[0].message) is expected
