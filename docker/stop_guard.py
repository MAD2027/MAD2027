#!/usr/bin/env python3
"""./mad dev 컨테이너의 첫 프로세스(PID 1). 컨테이너가 끝나기 전에 안에서 도는 것들에 종료 신호를 보낸다.

`docker stop` 은 PID 1 에만 SIGTERM 을 보내고, PID 1 이 끝나거나 유예 시간이 지나면 나머지를 모두 강제 종료한다.
대화형 bash 가 PID 1 이면 control_node 는 신호를 받지 못해 중립(정지)을 보내지 못한다.
"""

import os
import signal
import subprocess
import sys
import time

HUP_AFTER_S = 0.5  # 대화형 bash 는 SIGTERM 을 무시하므로 남은 것에 SIGHUP 도 보낸다
STOP_WAIT_S = 2.0  # docker stop 이 강제 종료하기 전에 끝낸다 (Docker Desktop 에서 약 3초였다)
POLL_S = 0.02


def others_alive() -> bool:
    """나 말고 살아 있는(좀비가 아닌) 프로세스가 있는지."""
    for name in os.listdir("/proc"):
        if not name.isdigit() or int(name) == os.getpid():
            continue
        try:
            with open(f"/proc/{name}/stat", encoding="ascii", errors="replace") as f:
                state = f.read().rsplit(")", 1)[1].split()[0]
        except OSError:
            continue
        if state not in ("Z", "X"):
            return True
    return False


def signal_everyone(signum: int) -> None:
    try:
        os.kill(-1, signum)  # PID 1 에서는 컨테이너 안의 다른 모든 프로세스 (docker exec 로 연 것 포함)
    except OSError:
        pass  # 받을 프로세스가 없음


def reap(child: subprocess.Popen) -> None:
    """끝난 자식을 거둔다 (PID 1 은 고아가 된 프로세스도 거둬야 한다)."""
    while True:
        try:
            pid, status = os.waitpid(-1, os.WNOHANG)
        except ChildProcessError:
            return
        if pid == 0:
            return
        if pid == child.pid:
            child.returncode = os.waitstatus_to_exitcode(status)


def guard(command: list, signal_all=signal_everyone, alive=others_alive, env=None) -> int:
    """command 를 실행하고, 종료 신호를 받거나 command 가 끝나면 남은 프로세스를 정리한 뒤 종료 코드를 돌려준다."""
    stop = []
    for signum in (signal.SIGTERM, signal.SIGHUP):
        signal.signal(signum, lambda s, f: stop.append(s))
    # Ctrl+C 는 실행 중인 프로그램이 받는다. SIG_IGN 은 자식이 물려받으므로 빈 처리기를 쓴다
    for signum in (signal.SIGINT, signal.SIGQUIT):
        signal.signal(signum, lambda s, f: None)
    try:
        child = subprocess.Popen(command, env=env)
    except OSError as e:
        print(f"{command[0]}: {e.strerror}", file=sys.stderr)
        return 127

    while not stop and child.returncode is None:
        reap(child)
        time.sleep(POLL_S)

    # 첫 셸에서 exit 해도 다른 창에서 실행 중인 것은 곧 강제 종료되므로 같은 절차를 거친다
    start = time.monotonic()
    reap(child)
    if alive():
        signal_all(signal.SIGTERM)
        hup_sent = False
        while alive() and time.monotonic() - start < STOP_WAIT_S:
            if not hup_sent and time.monotonic() - start >= HUP_AFTER_S:
                signal_all(signal.SIGHUP)
                hup_sent = True
            time.sleep(POLL_S)
            reap(child)
    reap(child)
    code = child.returncode
    if code is None:
        return 128 + (stop[0] if stop else signal.SIGTERM)
    return code if code >= 0 else 128 - code


def original_env() -> dict:
    """파이썬이 덧붙인 값(C 로캘의 LC_CTYPE) 없이, 받은 환경 변수 그대로."""
    with open("/proc/self/environ", "rb") as f:
        pairs = f.read().split(b"\0")
    return dict(os.fsdecode(p).split("=", 1) for p in pairs if b"=" in p)


def main() -> None:
    command = sys.argv[1:] or ["bash"]
    if os.getpid() != 1:  # 컨테이너 밖에서 모든 프로세스에 신호를 보내지 않는다
        os.execvp(command[0], command)
    sys.exit(guard(command, env=original_env()))


if __name__ == "__main__":
    main()
