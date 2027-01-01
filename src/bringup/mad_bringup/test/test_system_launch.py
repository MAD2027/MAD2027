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
    # 요약 로그 1개 + TEAM_LAUNCHES 의 미설치 패키지는 오류 없이 건너뜀 로그
    assert sum(isinstance(a, LogInfo) for a in actions) == 1 + len(module.TEAM_LAUNCHES)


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
    module = load_launch(monkeypatch, make_share(tmp_path, {"scale5": "static_transforms: []\n"}))
    assert module.parse_only(" gps, lidar ,") == {"gps", "lidar"}
    assert module.select_launches(set()) == module.TEAM_LAUNCHES
    assert [p for _, p, _ in module.select_launches({"fusion"})] == ["mad_fusion"]
    assert [p for _, p, _ in module.select_launches({"mad_fusion"})] == ["mad_fusion"]
    assert module.select_launches({"gps"}) == [i for i in module.TEAM_LAUNCHES if i[0] == "gps"]  # 없으면 빈 목록
    with pytest.raises(ValueError):
        module.select_launches({"gsp"})  # 오타는 바로 알린다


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


def test_control_is_integrated(monkeypatch, tmp_path):
    module = load_launch(monkeypatch, make_share(tmp_path, {"scale5": "static_transforms: []\n"}))
    assert ("control", "control_driver", "control.launch.py") in module.TEAM_LAUNCHES
    assert [p for _, p, _ in module.select_launches({"control"})] == ["control_driver"]


def test_hardware_teams_skipped_in_sim_time(monkeypatch, tmp_path):
    module = load_launch(monkeypatch, make_share(tmp_path, {"scale5": "static_transforms: []\n"}))
    sim = [p for _, p, _ in module.select_launches(set(), sim_time=True)]
    assert "control_driver" not in sim and "mad_fusion" in sim
    # 이름으로 고르면 rosbag 재생 중에도 띄운다
    assert [p for _, p, _ in module.select_launches({"control"}, sim_time=True)] == ["control_driver"]


def test_team_launches_get_vehicle_and_sim_time(monkeypatch, tmp_path):
    share = make_share(tmp_path / "bringup", {"scale5": "static_transforms: []\n", "xe26": "static_transforms: []\n"})
    installed = {}
    for _, package, launch_file in [("fusion", "mad_fusion", "fusion.launch.py"), ("control", "control_driver", "control.launch.py")]:
        pkg_share = tmp_path / package
        (pkg_share / "launch").mkdir(parents=True)
        (pkg_share / "launch" / launch_file).write_text(EMPTY_LAUNCH, encoding="utf-8")
        installed[package] = str(pkg_share)
    module = load_launch(monkeypatch, share, installed)

    included = included_packages(expand(module, vehicle="xe26")[1])
    assert included["control_driver"] == {"use_sim_time": "false", "vehicle": "xe26", "source": "real", "fake": "false"}
    assert included["mad_fusion"]["vehicle"] == "xe26"

    included = included_packages(expand(module, use_sim_time="true")[1])
    assert "control_driver" not in included and "mad_fusion" in included
    assert "control_driver" in included_packages(expand(module, use_sim_time="true", only="control,fusion")[1])


def test_viewer_adds_model_and_bridge(monkeypatch, tmp_path):
    module = load_launch(monkeypatch, make_share(tmp_path, {"scale5": "static_transforms: []\n", "xe26": "static_transforms: []\n"}))
    from launch_ros.actions import Node

    def executables(**configs):
        return [a.node_executable for a in expand(module, **configs)[1] if isinstance(a, Node)]

    assert executables() == ["system_monitor"]  # 기본은 뷰어 없음
    assert executables(viewer="true", vehicle="xe26") == ["system_monitor", "robot_state_publisher", "foxglove_bridge"]


