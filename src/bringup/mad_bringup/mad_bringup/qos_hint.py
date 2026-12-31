"""QoS 가 맞지 않아 못 받는 토픽의 원인을 상태 문구로 알려 준다.

이 두 경우는 연결이 아예 안 되는데 `ros2 topic hz`(항상 sensor_data)·`echo` 로는 받아지므로 정상으로 보인다.
"""

from rclpy.node import Node
from rclpy.qos import DurabilityPolicy, ReliabilityPolicy
from rclpy.subscription import Subscription


def qos_hint(node: Node, sub: Subscription) -> str:
    """이 구독이 받을 수 있는 발행자가 하나도 없고 QoS 가 원인이면 ' (QoS 불일치: ...)', 아니면 빈 문자열."""
    try:
        publishers = node.get_publishers_info_by_topic(sub.topic_name)
    except Exception as e:  # 안내 문구를 못 만들었다고 상태 보고(융합·감시)가 멈추면 안 된다
        node.get_logger().warn(f"QoS 확인 실패: {e}", once=True)
        return ""
    wanted, hint = sub.qos_profile, ""
    for info in publishers:
        offered = info.qos_profile
        causes = []
        if wanted.reliability == ReliabilityPolicy.RELIABLE and offered.reliability == ReliabilityPolicy.BEST_EFFORT:
            causes.append("발행 BEST_EFFORT, 구독 RELIABLE")
        if wanted.durability == DurabilityPolicy.TRANSIENT_LOCAL and offered.durability == DurabilityPolicy.VOLATILE:
            causes.append("발행 VOLATILE, 구독 TRANSIENT_LOCAL")
        if not causes:
            return ""  # 받을 수 있는 발행자가 있으면 느리거나 끊긴 원인은 QoS 가 아니다
        hint = hint or f" (QoS 불일치: {info.node_name} 의 {sub.topic_name} 을 받을 수 없음. {'; '.join(causes)})"
    return hint
