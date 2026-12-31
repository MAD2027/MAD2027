"""Ctrl+C 를 두 번 받아도 정상 종료하는지 확인한다."""

import subprocess
import sys

import pytest


@pytest.mark.parametrize("module", ["mad_sim.sim_bridge"])
def test_second_ctrl_c_is_ignored(module):
    """ros2 launch 는 Ctrl+C 를 한 번 더 보낼 수 있다. 종료 중에 받아도 오류(exit -2)가 되면 안 된다."""
    code = (
        "import os, signal, rclpy, rclpy.node\n"
        "signal.signal(signal.SIGINT, signal.default_int_handler)\n"
        f"from {module} import main\n"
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


@pytest.mark.parametrize("module", ["mad_sim.sim_bridge"])
@pytest.mark.parametrize("error, clean", [("ExternalShutdownException", True), ("RuntimeError", False)])
def test_external_shutdown_is_clean_but_real_errors_show(module, error, clean):
    """SIGINT 를 rclpy 가 먼저 처리하면 spin 이 ExternalShutdownException 을 낸다. 오류가 아니다. 다른 예외는 그대로 드러낸다."""
    code = (
        "import rclpy\n"
        "from rclpy.executors import ExternalShutdownException\n"
        f"from {module} import main\n"
        "def stop(node):\n"
        "    rclpy.shutdown()\n"
        f"    raise {error}\n"
        "rclpy.spin = stop\n"
        "main()\n"
    )
    result = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=30)
    assert (result.returncode == 0) is clean, result.stderr
    assert clean or error in result.stderr


@pytest.mark.parametrize("module", ["mad_sim.sim_bridge"])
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
