"""header.stamp 가 되돌아가거나 0 인 녹화를 말없이 계산하지 않는지."""

import json
import math

import pytest

pytest.importorskip("rosbag2_py", reason="ROS2 환경(컨테이너/CI)에서만 실행")

import rosbag2_py  # noqa: E402
from mad_interfaces.msg import ControlDebug, EgoState  # noqa: E402
from rclpy.serialization import serialize_message  # noqa: E402

from mad_metrics.cli import main  # noqa: E402

N = 200
CLEAN = [1000.0 + i * 0.05 for i in range(N)]


def write(path, stamps):
    """stamps 를 녹화된 순서대로 header.stamp 에 넣는다 (녹화 시각은 늘 앞으로 간다)."""
    writer = rosbag2_py.SequentialWriter()
    writer.open(rosbag2_py.StorageOptions(uri=str(path), storage_id="mcap"), rosbag2_py.ConverterOptions("cdr", "cdr"))
    for topic, kind in (("/control/debug", "ControlDebug"), ("/ego_state", "EgoState")):
        writer.create_topic(rosbag2_py.TopicMetadata(name=topic, type=f"mad_interfaces/msg/{kind}", serialization_format="cdr"))
    for i, t in enumerate(stamps):
        c, e = ControlDebug(), EgoState()
        for m in (c, e):
            m.header.stamp.sec, m.header.stamp.nanosec = int(t), int(round((t % 1) * 1e9))
        c.lateral_error = 0.1 * math.sin(0.15 * i)
        c.target_speed = c.actual_speed = 2.0
        e.position.x = 0.1 * (i % N)
        for topic, m in (("/control/debug", c), ("/ego_state", e)):
            writer.write(topic, serialize_message(m), int((5000 + i * 0.05) * 1e9))
    del writer
    return str(path)


def run(tmp_path, capsys, stamps, *args):
    segments = tmp_path / "segments.yaml"
    segments.write_text("segments:\n  - {name: a, kind: straight, s_start: 0, s_end: 10}\n", encoding="utf-8")
    assert main([write(tmp_path / "run", stamps), "--steer-limit", "0.4", "--segments", str(segments), "--json", *args]) == 0
    captured = capsys.readouterr()
    return json.loads(captured.out), captured.err


def test_overlapping_recordings_are_not_merged_into_one(tmp_path, capsys):
    result, err = run(tmp_path, capsys, CLEAN + CLEAN)
    assert result["time_problem"] == "reversed" and "되돌아" in err
    assert math.isnan(result["total"]["cte_rms"]) and math.isnan(result["total"]["time"])
    assert math.isnan(result["segments"]["a"]["cte_rms"])


@pytest.mark.parametrize("stamps", [
    [0.0] * N,
    [0.0] * 3 + CLEAN[3:],
    [0.0 if i % 4 == 1 else t for i, t in enumerate(CLEAN)],
    [0.0 if 100 <= i < 150 else i * 0.05 for i in range(N)],  # 0 에서 시작한 녹화의 중간
])
def test_zero_stamps_blank_time_based_metrics(tmp_path, capsys, stamps):
    result, err = run(tmp_path, capsys, stamps)
    assert result["time_problem"] == "zero" and "stamp" in err
    for key in ("cte_sign_changes", "time", "steer_delay", "steer_rate_rms", "steer_rate_max", "max_decel", "jerk_rms"):
        assert math.isnan(result["total"][key]), key
    assert math.isfinite(result["total"]["cte_rms"])
    assert math.isnan(result["segments"]["a"]["cte_rms"])


@pytest.mark.parametrize("stamps", [CLEAN, CLEAN[:50] + CLEAN[50:52][::-1] + CLEAN[52:], [i * 0.05 for i in range(N)]])
def test_ordinary_stamps_are_not_flagged(tmp_path, capsys, stamps):
    """살짝 뒤바뀐 순서와 0 에서 시작하는 시뮬레이션 시각은 그대로 계산한다."""
    result, err = run(tmp_path, capsys, stamps)
    assert result["time_problem"] == "" and "stamp" not in err
    assert result["total"]["time"] == pytest.approx((N - 1) * 0.05)


@pytest.mark.parametrize("with_path", [False, True])
def test_blank_segment_warning_suggests_path(tmp_path, capsys, with_path):
    stamps = CLEAN[:40] + CLEAN[80:]
    path = tmp_path / "path.csv"
    path.write_text("x,y\n0,0\n30,0\n", encoding="utf-8")
    _, err = run(tmp_path, capsys, stamps, *(["--path", str(path)] if with_path else []))
    assert ("--path 를 주면" in err) is not with_path
