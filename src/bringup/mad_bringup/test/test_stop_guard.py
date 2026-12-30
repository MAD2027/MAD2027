"""./mad dev 컨테이너의 PID 1 (docker/stop_guard.py): 종료 신호를 안의 프로세스에 전하고 끝날 때까지 기다리는지.

docker 없이, 시험용 새 세션 안의 프로세스를 '컨테이너 안의 모든 프로세스'로 보고 확인한다.
"""

import os
import signal
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
GUARD = ROOT / "docker" / "stop_guard.py"

# guard() 를 부르되, 신호를 보낼 범위를 이 세션으로 좁힌다
HARNESS = """
import os, sys
sys.path.insert(0, sys.argv[1])
import stop_guard

def members():
    for name in os.listdir("/proc"):
        if name.isdigit() and int(name) != os.getpid():
            try:
                with open(f"/proc/{name}/stat") as f:
                    fields = f.read().rsplit(")", 1)[1].split()
            except OSError:
                continue
            if fields[0] not in ("Z", "X") and int(fields[3]) == os.getsid(0):
                yield int(name)

def signal_all(signum):
    for pid in members():
        try:
            os.kill(pid, signum)
        except OSError:
            pass

sys.exit(stop_guard.guard(sys.argv[2:], signal_all=signal_all, alive=lambda: any(members())))
"""

# SIGTERM 을 받으면 정리에 0.3초를 쓰고 파일에 남긴다 (control_node 의 중립 보내기 대신)
NODE = """
import signal, sys, time
def stop(*_):
    time.sleep(0.3)
    open(sys.argv[1], "w").write("neutral")
    sys.exit(0)
signal.signal(signal.SIGTERM, stop)
signal.signal(signal.SIGHUP, signal.SIG_IGN)
open(sys.argv[1] + ".ready", "w").close()
time.sleep(60)
"""


def start(*command):
    return subprocess.Popen(
        [sys.executable, "-c", HARNESS, str(GUARD.parent), *command], start_new_session=True
    )


def wait_for(path, timeout=10.0):
    end = time.monotonic() + timeout
    while not path.exists():
        assert time.monotonic() < end, f"{path} 가 생기지 않음"
        time.sleep(0.02)


def finish(proc):
    try:
        return proc.wait(timeout=15)
    finally:
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass


def test_stop_signal_reaches_other_process_groups_and_waits(tmp_path):
    """docker stop: 다른 프로세스 그룹(다른 창의 런치 같은 것)도 신호를 받고, 정리를 마칠 때까지 기다린다."""
    first, other = tmp_path / "first", tmp_path / "other"
    script = (
        "import subprocess, sys; "
        "subprocess.Popen([sys.executable, '-c', sys.argv[1], sys.argv[3]], preexec_fn=__import__('os').setpgrp); "
        "subprocess.run([sys.executable, '-c', sys.argv[1], sys.argv[2]])"
    )
    proc = start(sys.executable, "-c", script, NODE, str(first), str(other))
    wait_for(Path(f"{first}.ready"))
    wait_for(Path(f"{other}.ready"))
    proc.send_signal(signal.SIGTERM)
    finish(proc)
    assert first.read_text() == "neutral"
    assert other.read_text() == "neutral"


def test_first_command_exit_still_stops_the_rest(tmp_path):
    """첫 셸에서 exit 해도 남은 것은 강제 종료 전에 신호를 받는다. 종료 코드는 첫 명령의 것."""
    other = tmp_path / "other"
    script = (
        "import subprocess, sys, os, time; "
        "subprocess.Popen([sys.executable, '-c', sys.argv[1], sys.argv[2]], preexec_fn=os.setpgrp)\n"
        "while not os.path.exists(sys.argv[2] + '.ready'): time.sleep(0.02)\n"
        "sys.exit(7)"
    )
    proc = start(sys.executable, "-c", script, NODE, str(other))
    assert finish(proc) == 7
    assert other.read_text() == "neutral"


def test_process_ignoring_signals_does_not_delay_past_docker_grace(tmp_path):
    ready = tmp_path / "ready"
    code = (
        "import signal, sys, time; "
        "signal.signal(signal.SIGTERM, signal.SIG_IGN); signal.signal(signal.SIGHUP, signal.SIG_IGN); "
        "open(sys.argv[1], 'w').close(); time.sleep(60)"
    )
    proc = start(sys.executable, "-c", code, str(ready))
    wait_for(ready)
    began = time.monotonic()
    proc.send_signal(signal.SIGTERM)
    finish(proc)
    assert time.monotonic() - began < 2.8  # Docker Desktop 의 docker stop 유예는 약 3초였다


def test_command_keeps_default_ctrl_c_and_exit_code():
    code = "import signal, sys; sys.exit(5 if signal.getsignal(signal.SIGINT) is signal.default_int_handler else 6)"
    assert finish(start(sys.executable, "-c", code)) == 5


def test_outside_container_only_runs_the_command():
    """PID 1 이 아니면 아무 프로세스에도 신호를 보내지 않고 명령만 실행한다."""
    result = subprocess.run(
        [sys.executable, str(GUARD), "sh", "-c", "echo $$; exit 4"], capture_output=True, text=True, timeout=10
    )
    assert result.returncode == 4 and result.stdout.strip().isdigit()


def test_mad_dev_runs_the_guard_as_first_process():
    assert '"$IMAGE" python3 /ws/docker/stop_guard.py "${@:-bash}"' in (ROOT / "mad").read_text(encoding="utf-8")
