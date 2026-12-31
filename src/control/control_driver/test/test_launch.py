"""control.launch.py 를 실제로 불러와 펼쳐 본다 (ROS2 환경에서만)."""

import importlib.util
from pathlib import Path

import pytest

pytest.importorskip("launch_ros", reason="ROS2 환경(컨테이너/CI)에서만 실행")

PKG = Path(__file__).resolve().parent.parent


def expand(share: Path, monkeypatch, **configs):
    from launch import LaunchContext
    from launch.actions import DeclareLaunchArgument, OpaqueFunction

    spec = importlib.util.spec_from_file_location("control_launch", PKG / "launch" / "control.launch.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    monkeypatch.setattr(module, "get_package_share_directory", lambda package: str(share))

    entities = module.generate_launch_description().entities
    context = LaunchContext()
    for arg in (e for e in entities if isinstance(e, DeclareLaunchArgument)):
        context.launch_configurations[arg.name] = configs.get(arg.name, "".join(s.perform(context) for s in arg.default_value))
    opaque = next(e for e in entities if isinstance(e, OpaqueFunction))
    return opaque.execute(context) or []


@pytest.fixture
def share(tmp_path):
    (tmp_path / "config").mkdir()
    (tmp_path / "config" / "scale5.yaml").write_text((PKG / "config" / "scale5.yaml").read_text(encoding="utf-8"))
    return tmp_path


def test_scale5_starts_node(share, monkeypatch):
    from launch_ros.actions import Node

    actions = expand(share, monkeypatch)
    assert [a.node_executable for a in actions if isinstance(a, Node)] == ["control_node"]


def test_vehicle_without_config_is_skipped(share, monkeypatch):
    """통합 런치에서 vehicle:=xe26 을 골라도 오류 없이 제어만 빠지고, 빠진 사실은 상태로 알린다."""
    from launch.actions import LogInfo
    from launch_ros.actions import Node

    actions = expand(share, monkeypatch, vehicle="xe26")
    assert [a.node_executable for a in actions if isinstance(a, Node)] == ["control_missing"]
    assert any(isinstance(a, LogInfo) for a in actions)
