"""외부 드라이버 토픽을 감시해 /system/status 로 대신 보고한다 (config/watched_topics.yaml).

메시지를 풀지 않고(raw) 도착 시각만 센다. 카메라 원본 영상처럼 큰 토픽도 부담이 적다.
"""

import os
import signal

import rclpy
from ament_index_python.packages import get_package_share_directory
from rclpy._rclpy_pybind11 import RCLError
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from rosidl_runtime_py.utilities import get_message

from mad_bringup.interrupt import spin, watch_sigint
from mad_bringup.qos_hint import qos_hint
from mad_bringup.topic_watch import load_watched
from mad_interfaces.msg import NodeStatus


class TopicMonitor(Node):
    def __init__(self) -> None:
        super().__init__("topic_monitor")
        default = os.path.join(get_package_share_directory("mad_bringup"), "config", "watched_topics.yaml")
        path = self.declare_parameter("watch_file", default).value
        self.watched = load_watched(path)
        self.subs = {}  # 감시 이름 → 구독 (QoS 불일치 확인용)
        for item in self.watched:
            qos = qos_profile_sensor_data if item.qos == "sensor_data" else 10
            self.subs[item.name] = self.create_subscription(get_message(item.type), item.topic, self._on_msg(item), qos, raw=True)
            self.get_logger().info(f"감시: {item.name} ({item.team}) {item.topic} ≥{item.min_hz:g}Hz")
        self.status_pub = self.create_publisher(NodeStatus, "/system/status", 10)
        self.create_timer(1.0, self._publish_status)

    def now(self) -> float:
        return self.get_clock().now().nanoseconds / 1e9

    def _on_msg(self, item):
        def callback(_msg) -> None:
            item.received(self.now())

        return callback

    def _publish_status(self) -> None:
        now = self.now()
        for item in self.watched:
            msg = NodeStatus()
            msg.header.stamp = self.get_clock().now().to_msg()
            msg.team = item.team
            msg.node_name = f"drv/{item.name}"  # system_monitor 가 노드처럼 추적한다
            msg.level, msg.message = item.status(now)
            if msg.level != NodeStatus.OK:
                msg.message += qos_hint(self, self.subs[item.name])
            self.status_pub.publish(msg)


def main() -> None:
    watch_sigint()
    rclpy.init()
    node = TopicMonitor()
    try:
        spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        # ros2 launch 는 Ctrl+C 를 한 번 더 보낼 수 있다. 종료 처리 중에 받으면 exit -2 오류로 보이므로 무시한다
        signal.signal(signal.SIGINT, signal.SIG_IGN)
        node.destroy_node()
        try:
            rclpy.try_shutdown()
        except RCLError:
            # Ctrl+C 를 받으면 rclpy 의 신호 처리 스레드도 shutdown 한다. 그쪽이 먼저 닫았으면 할 일이 없다
            if rclpy.ok():
                raise


if __name__ == "__main__":
    main()
