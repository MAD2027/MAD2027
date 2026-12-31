"""src/<폴더>/topics.yaml 목록, 문서 생성, 녹화 목록 (mad_bringup/topics.py)."""

from pathlib import Path

import pytest
import yaml

from mad_bringup.topics import BEGIN, DOC, END, FUSION_INPUTS, REPO, check_message, load, main, record_topics, render_doc

SIM_TOPICS = "src/sim/mad_sim/config/sim_topics.yaml"


@pytest.fixture
def repo(tmp_path):
    for area in ("camera", "planning"):
        (tmp_path / "src" / area).mkdir(parents=True)
    (tmp_path / "src/interfaces/mad_interfaces/msg").mkdir(parents=True)
    (tmp_path / "src/interfaces/mad_interfaces/msg/LaneInfo.msg").touch()
    (tmp_path / "src/camera/topics.yaml").write_text(
        "title: 카메라\ntopics:\n"
        "  # 남아야 하는 주석\n"
        "  - {topic: /camera/lane_info, type: mad_interfaces/msg/LaneInfo, sub: [planning]}\n"
        "  - {topic: /camera/image_raw, type: sensor_msgs/msg/Image, pub: usb_cam, sub: [camera], record: raw}\n",
        encoding="utf-8",
    )
    (tmp_path / "docs").mkdir()
    (tmp_path / DOC).write_text(f"머리말\n{BEGIN}\n옛 내용\n{END}\n꼬리말\n", encoding="utf-8")
    return tmp_path


# ── 저장소에 있는 파일 ──
def test_shipped_topics_are_valid():
    topics = {t.topic: t for t in load()}
    assert {"/tf", "/system/status", "/control/cmd"} <= set(topics)
    errors = [f"{t.topic}: {e}" for t in topics.values() if (e := check_message(REPO, t.type))]
    assert not errors, errors
    # 원본 영상은 상시 녹화에 넣지 않는다 (계획서 8.3절 2번)
    assert topics["/camera/image_raw"].record == "raw"


def test_doc_is_up_to_date():
    text = (REPO / DOC).read_text(encoding="utf-8")
    assert render_doc(text) == text, "topics.yaml 과 문서가 다릅니다. ./mad topic sync 를 실행하고 함께 커밋하세요"


@pytest.mark.parametrize("path, key", [(FUSION_INPUTS, "inputs"), (SIM_TOPICS, "publish"), (SIM_TOPICS, "subscribe")])
def test_other_lists_use_registered_topics(path, key):
    """받는 쪽 목록의 토픽 이름·타입이 등록된 것과 같은지. 다르면 메시지가 조용히 오지 않는다."""
    if not (REPO / path).is_file():
        pytest.skip(f"{path} 없음")
    types = {t.topic: t.type for t in load()}
    for item in yaml.safe_load((REPO / path).read_text(encoding="utf-8")).get(key) or []:
        assert item["topic"] in types, f"{path}: {item['topic']} 이 등록되지 않았습니다 (./mad topic add)"
        assert item["type"] == types[item["topic"]], f"{path}: {item['topic']} 의 타입이 topics.yaml 과 다릅니다"


# ── 추가 ──
def test_add_touches_one_source_and_updates_everything(repo):
    before = (repo / "src/camera/topics.yaml").read_text(encoding="utf-8")
    assert main(["add", "planning", "/planning/goal", "geometry_msgs/PoseStamped", "--sub", "camera", "--rate", "10Hz"], repo) == 0
    new = next(t for t in load(repo) if t.topic == "/planning/goal")
    assert (new.area, new.type, new.pub, new.sub, new.rate) == ("planning", "geometry_msgs/msg/PoseStamped", ("planning",), ("camera",), "10Hz")
    doc = (repo / DOC).read_text(encoding="utf-8")
    assert "| `/planning/goal` | `geometry_msgs/PoseStamped` |" in doc and '|"/planning/goal"|' in doc
    assert doc.startswith("머리말\n") and doc.endswith("꼬리말\n") and "옛 내용" not in doc
    assert "/planning/goal" in record_topics(root=repo)
    assert (repo / "src/camera/topics.yaml").read_text(encoding="utf-8") == before


