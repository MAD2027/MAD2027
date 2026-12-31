"""센서 융합 노드 골격.

config/fusion_inputs.yaml 에 적힌 센서 팀 출력을 모두 구독하고, 필수 입력이 모두 들어오면
rate_hz 주기로 fuse() 를 호출한다. 입력 상태는 /system/status 하트비트로 보고한다.
실제 융합 로직은 fuse() 에 작성한다 (4팀 공동 담당).
"""

import os
import signal

import rclpy
from ament_index_python.packages import get_package_share_directory
from rclpy._rclpy_pybind11 import RCLError
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.qos import DurabilityPolicy, QoSProfile, ReliabilityPolicy, qos_profile_sensor_data
from rosidl_runtime_py.utilities import get_message

from mad_bringup.interrupt import spin, watch_sigint
from mad_bringup.qos_hint import qos_hint
from mad_fusion.inputs import InputTracker, load_inputs
from mad_interfaces.msg import NodeStatus

# fusion_inputs.yaml 의 qos 값 → 구독 QoS
QOS_PROFILES = {
    "reliable": 10,
    "sensor_data": qos_profile_sensor_data,
    # 한 번 발행하고 남겨 두는 토픽(/gps/route 등). 발행 쪽도 transient_local 이어야 한다.
    "transient_local": QoSProfile(
        depth=1, reliability=ReliabilityPolicy.RELIABLE, durability=DurabilityPolicy.TRANSIENT_LOCAL
    ),
}


class FusionNode(Node):
    def __init__(self) -> None:
        super().__init__("fusion_node")
        default_inputs = os.path.join(get_package_share_directory("mad_fusion"), "config", "fusion_inputs.yaml")
        inputs_file = self.declare_parameter("inputs_file", default_inputs).value
        rate_hz = self.declare_parameter("rate_hz", 20.0).value
        if rate_hz <= 0:
            raise ValueError(f"rate_hz 는 0 보다 커야 합니다 (현재 {rate_hz})")

        inputs = load_inputs(inputs_file)
        self.tracker = InputTracker(inputs)
        self.subs = {}  # 입력 이름 → 구독 (QoS 불일치 확인용)
        for item in inputs:
            msg_type = get_message(item.type)
            qos = QOS_PROFILES[item.qos]
            self.subs[item.name] = self.create_subscription(msg_type, item.topic, self._on_input(item.name), qos)
            self.get_logger().info(f"입력 구독: {item.name} ({item.team}) {item.topic} [{item.type}, {item.qos}]")
        if not inputs:
            self.get_logger().warn("융합 입력이 없습니다. config/fusion_inputs.yaml 에 센서 팀 출력을 추가하세요.")

        self.status_pub = self.create_publisher(NodeStatus, "/system/status", 10)
        self.create_timer(1.0 / rate_hz, self._on_timer)
        self.create_timer(1.0, self._publish_status)

    def now(self) -> float:
        return self.get_clock().now().nanoseconds / 1e9

    def _on_input(self, name: str):
        def callback(msg) -> None:
            self.tracker.update(name, msg, self.now())

        return callback

    def _on_timer(self) -> None:
        now = self.now()
        if self.tracker.inputs and self.tracker.ready(now):
            self.fuse(self.tracker.latest(now))

    def fuse(self, latest: dict) -> None:
        """여기에 융합/판단 로직을 작성한다. latest = {입력 이름: 마지막 메시지, 없거나 끊긴 입력은 None}.

        결과는 src/interfaces 에 정의한 메시지로 발행하고, 제어 팀이 구독한다.
        """

    def _publish_status(self) -> None:
        stale = self.tracker.stale(self.now())
        msg = NodeStatus()
        msg.header.stamp = self.get_clock().now().to_msg()
        msg.team = "fusion"
        msg.node_name = self.get_name()
        if not self.tracker.inputs:
            msg.level, msg.message = NodeStatus.WARN, "입력 미설정"
        elif stale:
            msg.level, msg.message = NodeStatus.WARN, self.tracker.stale_text(stale) + "".join(qos_hint(self, self.subs[n]) for n in stale)
        else:
            msg.level, msg.message = NodeStatus.OK, "모든 입력 수신 중"
        self.status_pub.publish(msg)


def main() -> None:
    watch_sigint()
    rclpy.init()
    node = FusionNode()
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
