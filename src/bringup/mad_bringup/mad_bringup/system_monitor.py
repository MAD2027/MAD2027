"""/system/status 를 구독해 끊기거나 오류를 보고한 노드를 경고한다.

연산 장치 상태(녹화 폴더 남은 용량, 온도, 부하, 메모리)도 /system/status 에 발행해 앱과 녹화에 남긴다
(41번 계획서 8.1절, 8.3절 5번). 끊긴 노드 목록도 같은 메시지에 ERROR 로 싣는다. 녹화 폴더는 ./mad record 와 같은 MAD_BAG_DIR (없으면 bags/).
"""

import os
import signal

import rclpy
from rclpy._rclpy_pybind11 import RCLError
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node

from mad_bringup.heartbeat import HeartbeatTracker
from mad_bringup.interrupt import spin, watch_sigint
from mad_bringup.resources import judge, read_resources
from mad_interfaces.msg import NodeStatus


class SystemMonitor(Node):
    def __init__(self) -> None:
        super().__init__("system_monitor")
        timeout = self.declare_parameter("timeout_sec", 2.0).value
        self.tracker = HeartbeatTracker(timeout)
        self.create_subscription(NodeStatus, "/system/status", self.on_status, 10)
        self.create_timer(0.5, self.on_timer)

        self.bag_dir = self.declare_parameter("bag_dir", os.environ.get("MAD_BAG_DIR", "bags")).value
        self.min_free_gb = self.declare_parameter("min_free_gb", 100.0).value
        self.temp_warn_c = self.declare_parameter("temp_warn_c", 85.0).value
        self.status_pub = self.create_publisher(NodeStatus, "/system/status", 10)
        self.last_level = NodeStatus.OK
        self.create_timer(1.0, self.on_resources)

    def now(self) -> float:
        return self.get_clock().now().nanoseconds / 1e9

    def on_status(self, msg: NodeStatus) -> None:
        if msg.node_name == self.get_name():
            return  # 내가 낸 연산 장치 상태 (경고는 on_resources 가 처음 한 번만 로그로 남긴다)
        if self.tracker.update(msg.team, msg.node_name, msg.level, msg.message, self.now()):
            self.get_logger().info(f"[{msg.team}] {msg.node_name} 복구됨")
        if msg.level == NodeStatus.ERROR:
            self.get_logger().error(f"[{msg.team}] {msg.node_name}: {msg.message}")
        elif msg.level == NodeStatus.WARN:
            self.get_logger().warn(f"[{msg.team}] {msg.node_name}: {msg.message}")

    def on_timer(self) -> None:
        for name in self.tracker.check_timeouts(self.now()):
            team = self.tracker.nodes[name].team
            self.get_logger().error(f"[{team}] {name} 하트비트 끊김 ({self.tracker.timeout_sec}s)")

    def on_resources(self) -> None:
        level, text = judge(read_resources(self.bag_dir), self.min_free_gb, self.temp_warn_c)
        if level != NodeStatus.OK and self.last_level == NodeStatus.OK:
            self.get_logger().warn(f"[system] {text}")
        self.last_level = level
        # 끊긴 노드는 /system/status 에 더 낼 수 없으므로, 돌아올 때까지 감시 노드의 상태에 실어 알린다
        lost = self.tracker.lost()
        if lost:
            level, text = NodeStatus.ERROR, f"하트비트 끊김: {', '.join(lost)} / {text}"
        msg = NodeStatus()
        msg.header.stamp = self.get_clock().now().to_msg()
        msg.team = "system"
        msg.node_name = self.get_name()
        msg.level = level
        msg.message = text
        self.status_pub.publish(msg)


def main() -> None:
    watch_sigint()
    rclpy.init()
    node = SystemMonitor()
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