def test_add_keeps_comments(repo):
    assert main(["add", "camera", "/camera/cone", "std_msgs/msg/String", "--record", "no"], repo) == 0
    assert "# 남아야 하는 주석" in (repo / "src/camera/topics.yaml").read_text(encoding="utf-8")
    assert "/camera/cone" not in record_topics(raw=True, root=repo)


@pytest.mark.parametrize(
    "argv, message",
    [
        (["camera", "/camera/lane_info", "std_msgs/String"], "이미 있습니다"),
        (["planning", "/camera/lane_info", "std_msgs/String"], "src/camera/topics.yaml"),  # 다른 폴더와 겹침
        (["planing", "/a", "std_msgs/String"], "폴더가 없습니다"),
        (["planning", "goal", "std_msgs/String"], "/ 로 시작"),
        (["planning", "/goal", "String"], "타입 형식"),
        (["planning", "/goal", "mad_interfaces/Goal"], "msg/Goal.msg"),
    ],
)
def test_add_rejects_and_changes_nothing(repo, capsys, argv, message):
    before = {p: p.read_bytes() for p in repo.rglob("*") if p.is_file()}
    assert main(["add", *argv], repo) == 1
    assert message in capsys.readouterr().err
    assert {p: p.read_bytes() for p in repo.rglob("*") if p.is_file()} == before


def test_add_is_undone_when_doc_cannot_be_written(repo):
    (repo / DOC).write_text("표시가 없는 문서", encoding="utf-8")
    assert main(["add", "planning", "/planning/goal", "std_msgs/String"], repo) == 1
    assert not (repo / "src/planning/topics.yaml").exists()


@pytest.mark.parametrize("line", ["{topic: /x}", "{topic: /x, type: a/B, recrod: raw}", "{topic: /x, type: a/B, record: sometimes}", "{topic: /x, type: a/B, status: 완료}"])
def test_mistakes_in_yaml_are_reported_with_file(repo, line):
    (repo / "src/planning/topics.yaml").write_text(f"topics:\n  - {line}\n", encoding="utf-8")
    with pytest.raises(ValueError, match="src/planning/topics.yaml"):
        load(repo)


# ── 녹화 ──
def test_record_raw_extra_and_dedup(repo):
    inputs = repo / FUSION_INPUTS
    inputs.parent.mkdir(parents=True)
    inputs.write_text("inputs:\n  - {name: a, topic: /camera/lane_info}\n  - {name: b, topic: /new}\n")
    assert record_topics(extra="/extra /new", root=repo) == ["/camera/lane_info", "/new", "/extra"]
    assert "/camera/image_raw" in record_topics(raw=True, root=repo)


def test_record_only_the_given_topics(capsys, monkeypatch):
    monkeypatch.setenv("EXTRA_TOPICS", "/extra")
    assert main(["record", "--only", "/ego_state", "/gps/fix", "/ego_state"]) == 0
    assert capsys.readouterr().out.split() == ["/ego_state", "/gps/fix"]


@pytest.mark.parametrize("argv", [["--only"], ["--only", "ego_state"], ["--raw", "--only", "/tf"]])
def test_record_only_rejects_bad_arguments(argv):
    with pytest.raises(SystemExit) as error:
        main(["record", *argv])
    assert error.value.code != 0


def test_missing_fusion_inputs_is_ok(repo):
    (repo / FUSION_INPUTS).unlink(missing_ok=True)
    assert "/camera/lane_info" in record_topics(root=repo)


def test_adding_a_topic_only_adds_lines_to_the_doc(repo):
    """여러 폴더가 함께 토픽을 추가해도 서로의 줄을 바꾸지 않는다 (병합 충돌을 줄인다)."""
    assert main(["sync"], repo) == 0
    before = (repo / DOC).read_text(encoding="utf-8").splitlines()
    (repo / "src/aaa").mkdir()
    assert main(["add", "aaa", "/aaa/out", "std_msgs/String", "--sub", "camera"], repo) == 0
    after = (repo / DOC).read_text(encoding="utf-8").splitlines()
    assert "aaa" in "".join(after) and [line for line in before if line not in after] == []


