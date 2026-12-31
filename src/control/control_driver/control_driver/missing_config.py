"""제어 설정이 없는 차량을 골랐을 때 control_node 대신 떠서 /system/status 에 알린다.

control.launch.py 가 띄운다. only:= 나 fake:=true 처럼 제어를 일부러 뺀 때는 이 런치가 포함되지 않아 뜨지 않는다.
"""

import signal

import rclpy
from rclpy._rclpy_pybind11 import RCLError
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node

from mad_interfaces.msg import NodeStatus


class MissingConfig(Node):
    def __init__(self) -> None:
        super().__init__("control_missing")
        self.vehicle = self.declare_parameter("vehicle", "").value
        self.status_pub = self.create_publisher(NodeStatus, "/system/status", 10)
        self.create_timer(1.0, self.publish_status)

    def publish_status(self) -> None:
        msg = NodeStatus()
        msg.header.stamp = self.get_clock().now().to_msg()
        msg.team = "control"
        msg.node_name = self.get_name()
        msg.level = NodeStatus.WARN
        msg.message = f"vehicle:={self.vehicle} 제어 설정 없음 → 제어 없음 (/control/cmd 를 차량에 보내지 않음)"
        self.status_pub.publish(msg)


def main() -> None:
    rclpy.init()
    node = MissingConfig()
    try:
        rclpy.spin(node)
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
