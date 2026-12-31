"""시뮬레이터(CarMaker) ↔ ROS 2 연결 노드 뼈대.

지금은 시뮬레이터에 연결하지 않고, 어떤 토픽을 맡을지(config/sim_topics.yaml)만 알리고
/system/status 에 "미연결" 을 보고한다. CarMaker 연동(CMRosIF, RSDS)은 계획서 5.3절 순서로 여기에 채운다.

파라미터:
  mode   sim(차량 거동도 시뮬레이터) / hil(액추에이터는 실물, 계획서 7장)
  stage  연동 단계 1~3 (계획서 5.3절). 이 단계까지의 토픽만 맡는다
"""

import os
import signal

import rclpy
from ament_index_python.packages import get_package_share_directory
from rclpy._rclpy_pybind11 import RCLError
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node

from mad_interfaces.msg import NodeStatus
from mad_sim.topics import load_sim_topics, up_to_stage


class SimBridge(Node):
    def __init__(self) -> None:
        super().__init__("sim_bridge")
        default = os.path.join(get_package_share_directory("mad_sim"), "config", "sim_topics.yaml")
        topics_file = self.declare_parameter("topics_file", default).value
        self.mode = self.declare_parameter("mode", "sim").value
        stage = int(self.declare_parameter("stage", 1).value)
        if self.mode not in ("sim", "hil"):
            raise ValueError(f"mode 는 sim 또는 hil 입니다 (현재 {self.mode})")
        publish, subscribe = load_sim_topics(topics_file)
        self.publish = up_to_stage(publish, stage, self.mode)
        # hil 이면 제어 명령은 실제 액추에이터(control_driver)가 받는다
        self.subscribe = up_to_stage(subscribe, stage) if self.mode == "sim" else []
        for t in self.publish:
            self.get_logger().info(f"발행 예정: {t.topic} [{t.type}]")
        for t in self.subscribe:
            self.get_logger().info(f"구독 예정: {t.topic} [{t.type}]")
        self.status_pub = self.create_publisher(NodeStatus, "/system/status", 10)
        self.create_timer(1.0, self.publish_status)

    def publish_status(self) -> None:
        msg = NodeStatus()
        msg.header.stamp = self.get_clock().now().to_msg()
        msg.team = "sim"
        msg.node_name = self.get_name()
        msg.level = NodeStatus.WARN
        msg.message = f"시뮬레이터 미연결 (mode={self.mode}, 연동 전 뼈대)"
        # 구독자 수로 가리지 않는다: 녹화·echo 의 구독도 세어져 실제로 받는 노드가 있는 것처럼 보인다
        if self.subscribe:
            msg.message += f" · sim_bridge 는 아직 {', '.join(t.topic for t in self.subscribe)} 를 받지 않음"
        self.status_pub.publish(msg)


def main() -> None:
    rclpy.init()
    node = SimBridge()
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