# ── 2027-01-01 페르소나 검증에서 나온 실수 ──
def test_missing_message_type_is_caught(tmp_path, monkeypatch):
    (tmp_path / "ros/share/geometry_msgs/msg").mkdir(parents=True)
    (tmp_path / "ros/share/geometry_msgs/msg/PoseStamped.msg").touch()
    monkeypatch.setattr("mad_bringup.topics.ros_prefixes", lambda: [tmp_path / "ros"])
    assert check_message(tmp_path, "geometry_msgs/msg/PoseStamped") is None
    assert "geometry_msgs/PoseStamped 인가요" in check_message(tmp_path, "geometry_msgs/msg/PoseStampd")
    assert "geometry_msg" in check_message(tmp_path, "geometry_msg/msg/PoseStamped")
    monkeypatch.setattr("mad_bringup.topics.ros_prefixes", lambda: [])  # ROS 가 없는 내 PC 터미널
    assert check_message(tmp_path, "geometry_msgs/msg/PoseStampd") is None


@pytest.mark.parametrize(
    "text, message",
    [
        ("topic:\n  - {topic: /x, type: a/B}\n", "모르는 항목: topic"),
        ("topics:\n  - {topic: /x, type: a/B\n", "YAML 문법 오류"),
        ("topics:\n<<<<<<< HEAD\n  - {topic: /x, type: a/B}\n=======\n  - {topic: /y, type: a/B}\n>>>>>>> main\n", "양쪽 줄을 모두"),
        ("topics: {topic: /x, type: a/B}\n", "목록"),
        ("topics:\n  - {topic: /x, type: a/B}\ntopics:\n  - {topic: /y, type: a/B}\n", "두 번"),
    ],
)
def test_broken_topics_file_stops_sync_and_names_the_file(repo, capsys, text, message):
    (repo / "src/planning/topics.yaml").write_text(text, encoding="utf-8")
    before = (repo / DOC).read_bytes()
    assert main(["sync"], repo) == 1
    error = capsys.readouterr().err
    assert message in error and "src/planning/topics.yaml" in error
    assert (repo / DOC).read_bytes() == before


def test_add_options_are_all_kept(repo):
    argv = ["add", "planning", "/planning/goal", "std_msgs/String", "--sub", "a", "--sub", "b", "--status", "사용 중", "--note", "첫 줄\n둘째 줄"]
    assert main(argv, repo) == 0
    assert {t.topic: t for t in load(repo)}["/planning/goal"].sub == ("a", "b")
    assert "| a, b | - | O | 사용 중 | 첫 줄 둘째 줄 |" in (repo / DOC).read_text(encoding="utf-8")


def test_add_warns_when_no_node_config_uses_the_name(repo, capsys):
    config = repo / "src/planning/path_planner/config/planning.yaml"
    config.parent.mkdir(parents=True)
    config.write_text("/**:\n  ros__parameters:\n    output_topic: /path_planner/output\n", encoding="utf-8")
    assert main(["add", "planning", "/planning/goal", "std_msgs/String"], repo) == 0
    assert "config/planning.yaml (지금 /path_planner/output)" in capsys.readouterr().out
    assert main(["add", "planning", "/planning/raw", "std_msgs/String", "--pub", "some_driver"], repo) == 0
    assert main(["add", "planning", "/path_planner/output", "std_msgs/String"], repo) == 0
    assert "output_topic" not in capsys.readouterr().out


def test_sync_resolves_a_conflict_inside_the_list_only(repo, capsys):
    conflict = "<<<<<<< HEAD\n한쪽\n=======\n다른 쪽\n>>>>>>> main\n"
    (repo / DOC).write_text(f"머리말\n{BEGIN}\n{conflict}{END}\n", encoding="utf-8")
    assert main(["sync"], repo) == 0
    assert "<<<<<<<" not in (repo / DOC).read_text(encoding="utf-8")
    (repo / DOC).write_text(f"{conflict}{BEGIN}\n{END}\n", encoding="utf-8")
    assert main(["sync"], repo) == 1
    assert "목록 밖" in capsys.readouterr().err


def test_sync_says_when_nothing_changed(repo, capsys):
    main(["sync"], repo)
    capsys.readouterr()
    assert main(["sync"], repo) == 0
    assert "이미 최신" in capsys.readouterr().out
