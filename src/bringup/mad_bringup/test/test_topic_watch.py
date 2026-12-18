from pathlib import Path

import pytest

from mad_bringup.topic_watch import ERROR, OK, WARN, load_watched

CONFIG = """
topics:
  - {name: gps_fix, team: gps, topic: /gps/fix, type: sensor_msgs/msg/NavSatFix, min_hz: 3.0, qos: reliable}
  - {name: lidar, team: lidar, topic: /ouster/points, type: sensor_msgs/msg/PointCloud2, min_hz: 15}
"""


def write(tmp_path, text):
    path = tmp_path / "watched.yaml"
    path.write_text(text, encoding="utf-8")
    return str(path)


def test_load(tmp_path):
    gps, lidar = load_watched(write(tmp_path, CONFIG))
    assert gps.qos == "reliable" and lidar.qos == "sensor_data"
    assert lidar.min_hz == 15.0 and lidar.timeout_sec == 1.0


@pytest.mark.parametrize(
    "item",
    [
        "{name: a, team: gps, topic: /a, type: sensor_msgs/msg/Imu}",  # min_hz 없음
        "{name: a, team: gps, topic: a, type: sensor_msgs/msg/Imu, min_hz: 1}",  # 상대 토픽
        "{name: a, team: gps, topic: /a, type: Imu, min_hz: 1}",
        "{name: a, team: gps, topic: /a, type: sensor_msgs/msg/Imu, min_hz: 1, qos: best}",
        "{name: a, team: gps, topic: /a, type: sensor_msgs/msg/Imu, min_hz: 0}",
    ],
)
def test_invalid_rejected(tmp_path, item):
    with pytest.raises(ValueError):
        load_watched(write(tmp_path, f"topics:\n  - {item}\n"))


def test_status_transitions(tmp_path):
    lidar = load_watched(write(tmp_path, CONFIG))[1]
    assert lidar.status(0.0)[0] == WARN  # 아직 안 들어옴
    for i in range(40):  # 20Hz 로 2초
        lidar.received(i * 0.05)
    assert lidar.status(2.0)[0] == OK
    assert lidar.status(2.6)[0] == WARN  # 창 안의 개수가 줄어 기대 주기 미만
    assert lidar.status(3.5)[0] == ERROR  # 1초 넘게 끊김


def test_shipped_config_valid():
    load_watched(str(Path(__file__).resolve().parent.parent / "config" / "watched_topics.yaml"))
