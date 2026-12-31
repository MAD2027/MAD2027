"""제어 설정이 없는 차량이면 /system/status 로 알리는지."""

import subprocess
import sys

import pytest

rclpy = pytest.importorskip("rclpy", reason="ROS2 환경(컨테이너/CI)에서만 실행")

from mad_interfaces.msg import NodeStatus  # noqa: E402


def test_publishes_warning_with_vehicle_name():
    from control_driver.missing_config import MissingConfig

    rclpy.init(args=["--ros-args", "-p", "vehicle:=xe26"])
    node = MissingConfig()
    sent = []
    node.status_pub.publish = sent.append
    node.publish_status()
    node.destroy_node()
    rclpy.try_shutdown()
    assert (sent[0].team, sent[0].level) == ("control", NodeStatus.WARN)
    assert "xe26" in sent[0].message and "제어 없음" in sent[0].message


def test_second_ctrl_c_is_ignored():
    """ros2 launch 는 Ctrl+C 를 한 번 더 보낼 수 있다. 종료 중에 받아도 오류(exit -2)가 되면 안 된다."""
    code = (
        "import os, signal, rclpy, rclpy.node\n"
        "signal.signal(signal.SIGINT, signal.default_int_handler)\n"
        "from control_driver.missing_config import main\n"
        "def again(*a): os.kill(os.getpid(), signal.SIGINT)\n"
        "def stop(node): raise KeyboardInterrupt\n"
        "destroy = rclpy.node.Node.destroy_node\n"
        "rclpy.spin = stop\n"
        "rclpy.node.Node.destroy_node = lambda self: (again(), destroy(self))\n"
        "main()\n"
        "again()\n"
    )
    result = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=30)
    assert result.returncode == 0, result.stderr


@pytest.mark.parametrize("module", ["control_driver.missing_config"])
@pytest.mark.parametrize("closed_first", [True, False])
def test_shutdown_race(module, closed_first):
    """Ctrl+C 를 받으면 rclpy 도 shutdown 한다. 그쪽이 먼저 닫아서 난 오류만 넘기고, 다른 오류는 그대로 올린다."""
    # 두 번째 shutdown 은 rclpy 가 실제로 내는 'already called' 오류를 만든다
    closing = "    context = get_default_context()\n    context.shutdown()\n    context.shutdown()\n"
    other = "    raise RCLError('other error')\n"
    code = (
        "import rclpy\n"
        "from rclpy._rclpy_pybind11 import RCLError\n"
        "from rclpy.utilities import get_default_context\n"
        f"from {module} import main\n"
        "def stop(node): raise KeyboardInterrupt\n"
        "def racing():\n"
        + (closing if closed_first else other) +
        "rclpy.spin = stop\n"
        "rclpy.try_shutdown = racing\n"
        "main()\n"
    )
    result = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=30)
    if closed_first:
        assert result.returncode == 0, result.stderr
    else:
        assert result.returncode != 0 and "other error" in result.stderr, result.stderr


def test_external_shutdown_is_clean():
    """SIGINT 를 rclpy 가 먼저 처리하면 spin 이 ExternalShutdownException 을 낸다. 오류(exit 1)가 아니다."""
    code = (
        "import rclpy\n"
        "from rclpy.executors import ExternalShutdownException\n"
        "from control_driver.missing_config import main\n"
        "def stop(node):\n"
        "    rclpy.shutdown()\n"
        "    raise ExternalShutdownException\n"
        "rclpy.spin = stop\n"
        "main()\n"
    )
    result = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=30)
    assert result.returncode == 0, result.stderr
