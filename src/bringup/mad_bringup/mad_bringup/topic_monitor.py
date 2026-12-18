"""외부 드라이버 토픽을 감시해 /system/status 로 대신 보고한다 (config/watched_topics.yaml).

메시지를 풀지 않고(raw) 도착 시각만 센다. 카메라 원본 영상처럼 큰 토픽도 부담이 적다.
"""

import os

import rclpy
from ament_index_python.packages import get_package_share_directory
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from rosidl_runtime_py.utilities import get_message

from mad_bringup.topic_watch import load_watched
from mad_interfaces.msg import NodeStatus


class TopicMonitor(Node):
    def __init__(self) -> None:
        super().__init__("topic_monitor")
        default = os.path.join(get_package_share_directory("mad_bringup"), "config", "watched_topics.yaml")
        path = self.declare_parameter("watch_file", default).value
        self.watched = load_watched(path)
        for item in self.watched:
            qos = qos_profile_sensor_data if item.qos == "sensor_data" else 10
            self.create_subscription(get_message(item.type), item.topic, self._on_msg(item), qos, raw=True)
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
            self.status_pub.publish(msg)


def main() -> None:
    rclpy.init()
    node = TopicMonitor()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == "__main__":
    main()
