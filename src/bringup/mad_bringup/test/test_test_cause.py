"""./mad test 가 테스트를 시작하지 못한 원인을, 다른 터미널의 실행에 가려지지 않고 보여 주는지.

log/latest_test 는 마지막에 시작한 colcon test 를 가리키므로 다른 터미널의 기록일 수 있다.
"""

import os
import shutil
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[4]

# 내 테스트는 수집에 실패하고, 그사이 latest_test 는 다른 터미널의 실행을 가리킨다
FAKE_COLCON = """#!/bin/sh
case "$1" in
  list) printf "my_pkg\\nmsg_pkg\\n" ;;
  test)
    mkdir -p build/my_pkg log/latest_test/other_pkg
    echo "1 passed" >log/latest_test/other_pkg/stdout.log
    printf '%s\\n' '<error message="collection failure">import no_such' \\
      "E   ModuleNotFoundError: No module named &lt;no_such&gt;</error></testcase>" \\
      >build/my_pkg/pytest.xml
    exit 1 ;;
  test-result) exit 1 ;;
esac
"""


# conftest.py 의 import 실패나 os.abort() 면 colcon 이 원인 없는 결과 파일을 쓴다.
# OTHER_FAILED=1 이면 옆 패키지에 보통 실패가 함께 있다
NO_RESULT_COLCON = """#!/bin/sh
case "$1" in
  list) printf "my_pkg\\nmsg_pkg\\n" ;;
  test)
    mkdir -p build/my_pkg build/msg_pkg
    echo '<error message="The test invocation failed without generating a result file."/>' \\
      >build/my_pkg/pytest.xml
    [ OTHER_FAILED = 0 ] || echo "E   assert 1 == 2</failure></testcase>" >build/msg_pkg/pytest.xml
    exit 1 ;;
  test-result) exit 1 ;;
esac
"""


def run_mad_test(tmp_path, colcon):
    shutil.copy(REPO / "mad", tmp_path / "mad")
    fake = tmp_path / "bin" / "colcon"
    fake.parent.mkdir()
    fake.write_text(colcon)
    fake.chmod(0o755)
    env = dict(os.environ, PATH=f"{fake.parent}:{os.environ['PATH']}")

    result = subprocess.run(
        [str(tmp_path / "mad"), "test", "my_pkg", "msg_pkg"],
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
    )

    assert result.returncode == 1
    return result.stdout.split("── 테스트 결과")[0]


def test_shows_own_cause_when_latest_log_is_another_run(tmp_path):
    cause = run_mad_test(tmp_path, FAKE_COLCON)

    assert "E   ModuleNotFoundError: No module named <no_such>\n" in cause, cause
    assert "stdout_stderr.log" not in cause, cause


@pytest.mark.parametrize("other_failed", [False, True])
def test_points_to_log_when_no_result_file_was_made(tmp_path, other_failed):
    cause = run_mad_test(tmp_path, NO_RESULT_COLCON.replace("OTHER_FAILED", str(int(other_failed))))

    assert "log/latest_test/<패키지>/stdout_stderr.log" in cause, cause
    assert "다른 터미널" in cause, cause
    assert ("E   assert 1 == 2\n" in cause) == other_failed, cause
    assert "</" not in cause, cause
