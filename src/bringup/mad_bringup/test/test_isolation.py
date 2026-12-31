"""src/conftest.py 가 읽히는지 (pytest 설정이 바뀌면 조용히 빠질 수 있다)."""

import os


def test_tests_run_isolated():
    assert os.environ.get("ROS_LOCALHOST_ONLY") == "1"
