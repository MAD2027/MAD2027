"""system.launch.py 를 실제로 불러와 생성해 본다 (CI 는 런치를 실행하지 않으므로 여기서 확인)."""

import importlib.util
from pathlib import Path

import pytest

PKG = Path(__file__).resolve().parent.parent


def load_launch(monkeypatch, share: Path):
    pytest.importorskip("launch_ros", reason="ROS2 환경(컨테이너/CI)에서만 실행")
    from ament_index_python.packages import PackageNotFoundError

    spec = importlib.util.spec_from_file_location("system_launch", PKG / "launch" / "system.launch.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    def fake_share(package: str) -> str:
        if package == "mad_bringup":
            return str(share)
        raise PackageNotFoundError(package)  # 팀 패키지는 미설치로 처리

    monkeypatch.setattr(module, "get_package_share_directory", fake_share)
    return module


def make_share(tmp_path: Path, static_tf: dict[str, str], watched: str = "topics: []\n") -> Path:
    (tmp_path / "config" / "static_tf").mkdir(parents=True)
    (tmp_path / "config" / "system.yaml").write_text((PKG / "config" / "system.yaml").read_text(encoding="utf-8"))
    (tmp_path / "config" / "watched_topics.yaml").write_text(watched, encoding="utf-8")
    for vehicle, text in static_tf.items():
        (tmp_path / "config" / "static_tf" / f"{vehicle}.yaml").write_text(text, encoding="utf-8")
    return tmp_path


def expand(module, **configs):
    """OpaqueFunction 을 실제 런치처럼 펼친다. configs = 런치 인자 (기본값은 선언된 값)."""
    from launch import LaunchContext
    from launch.actions import DeclareLaunchArgument, OpaqueFunction

    entities = module.generate_launch_description().entities
    context = LaunchContext()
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
    assert [a.name for a in entities if isinstance(a, DeclareLaunchArgument)] == ["use_sim_time", "vehicle", "only"]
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
