from pathlib import Path

import pytest

from mad_sim.topics import SOURCES, load_sim_topics, up_to_stage

SHIPPED = Path(__file__).resolve().parent.parent / "config" / "sim_topics.yaml"


def test_shipped_file():
    publish, subscribe = load_sim_topics(str(SHIPPED))
    assert "/gps/fix" in [t.topic for t in publish]
    assert [t.topic for t in subscribe] == ["/control/cmd"]
    # 5.3절 순서: 1단계에는 카메라·라이다가 없다
    assert "/ouster/points" not in [t.topic for t in up_to_stage(publish, 1)]
    assert "/ouster/points" in [t.topic for t in up_to_stage(publish, 3)]


def test_vehicle_state_only_in_sim():
    publish, _ = load_sim_topics(str(SHIPPED))
    assert "/vehicle/state" in [t.topic for t in up_to_stage(publish, 1, "sim")]
    assert "/vehicle/state" not in [t.topic for t in up_to_stage(publish, 3, "hil")]
    assert "/gps/nmea_sentence" in [t.topic for t in up_to_stage(publish, 2, "hil")]


def test_sources():
    assert SOURCES == ("real", "sim", "hil")


@pytest.mark.parametrize(
    ("text", "match"),
    [
        ("publish:\n  - {name: a, topic: gps, type: sensor_msgs/msg/NavSatFix}\n", "topic"),
        ("publish:\n  - {name: a, topic: /a, type: NavSatFix}\n", "type"),
        ("publish:\n  - {name: a, topic: /a, type: a/msg/B, stage: 4}\n", "stage"),
        ("publish:\n  - {name: a, topic: /a, type: a/msg/B, modes: [real]}\n", "modes"),
        ("publish:\n  - {name: a, topic: /a, type: a/msg/B}\nsubscribe:\n  - {name: a, topic: /b, type: a/msg/B}\n", "겹칩니다"),
    ],
)
def test_invalid(tmp_path, text, match):
    path = tmp_path / "t.yaml"
    path.write_text(text, encoding="utf-8")
    with pytest.raises(ValueError, match=match):
        load_sim_topics(str(path))
