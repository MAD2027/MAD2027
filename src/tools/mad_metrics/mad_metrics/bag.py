"""녹화 파일(mcap)에서 공통 메시지를 읽어 RunLog 로 만든다. ROS(rosbag2_py)가 필요하다.

읽는 토픽 (docs/INTERFACES.md):
  /control/debug  mad_interfaces/ControlDebug  → 횡오차, 조향, 속도
  /ego_state      mad_interfaces/EgoState      → 위치, 속도, 요레이트
시각은 header.stamp(측정 시각)를 쓴다. 실차·시뮬레이션 녹화 모두 같은 방식이다.
"""

from __future__ import annotations

import numpy as np

from mad_metrics.report import RunLog

CONTROL_TOPIC = "/control/debug"
EGO_TOPIC = "/ego_state"


def _stamp(msg) -> float:
    return msg.header.stamp.sec + msg.header.stamp.nanosec * 1e-9


def read_messages(bag_path: str, topics: list[str]) -> dict[str, list]:
    """{토픽: [메시지, ...]} (녹화 순서)."""
    import rosbag2_py
    from rclpy.serialization import deserialize_message
    from rosidl_runtime_py.utilities import get_message

    reader = rosbag2_py.SequentialReader()
    reader.open(
        rosbag2_py.StorageOptions(uri=bag_path, storage_id="mcap"),
        rosbag2_py.ConverterOptions(input_serialization_format="cdr", output_serialization_format="cdr"),
    )
    types = {t.name: t.type for t in reader.get_all_topics_and_types()}
    wanted = [t for t in topics if t in types]
    reader.set_filter(rosbag2_py.StorageFilter(topics=wanted))
    classes = {t: get_message(types[t]) for t in wanted}
    out: dict[str, list] = {t: [] for t in topics}
    while reader.has_next():
        topic, data, _ = reader.read_next()
        out[topic].append(deserialize_message(data, classes[topic]))
    return out


def load_run(bag_path: str) -> RunLog:
    msgs = read_messages(bag_path, [CONTROL_TOPIC, EGO_TOPIC])
    ctrl = msgs[CONTROL_TOPIC]
    if not ctrl:
        raise ValueError(f"{bag_path} 에 {CONTROL_TOPIC} 가 없습니다. 제어 디버그 토픽을 녹화했는지 확인하세요")
    ctrl.sort(key=_stamp)

    def col(name: str) -> np.ndarray:
        return np.array([getattr(m, name) for m in ctrl], dtype=float)

    versions = {m.param_version for m in ctrl if m.param_version}
    log = RunLog(
        t=np.array([_stamp(m) for m in ctrl]),
        cte=col("lateral_error"),
        heading_error=col("heading_error"),
        target_steer=col("target_steering"),
        actual_steer=col("actual_steering"),
        target_speed=col("target_speed"),
        actual_speed=col("actual_speed"),
        param_version=",".join(sorted(versions)),
    )
    ego = sorted(msgs[EGO_TOPIC], key=_stamp)
    if ego:
        log.ego_t = np.array([_stamp(m) for m in ego])
        log.ego_xy = np.array([[m.position.x, m.position.y] for m in ego])
        log.ego_speed = np.array([m.speed for m in ego], dtype=float)
        log.ego_yaw_rate = np.array([m.yaw_rate for m in ego], dtype=float)
    return log
