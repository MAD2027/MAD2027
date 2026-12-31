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
    out: dict[str, list] = {t: [] for t in topics}
    if not wanted:
        return out  # 빈 목록으로 거르면 모든 토픽이 읽힌다
    reader.set_filter(rosbag2_py.StorageFilter(topics=wanted))
    classes = {t: get_message(types[t]) for t in wanted}
    while reader.has_next():
        topic, data, _ = reader.read_next()
        out[topic].append(deserialize_message(data, classes[topic]))
    return out


CLOCK_JUMP_SEC = 1.0  # 이보다 크게 되돌아간 시각은 순서가 살짝 뒤바뀐 것이 아니라 다른 주행이 섞인 것이다


def time_problem(*topics) -> str:
    """녹화된 순서의 stamp 들을 본다. 되돌아가면 "reversed", 0 이 섞여 시각을 알 수 없으면 "zero"."""
    stamps = [np.array([_stamp(m) for m in msgs]) for msgs in topics if msgs]
    for t in stamps:
        real = t[t > 0]
        if real.size and np.max(np.maximum.accumulate(real) - real) > CLOCK_JUMP_SEC:
            return "reversed"
    for t in stamps:
        # 0 뿐이거나 0 과 동떨어진 시각이 있을 때, 또는 시각이 흐른 뒤에 0 이 다시 나올 때. 0 에서 시작하는 것은 괜찮다
        zero = t == 0
        later = np.maximum.accumulate(t) > CLOCK_JUMP_SEC
        if zero.any() and (np.min(t[~zero], initial=np.inf) > CLOCK_JUMP_SEC or (zero & later).any()):
            return "zero"
    return ""


def load_run(bag_path: str) -> RunLog:
    msgs = read_messages(bag_path, [CONTROL_TOPIC, EGO_TOPIC])
    ctrl = msgs[CONTROL_TOPIC]
    missing = [topic for topic in (CONTROL_TOPIC, EGO_TOPIC) if not msgs[topic]]
    if len(missing) == 2:
        raise ValueError(f"{bag_path} 에 {CONTROL_TOPIC} 와 {EGO_TOPIC} 가 모두 없습니다. 녹화한 토픽을 확인하세요")
    problem = time_problem(ctrl, msgs[EGO_TOPIC])  # 정렬하기 전에 본다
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
        missing_topics=missing,
        time_problem=problem,
    )
    ego = sorted(msgs[EGO_TOPIC], key=_stamp)
    if ego:
        log.ego_t = np.array([_stamp(m) for m in ego])
        log.ego_xy = np.array([[m.position.x, m.position.y] for m in ego])
        log.ego_speed = np.array([m.speed for m in ego], dtype=float)
        log.ego_yaw_rate = np.array([m.yaw_rate for m in ego], dtype=float)
    return log
