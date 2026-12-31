"""package.xml 의 <mad_launch> 선언 읽기와 고르기. 저장소에 있는 선언도 모두 확인한다."""

from pathlib import Path

import pytest

from mad_bringup.launch_registry import TeamLaunch, discover, parse_manifest, select

SRC = Path(__file__).resolve().parents[3]


def manifest(line: str, name: str = "pkg") -> str:
    return f"<package><name>{name}</name><export><build_type>ament_python</build_type>{line}</export></package>"


GOOD = '<mad_launch area="planning" file="planning.launch.py" auto="true" hardware="false"/>'


def test_parse():
    assert parse_manifest(manifest(GOOD, "path_planner"), "x") == TeamLaunch("path_planner", "planning", "planning.launch.py", True, False)
    assert parse_manifest(manifest(""), "x") is None
    assert parse_manifest(manifest(f"<!-- {GOOD} -->"), "x") is None  # 주석은 선언이 아니다


@pytest.mark.parametrize(
    "line, message",
    [
        (GOOD.replace(' hardware="false"', ""), "hardware"),  # 안전에 관한 값은 빠뜨리면 멈춘다
        (GOOD.replace('hardware="false"', 'hardware="no"'), "hardware"),
        (GOOD.replace(' auto="true"', ""), "auto"),
        (GOOD.replace(' area="planning"', ""), "area"),
        (GOOD.replace("planning.launch.py", "../x.launch.py"), "file"),
        (GOOD.replace("auto=", "atuo="), "atuo"),
        (GOOD * 2, "하나만"),
    ],
)
def test_bad_declaration_stops_with_reason(line, message):
    with pytest.raises(ValueError, match=message):
        parse_manifest(manifest(line), "어느파일")


def test_declaration_outside_export_is_an_error():
    with pytest.raises(ValueError, match="<export> 안에"):
        parse_manifest(f"<package><name>p</name>{GOOD}</package>", "x")


ROBOT = TeamLaunch("motor", "control", "a.launch.py", True, True)
READY = TeamLaunch("path_planner", "planning", "b.launch.py", True, False)
DRAFT = TeamLaunch("path_test", "planning", "c.launch.py", False, False)
DRAFT_ROBOT = TeamLaunch("steer_test", "control", "d.launch.py", False, True)
ALL = [ROBOT, READY, DRAFT, DRAFT_ROBOT]


@pytest.mark.parametrize(
    "only, no_hardware, expected",
    [
        (set(), False, [ROBOT, READY]),  # 준비 안 된 것은 저절로 뜨지 않는다
        (set(), True, [READY]),  # 재생·sim·fake 에서는 차를 움직이는 것도 빠진다
        ({"planning"}, False, [READY]),
        ({"path_test"}, False, [DRAFT]),  # 패키지 이름으로 고르면 뜬다
        ({"control"}, False, [ROBOT]),
        ({"control"}, True, []),  # 폴더 이름만으로는 재생·sim·fake 때 차를 움직이는 것이 뜨지 않는다
        ({"motor"}, True, [ROBOT]),  # 패키지 이름으로 고른 것은 뜬다
        ({"planning"}, True, [READY]),
        ({"control", "path_test"}, False, [ROBOT, DRAFT]),
    ],
)
def test_select(only, no_hardware, expected):
    run, skipped = select(ALL, only, no_hardware)
    assert run == expected
    assert all(item not in run and why for item, why in skipped)


def test_skipped_says_how_to_run():
    reasons = {item.package: why for item, why in select(ALL, set(), True)[1]}
    assert set(reasons) == {"motor", "path_test", "steer_test"}
    assert all(f"only:={name}" in why for name, why in reasons.items())


def test_unknown_name_lists_choices():
    with pytest.raises(ValueError) as error:
        select(ALL, {"plannign"}, False)
    for text in ("plannign", "planning", "control", "path_planner", "<mad_launch", "./mad build"):
        assert text in str(error.value)


def test_discover_reads_only_declared(tmp_path):
    for name, line in (("b_pkg", GOOD), ("a_pkg", GOOD), ("plain", "")):
        (tmp_path / name).mkdir()
        (tmp_path / name / "package.xml").write_text(manifest(line, name), encoding="utf-8")
    shares = [str(tmp_path / n) for n in ("b_pkg", "plain", "a_pkg", "missing")]
    assert [item.package for item in discover(shares)] == ["a_pkg", "b_pkg"]


def shipped() -> dict[str, tuple[TeamLaunch, Path]]:
    found = {}
    for path in SRC.glob("**/package.xml"):
        if item := parse_manifest(path.read_text(encoding="utf-8"), str(path)):
            found[item.package] = (item, path.parent)
    return found


def test_shipped_declarations_match_files():
    for item, folder in shipped().values():
        assert (folder / "launch" / item.file).is_file(), f"{folder}: launch/{item.file} 가 없습니다"
        assert folder.relative_to(SRC).parts[0] == item.area, f"{folder}: area 는 src/ 아래 폴더 이름과 같게 적습니다"


def test_control_driver_stays_hardware():
    """바퀴를 돌리는 패키지다. false 로 바뀌면 녹화 재생이나 가짜 입력 때 실제 차가 움직일 수 있다."""
    found = shipped()
    if "control_driver" not in found:
        pytest.skip("control_driver 없음")
    assert found["control_driver"][0].hardware and found["control_driver"][0].auto
