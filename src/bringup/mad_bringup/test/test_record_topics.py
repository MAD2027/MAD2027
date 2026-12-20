import re
from pathlib import Path

import pytest

from mad_bringup.record_topics import RECORD_FILE, load_groups, main, record_topics

REPO = Path(__file__).resolve().parents[4]


def test_shipped_file_valid():
    groups = load_groups()
    assert "/tf" in groups["common"] and "/camera/image_raw" in groups["raw"]
    # 원본 영상은 상시 녹화에 넣지 않는다 (계획서 8.3절 2번)
    assert "/camera/image_raw" not in groups["common"] + groups["drivers"]


def test_interfaces_table_topics_are_recorded():
    # docs/INTERFACES.md 표의 토픽은 모두 녹화 목록(common, drivers, raw 중 하나)에 있어야 한다
    text = (REPO / "docs" / "INTERFACES.md").read_text(encoding="utf-8")
    table = [line for line in text.splitlines() if line.startswith("| `/")]
    topics = {t for line in table for t in re.findall(r"`(/[^`]+)`", line.split("|")[1])}
    assert topics, "INTERFACES.md 표를 읽지 못함"
    groups = load_groups()
    missing = topics - set(groups["common"] + groups["drivers"] + groups["raw"])
    assert not missing, f"record_topics.yaml 에 없음: {sorted(missing)}"


def test_raw_extra_and_dedup(tmp_path):
    inputs = tmp_path / "inputs.yaml"
    inputs.write_text("inputs:\n  - {name: a, team: gps, topic: /gps/fix, type: x}\n  - {name: b, team: x, topic: /new, type: x}\n")
    topics = record_topics(raw=False, extra="/extra /tf", inputs_file=str(inputs))
    assert topics.count("/tf") == 1 and topics.count("/gps/fix") == 1
    assert topics[-2:] == ["/new", "/extra"]
    assert "/camera/image_raw" not in topics
    assert "/camera/image_raw" in record_topics(raw=True, inputs_file=str(inputs))


def test_only_records_just_the_given_topics(capsys, monkeypatch):
    monkeypatch.setenv("EXTRA_TOPICS", "/extra")
    assert main(["--only", "/ego_state", "/gps/fix", "/ego_state"]) == 0
    assert capsys.readouterr().out.split() == ["/ego_state", "/gps/fix"]


@pytest.mark.parametrize("argv", [["--only"], ["--only", "ego_state"], ["--raw", "--only", "/tf"]])
def test_only_rejects_bad_arguments(argv):
    with pytest.raises(SystemExit) as error:
        main(argv)
    assert error.value.code != 0


def test_missing_inputs_file_is_ok(tmp_path):
    assert record_topics(inputs_file=str(tmp_path / "none.yaml"), record_file=RECORD_FILE)[0] == "/tf"
