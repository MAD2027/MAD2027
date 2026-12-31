"""합성 녹화 파일(mcap)로 녹화 읽기(bag.py)와 명령(cli.py)을 끝까지 확인한다. ROS 환경(컨테이너·CI)에서만 실행."""

import csv
import json
import math

import pytest
from std_msgs.msg import String

rosbag2_py = pytest.importorskip("rosbag2_py", reason="ROS2 환경(컨테이너/CI)에서만 실행")
msgs = pytest.importorskip("mad_interfaces.msg", reason="mad_interfaces 빌드 필요")
from rclpy.serialization import serialize_message  # noqa: E402

from mad_metrics.bag import CONTROL_TOPIC, EGO_TOPIC, load_run  # noqa: E402
from mad_metrics.cli import main  # noqa: E402

DT = 0.05
N = 200  # 10 s
SPEED = 2.0


def stamp(msg, t):
    msg.header.stamp.sec = int(t)
    msg.header.stamp.nanosec = int(round((t - int(t)) * 1e9))


def write_bag(path, with_ego=True, with_control=True):
    writer = rosbag2_py.SequentialWriter()
    writer.open(
        rosbag2_py.StorageOptions(uri=str(path), storage_id="mcap"),
        rosbag2_py.ConverterOptions(input_serialization_format="cdr", output_serialization_format="cdr"),
    )
    if with_control:
        writer.create_topic(rosbag2_py.TopicMetadata(name=CONTROL_TOPIC, type="mad_interfaces/msg/ControlDebug", serialization_format="cdr"))
    if with_ego:
        writer.create_topic(rosbag2_py.TopicMetadata(name=EGO_TOPIC, type="mad_interfaces/msg/EgoState", serialization_format="cdr"))
    base = 1000.0
    for i in range(N):
        t = base + i * DT
        c = msgs.ControlDebug()
        stamp(c, t)
        c.lateral_error = 0.1 * math.sin(3 * i * DT)
        c.target_steering = 0.2 * math.sin(i * DT)
        c.actual_steering = 0.2 * math.sin(i * DT - 0.1)
        c.target_speed = SPEED
        c.actual_speed = SPEED
        c.param_version = "v3"
        if with_control:
            writer.write(CONTROL_TOPIC, serialize_message(c), int(t * 1e9))
        if with_ego:
            e = msgs.EgoState()
            stamp(e, t)
            e.position.x = SPEED * i * DT
            e.speed = SPEED
            e.yaw_rate = 0.5
            writer.write(EGO_TOPIC, serialize_message(e), int(t * 1e9))
    del writer  # 닫으면서 파일을 마무리한다


def test_load_run(tmp_path):
    bag = tmp_path / "run"
    write_bag(bag)
    log = load_run(str(bag))
    assert log.t.size == N and log.ego_t.size == N
    assert log.param_version == "v3"
    assert log.t[1] - log.t[0] == pytest.approx(DT)
    assert log.cte.max() == pytest.approx(0.1, abs=1e-3)


def test_load_run_without_control_topic(tmp_path):
    bag = tmp_path / "empty"
    writer = rosbag2_py.SequentialWriter()
    writer.open(
        rosbag2_py.StorageOptions(uri=str(bag), storage_id="mcap"),
        rosbag2_py.ConverterOptions(input_serialization_format="cdr", output_serialization_format="cdr"),
    )
    del writer
    with pytest.raises(ValueError, match=CONTROL_TOPIC):
        load_run(str(bag))


def test_cli_writes_csv(tmp_path, capsys):
    bag = tmp_path / "20270301_101500_school_loop_20kmh_v3"
    write_bag(bag)
    segments = tmp_path / "segs.yaml"
    segments.write_text("segments:\n  - {name: a, kind: straight, s_start: 0, s_end: 10}\n", encoding="utf-8")
    out = tmp_path / "runs.csv"
    args = [str(bag), "--steer-limit", "0.4", "--segments", str(segments), "--csv", str(out), "--condition", "source=real"]
    assert main(args) == 0
    assert "school_loop_20kmh_v3" in capsys.readouterr().out
    with open(out, encoding="utf-8") as f:
        (row,) = list(csv.DictReader(f))
    assert row["source"] == "real" and row["param_version"] == "v3"
    assert float(row["steer_delay"]) == pytest.approx(0.1, abs=0.011)
    assert int(row["a.samples"]) == 100


def test_cli_vehicle_steer_limit(tmp_path):
    pytest.importorskip("mad_bringup.vehicle", reason="mad_bringup 빌드 필요")
    bag = tmp_path / "run"
    write_bag(bag, with_ego=False)
    assert main([str(bag), "--vehicle", "xe26", "--json"]) == 0


@pytest.mark.parametrize("missing", [CONTROL_TOPIC, EGO_TOPIC])
def test_cli_names_missing_topic_and_keeps_going(tmp_path, capsys, missing):
    bag = tmp_path / "run"
    write_bag(bag, with_ego=missing != EGO_TOPIC, with_control=missing != CONTROL_TOPIC)
    assert main([str(bag), "--steer-limit", "0.4", "--json"]) == 0
    captured = capsys.readouterr()
    assert missing in captured.err
    result = json.loads(captured.out)
    assert result["missing_topics"] == [missing]
    kept = "cte_rms" if missing == EGO_TOPIC else "yaw_rate_max"
    assert math.isfinite(result["total"][kept])


def test_bag_with_only_other_topics_explains(tmp_path):
    bag = tmp_path / "run"
    writer = rosbag2_py.SequentialWriter()
    writer.open(rosbag2_py.StorageOptions(uri=str(bag), storage_id="mcap"), rosbag2_py.ConverterOptions("cdr", "cdr"))
    writer.create_topic(rosbag2_py.TopicMetadata(name="/chatter", type="std_msgs/msg/String", serialization_format="cdr"))
    writer.write("/chatter", serialize_message(String(data="x")), 1)
    del writer
    with pytest.raises(ValueError, match=CONTROL_TOPIC):
        load_run(str(bag))