def test_source_sim_and_hil(monkeypatch, tmp_path):
    share = make_share(tmp_path / "bringup", {"scale5": "static_transforms: []\n"})
    installed = {}
    for package, launch_file in [("mad_fusion", "fusion.launch.py"), ("control_driver", "control.launch.py"), ("mad_sim", "sim.launch.py")]:
        pkg_share = tmp_path / package
        (pkg_share / "launch").mkdir(parents=True)
        (pkg_share / "launch" / launch_file).write_text(EMPTY_LAUNCH, encoding="utf-8")
        installed[package] = str(pkg_share)
    module = load_launch(monkeypatch, share, installed)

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


def test_unregistered_team_is_reported(monkeypatch, tmp_path):
    module = load_launch(monkeypatch, make_share(tmp_path, {"scale5": "static_transforms: []\n"}))
    monkeypatch.setattr(module, "TEAM_LAUNCHES", [("fusion", "mad_fusion", "fusion.launch.py")])
    assert module.unregistered({"camera", "fusion"}) == {"camera"}
    from launch.actions import LogInfo

    logs = ["".join(s.text for s in a.msg) for a in expand(module, only="camera")[1] if isinstance(a, LogInfo)]
    assert any("camera 팀 런치가 TEAM_LAUNCHES 에 없어" in text for text in logs)


def test_fake_input_skips_hardware(monkeypatch, tmp_path):
    share = make_share(tmp_path / "bringup", {"scale5": "static_transforms: []\n"})
    installed = {}
    for package, launch_file in [("mad_fusion", "fusion.launch.py"), ("control_driver", "control.launch.py")]:
        (tmp_path / package / "launch").mkdir(parents=True)
        (tmp_path / package / "launch" / launch_file).write_text(EMPTY_LAUNCH, encoding="utf-8")
        installed[package] = str(tmp_path / package)
    module = load_launch(monkeypatch, share, installed)
    included = included_packages(expand(module, fake="true")[1])
    assert included["mad_fusion"]["fake"] == "true"
    assert "control_driver" not in included  # 가짜 입력으로 바퀴가 돌지 않게


@pytest.mark.parametrize(
    "config, message",
    [
        ({"fake": "ture"}, "fake:=ture"),
        ({"use_sim_time": "on"}, "use_sim_time:=on"),
        ({"viewer": "ture"}, "viewer:=ture"),
        ({"fak": "true"}, "모르는 인자: fak"),
    ],
)
def test_mistyped_argument_stops_the_launch(monkeypatch, tmp_path, config, message):
    """오타를 말없이 넘기면 실제 모드로 떠서 control_driver 까지 켜진다."""
    share = make_share(tmp_path / "bringup", {"scale5": "static_transforms: []\n"})
    module = load_launch(monkeypatch, share)
    with pytest.raises(ValueError, match=message):
        expand(module, **config)


def test_unknown_only_name_says_what_to_do(monkeypatch, tmp_path):
    module = load_launch(monkeypatch, make_share(tmp_path, {}))
    with pytest.raises(ValueError) as error:
        module.select_launches({"gsp"})
    text = str(error.value)
    assert "gsp" in text
    for team, package, _ in module.TEAM_LAUNCHES:  # 쓸 수 있는 이름
        assert team in text and package in text
    assert "src/bringup/mad_bringup/launch/system.launch.py" in text  # 새 패키지를 등록할 파일


def test_unregistered_team_warning_names_the_file(monkeypatch, tmp_path):
    module = load_launch(monkeypatch, make_share(tmp_path, {"scale5": "static_transforms: []\n"}))
    monkeypatch.setattr(module, "TEAM_LAUNCHES", [t for t in module.TEAM_LAUNCHES if t[0] != "lidar"])
    from launch.actions import LogInfo

    _, actions = expand(module, only="lidar")
    logs = ["".join(s.text for s in a.msg) for a in actions if isinstance(a, LogInfo)]
    assert any("src/bringup/mad_bringup/launch/system.launch.py" in text for text in logs)
