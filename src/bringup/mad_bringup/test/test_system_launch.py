"""system.launch.py 를 실제로 불러와 생성해 본다 (CI 는 런치를 실행하지 않으므로 여기서 확인)."""

import importlib.util
from pathlib import Path

import pytest

PKG = Path(__file__).resolve().parent.parent


def load_launch(monkeypatch, share: Path, installed: dict[str, str] | None = None):
    pytest.importorskip("launch_ros", reason="ROS2 환경(컨테이너/CI)에서만 실행")
    from ament_index_python.packages import PackageNotFoundError

    spec = importlib.util.spec_from_file_location("system_launch", PKG / "launch" / "system.launch.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    def fake_share(package: str) -> str:
        if package == "mad_bringup":
            return str(share)
        if installed and package in installed:
            return installed[package]
        raise PackageNotFoundError(package)  # 팀 패키지는 미설치로 처리

    monkeypatch.setattr(module, "get_package_share_directory", fake_share)
    # 설치된 것으로 치는 패키지만 찾는다 (<접두 폴더>/share/<패키지>)
    prefixes = {name: str(Path(path).parents[1]) for name, path in (installed or {}).items()}
    monkeypatch.setattr(module, "get_packages_with_prefixes", lambda: prefixes)
    return module


def make_share(tmp_path: Path, static_tf: dict[str, str], watched: str = "topics: []\n") -> Path:
    (tmp_path / "config" / "static_tf").mkdir(parents=True)
    (tmp_path / "config" / "system.yaml").write_text((PKG / "config" / "system.yaml").read_text(encoding="utf-8"))
    (tmp_path / "config" / "watched_topics.yaml").write_text(watched, encoding="utf-8")
    for vehicle, text in static_tf.items():
        (tmp_path / "config" / "static_tf" / f"{vehicle}.yaml").write_text(text, encoding="utf-8")
    (tmp_path / "config" / "vehicle").mkdir()
    for spec in (PKG / "config" / "vehicle").glob("*.yaml"):
        (tmp_path / "config" / "vehicle" / spec.name).write_text(spec.read_text(encoding="utf-8"), encoding="utf-8")
    return tmp_path


def install(tmp_path: Path, *packages: tuple[str, str, str]) -> dict[str, str]:
    """(패키지, 런치 파일, <mad_launch> 줄) → 설치된 것처럼 만든 {패키지: share 폴더}. 줄이 빈 값이면 등록하지 않은 패키지."""
    installed = {}
    for package, launch_file, line in packages:
        share = tmp_path / "install" / "share" / package
        (share / "launch").mkdir(parents=True)
        (share / "launch" / launch_file).write_text(EMPTY_LAUNCH, encoding="utf-8")
        (share / "package.xml").write_text(f"<package><name>{package}</name><export>{line}</export></package>", encoding="utf-8")
        installed[package] = str(share)
    return installed


# 저장소의 실제 선언을 쓴다 (손으로 옮겨 적으면 선언이 바뀌어도 시험이 모른다)
def shipped(folder: str) -> str:
    text = (PKG.parents[1] / folder / "package.xml").read_text(encoding="utf-8")
    return next(line.strip() for line in text.splitlines() if line.strip().startswith("<mad_launch "))


def fusion_and_control(tmp_path: Path, *more: tuple[str, str, str]) -> dict[str, str]:
    return install(
        tmp_path,
        ("mad_fusion", "fusion.launch.py", shipped("fusion/mad_fusion")),
        ("control_driver", "control.launch.py", shipped("control/control_driver")),
        *more,
    )


def log_texts(actions) -> list[str]:
    from launch.actions import LogInfo

    return ["".join(s.text for s in a.msg) for a in actions if isinstance(a, LogInfo)]


def expand(module, **configs):
    """OpaqueFunction 을 실제 런치처럼 펼친다. configs = 런치 인자 (기본값은 선언된 값)."""
    from launch import LaunchContext
    from launch.actions import DeclareLaunchArgument, OpaqueFunction

    entities = module.generate_launch_description().entities
    context = LaunchContext()
    context.launch_configurations.update(configs)
    for arg in (e for e in entities if isinstance(e, DeclareLaunchArgument)):
        value = configs.get(arg.name, "".join(s.perform(context) for s in arg.default_value))
        context.launch_configurations[arg.name] = value
    opaque = next(e for e in entities if isinstance(e, OpaqueFunction))
    return entities, opaque.execute(context) or []


def test_system_launch_with_static_tf(monkeypatch, tmp_path):
    share = make_share(tmp_path, {"scale5": "static_transforms:\n  - {parent: base_link, child: camera_link}\n"})
    module = load_launch(monkeypatch, share)
    from launch.actions import DeclareLaunchArgument, LogInfo
    from launch_ros.actions import Node

    entities, actions = expand(module)
    assert [a.name for a in entities if isinstance(a, DeclareLaunchArgument)] == [
        "use_sim_time",
        "vehicle",
        "only",
        "source",
        "fake",
        "viewer",
        "viewer_port",
    ]
    nodes = [a for a in actions if isinstance(a, Node)]
    assert [n.node_executable for n in nodes] == ["system_monitor", "static_transform_publisher"]
    # 팀 패키지가 하나도 없어도 오류 없이 뜬다 (요약 로그 1개)
    assert sum(isinstance(a, LogInfo) for a in actions) == 1


def test_vehicle_selects_static_tf_file(monkeypatch, tmp_path):
    share = make_share(
        tmp_path,
        {
            "scale5": "static_transforms: []\n",
            "xe26": "static_transforms:\n  - {parent: base_link, child: lidar_link}\n",
        },
    )
    module = load_launch(monkeypatch, share)
    from launch_ros.actions import Node

    def executables(**configs):
        return [a.node_executable for a in expand(module, **configs)[1] if isinstance(a, Node)]

    assert executables() == ["system_monitor"]
    assert executables(vehicle="xe26") == ["system_monitor", "static_transform_publisher"]
    with pytest.raises(ValueError, match="scale5, xe26"):
        executables(vehicle="truck")


def test_topic_monitor_only_when_topics_listed(monkeypatch, tmp_path):
    watched = "topics:\n  - {name: lidar, team: lidar, topic: /ouster/points, type: sensor_msgs/msg/PointCloud2, min_hz: 15}\n"
    share = make_share(tmp_path, {"scale5": "static_transforms: []\n"}, watched)
    module = load_launch(monkeypatch, share)
    from launch_ros.actions import Node

    nodes = [a.node_executable for a in expand(module)[1] if isinstance(a, Node)]
    assert nodes == ["system_monitor", "topic_monitor"]


def test_only_filters_team_launches(monkeypatch, tmp_path):
    share = make_share(tmp_path / "bringup", {"scale5": "static_transforms: []\n"})
    module = load_launch(monkeypatch, share, fusion_and_control(tmp_path))
    assert module.parse_only(" gps, lidar ,") == {"gps", "lidar"}
    assert set(included_packages(expand(module)[1])) == {"mad_fusion", "control_driver"}
    assert set(included_packages(expand(module, only="fusion")[1])) == {"mad_fusion"}
    assert set(included_packages(expand(module, only="mad_fusion")[1])) == {"mad_fusion"}


@pytest.mark.parametrize("vehicle", sorted(p.stem for p in (PKG / "config" / "static_tf").glob("*.yaml")))
def test_shipped_static_tf_loads(monkeypatch, tmp_path, vehicle):
    files = {p.stem: p.read_text(encoding="utf-8") for p in (PKG / "config" / "static_tf").glob("*.yaml")}
    share = make_share(tmp_path, files, (PKG / "config" / "watched_topics.yaml").read_text(encoding="utf-8"))
    module = load_launch(monkeypatch, share)
    expand(module, vehicle=vehicle)


EMPTY_LAUNCH = """from launch import LaunchDescription


def generate_launch_description():
    return LaunchDescription([])
"""


def included_packages(actions, packages=("mad_fusion", "control_driver", "mad_sim")) -> dict[str, dict[str, str]]:
    """IncludeLaunchDescription → {패키지: 넘긴 런치 인자}. 경로 안의 패키지 폴더 이름으로 구분한다."""
    from launch import LaunchContext
    from launch.actions import IncludeLaunchDescription
    from launch.utilities import normalize_to_list_of_substitutions, perform_substitutions

    context = LaunchContext()
    context.launch_configurations.update({"use_sim_time": "false"})

    def text(value) -> str:
        return perform_substitutions(context, normalize_to_list_of_substitutions(value))

    result = {}
    for a in actions:
        if isinstance(a, IncludeLaunchDescription):
            source = a.launch_description_source
            source.get_launch_description(context)  # 불러와야 location 이 실제 경로로 펼쳐진다
            location = source.location
            package = next(p for p in packages if f"/{p}/launch/" in location)
            result[package] = {text(k): text(v) for k, v in a.launch_arguments}
    return result


def test_new_folder_joins_without_editing_shared_files(monkeypatch, tmp_path):
    """./mad new 로 만든 새 폴더의 패키지. auto 를 true 로 바꾸기만 하면 전체 실행에 들어간다."""
    share = make_share(tmp_path / "bringup", {"scale5": "static_transforms: []\n"})
    line = '<mad_launch area="planning" file="planning.launch.py" auto="{}" hardware="false"/>'
    installed = fusion_and_control(
        tmp_path,
        ("path_ready", "planning.launch.py", line.format("true")),
        ("path_draft", "planning.launch.py", line.format("false")),
        ("path_plain", "planning.launch.py", ""),
    )
    module = load_launch(monkeypatch, share, installed)
    names = ("mad_fusion", "control_driver", "path_ready", "path_draft", "path_plain")
    actions = expand(module)[1]
    assert set(included_packages(actions, names)) == {"mad_fusion", "control_driver", "path_ready"}
    assert any("path_draft 건너뜀" in text and "only:=path_draft" in text for text in log_texts(actions))
    assert set(included_packages(expand(module, only="planning")[1], names)) == {"path_ready"}
    assert set(included_packages(expand(module, only="path_draft")[1], names)) == {"path_draft"}


def test_hardware_skipped_in_sim_time(monkeypatch, tmp_path):
    share = make_share(tmp_path / "bringup", {"scale5": "static_transforms: []\n"})
    module = load_launch(monkeypatch, share, fusion_and_control(tmp_path))
    actions = expand(module, use_sim_time="true")[1]
    assert set(included_packages(actions)) == {"mad_fusion"}
    assert any("control_driver 건너뜀" in text for text in log_texts(actions))
    # 패키지 이름으로 고르면 rosbag 재생 중에도 띄운다. 폴더 이름만으로는 띄우지 않고 방법을 알린다
    assert set(included_packages(expand(module, use_sim_time="true", only="control_driver")[1])) == {"control_driver"}
    actions = expand(module, use_sim_time="true", only="control")[1]
    assert not included_packages(actions)
    assert any("only:=control_driver" in text for text in log_texts(actions))
    assert set(included_packages(expand(module, only="control")[1])) == {"control_driver"}


def test_hardware_guard_does_not_depend_on_folder_name(monkeypatch, tmp_path):
    """control 이 아닌 폴더에서 차를 움직이는 패키지도 재생·sim·fake 때 저절로 뜨지 않는다."""
    share = make_share(tmp_path / "bringup", {"scale5": "static_transforms: []\n"})
    installed = install(
        tmp_path,
        ("brake_board", "brake.launch.py", '<mad_launch area="brake" file="brake.launch.py" auto="true" hardware="true"/>'),
        ("mad_sim", "sim.launch.py", ""),
    )
    module = load_launch(monkeypatch, share, installed)
    names = ("brake_board", "mad_sim")
    assert "brake_board" in included_packages(expand(module)[1], names)
    for config in ({"use_sim_time": "true"}, {"source": "sim"}, {"fake": "true"}):
        assert "brake_board" not in included_packages(expand(module, **config)[1], names), config


def test_team_launches_get_vehicle_and_sim_time(monkeypatch, tmp_path):
    share = make_share(tmp_path / "bringup", {"scale5": "static_transforms: []\n", "xe26": "static_transforms: []\n"})
    module = load_launch(monkeypatch, share, fusion_and_control(tmp_path))

    included = included_packages(expand(module, vehicle="xe26")[1])
    assert included["control_driver"] == {"use_sim_time": "false", "vehicle": "xe26", "source": "real", "fake": "false"}
    assert included["mad_fusion"]["vehicle"] == "xe26"

    included = included_packages(expand(module, use_sim_time="true")[1])
    assert "control_driver" not in included and "mad_fusion" in included
    assert "control_driver" in included_packages(expand(module, use_sim_time="true", only="control_driver,fusion")[1])


def test_viewer_adds_model_and_bridge(monkeypatch, tmp_path):
    module = load_launch(monkeypatch, make_share(tmp_path, {"scale5": "static_transforms: []\n", "xe26": "static_transforms: []\n"}))
    from launch_ros.actions import Node

    def executables(**configs):
        return [a.node_executable for a in expand(module, **configs)[1] if isinstance(a, Node)]

    assert executables() == ["system_monitor"]  # 기본은 뷰어 없음
    assert executables(viewer="true", vehicle="xe26") == ["system_monitor", "robot_state_publisher", "foxglove_bridge"]


def test_source_sim_and_hil(monkeypatch, tmp_path):
    share = make_share(tmp_path / "bringup", {"scale5": "static_transforms: []\n"})
    module = load_launch(monkeypatch, share, fusion_and_control(tmp_path, ("mad_sim", "sim.launch.py", "")))

    real = included_packages(expand(module)[1])
    assert "mad_sim" not in real and real["mad_fusion"]["source"] == "real"

    sim = included_packages(expand(module, source="sim")[1])
    assert sim["mad_sim"]["mode"] == "sim"
    assert "control_driver" not in sim  # 차량 거동도 시뮬레이터
    assert sim["mad_fusion"]["source"] == "sim"

    hil = included_packages(expand(module, source="hil")[1])
    assert hil["mad_sim"]["mode"] == "hil"
    assert "control_driver" in hil  # 액추에이터는 실물

    with pytest.raises(ValueError, match="real, sim, hil"):
        expand(module, source="carmaker")


def test_source_sim_needs_mad_sim(monkeypatch, tmp_path):
    module = load_launch(monkeypatch, make_share(tmp_path, {"scale5": "static_transforms: []\n"}))
    with pytest.raises(ValueError, match="mad_sim"):
        expand(module, source="sim")


def test_wrong_declaration_is_never_launched_but_does_not_block_others(monkeypatch, tmp_path):
    """hardware 를 빠뜨리면 차를 움직이는지 알 수 없다. 짐작해서 띄우지 않고 알리되, 다른 팀의 실행은 막지 않는다."""
    share = make_share(tmp_path / "bringup", {"scale5": "static_transforms: []\n"})
    line = '<mad_launch area="brake" file="brake.launch.py" auto="true"/>'
    module = load_launch(monkeypatch, share, fusion_and_control(tmp_path, ("brake_board", "brake.launch.py", line)))
    actions = expand(module)[1]
    assert set(included_packages(actions, ("brake_board", "mad_fusion", "control_driver"))) == {"mad_fusion", "control_driver"}
    assert any("띄우지 않음" in text and "brake_board/package.xml" in text and "hardware" in text for text in log_texts(actions))
    for name in ("brake_board", "brake"):
        with pytest.raises(ValueError, match="brake_board/package.xml.*hardware"):
            expand(module, only=name)


def test_fake_can_be_limited_to_some_folders(monkeypatch, tmp_path):
    """앞 단계만 가짜로 돌리고 뒤 단계는 그 토픽을 받는다. 이때도 차를 움직이는 것은 뜨지 않는다."""
    share = make_share(tmp_path / "bringup", {"scale5": "static_transforms: []\n"})
    line = '<mad_launch area="parking" file="parking.launch.py" auto="true" hardware="false"/>'
    module = load_launch(monkeypatch, share, fusion_and_control(tmp_path, ("parking_spot", "parking.launch.py", line)))
    names = ("parking_spot", "mad_fusion", "control_driver")
    for value in ("parking", "parking_spot"):
        included = included_packages(expand(module, fake=value)[1], names)
        assert {k: v["fake"] for k, v in included.items()} == {"parking_spot": "true", "mad_fusion": "false"}
    with pytest.raises(ValueError, match="fake:=parkng"):
        expand(module, fake="parkng")


def test_fake_input_skips_hardware(monkeypatch, tmp_path):
    share = make_share(tmp_path / "bringup", {"scale5": "static_transforms: []\n"})
    module = load_launch(monkeypatch, share, fusion_and_control(tmp_path))
    included = included_packages(expand(module, fake="true")[1])
    assert included["mad_fusion"]["fake"] == "true"
    assert "control_driver" not in included  # 가짜 입력으로 바퀴가 돌지 않게


@pytest.mark.parametrize(
    "config, message",
    [
        ({"fake": "ture"}, "fake:=ture"),
        ({"use_sim_time": "on"}, "use_sim_time:=on"),
        ({"use_sim_time": "ture"}, "use_sim_time:=ture"),
        ({"viewer": "ture"}, "viewer:=ture"),
        ({"fak": "true"}, "모르는 인자: fak"),
    ],
)
def test_mistyped_argument_stops_the_launch(monkeypatch, tmp_path, config, message):
    """오타를 말없이 넘기면 실제 모드로 떠서 control_driver 까지 켜진다."""
    share = make_share(tmp_path / "bringup", {"scale5": "static_transforms: []\n"})
    module = load_launch(monkeypatch, share, fusion_and_control(tmp_path))
    with pytest.raises(ValueError, match=message):
        expand(module, **config)


def test_unknown_only_name_says_what_to_do(monkeypatch, tmp_path):
    share = make_share(tmp_path / "bringup", {"scale5": "static_transforms: []\n"})
    module = load_launch(monkeypatch, share, fusion_and_control(tmp_path))
    with pytest.raises(ValueError) as error:
        expand(module, only="gsp")
    for text in ("gsp", "fusion", "mad_fusion", "control", "control_driver", "package.xml"):
        assert text in str(error.value)
