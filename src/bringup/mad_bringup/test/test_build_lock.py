"""터미널 두 개에서 ./mad build(test) 를 동시에 돌려도 빌드는 한 번에 하나씩 하는지.

같은 build/ 에 두 colcon 이 함께 쓰면 "C compiler is not able to compile" 같은 CMake 오류로 실패한다.
진짜 빌드 대신 가짜 colcon 을 써서 순서만 본다.
"""

import os
import shutil
import subprocess
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[4]

# release 파일이 생길 때까지 "빌드 중". 남는 프로세스는 빌드가 띄우고 간 데몬을 흉내 낸다
FAKE_COLCON = """#!/bin/sh
echo "start $WHO" >>events
sleep 30 >/dev/null 2>&1 &
echo $! >>leftover
while [ ! -e release ]; do sleep 0.05; done
echo "end $WHO" >>events
"""


def read(path: Path) -> str:
    return path.read_text() if path.exists() else ""


def wait_until(condition) -> None:
    end = time.monotonic() + 20
    while not condition():
        assert time.monotonic() < end, "20초 안에 일어나지 않았습니다"
        time.sleep(0.05)


def test_second_build_waits_for_the_first(tmp_path):
    shutil.copy(REPO / "mad", tmp_path / "mad")
    fake = tmp_path / "bin" / "colcon"
    fake.parent.mkdir()
    fake.write_text(FAKE_COLCON)
    fake.chmod(0o755)
    events = tmp_path / "events"
    release = tmp_path / "release"
    procs = []

    def build(who):
        env = dict(os.environ, WHO=who, PATH=f"{fake.parent}:{os.environ['PATH']}")
        with open(tmp_path / f"{who}.out", "w") as out:
            p = subprocess.Popen(
                [str(tmp_path / "mad"), "build"], env=env, stdout=out, stderr=subprocess.STDOUT
            )
        procs.append(p)
        return p

    try:
        build("A")
        wait_until(lambda: "start A" in read(events))
        build("B")
        wait_until(lambda: "다른 터미널" in read(tmp_path / "B.out") or "start B" in read(events))
        release.touch()
        for p in procs:
            assert p.wait(timeout=20) == 0, read(tmp_path / "A.out") + read(tmp_path / "B.out")
        assert read(events).split("\n")[:4] == ["start A", "end A", "start B", "end B"]
        assert "다른 터미널" in read(tmp_path / "B.out")
        assert "다른 터미널" not in read(tmp_path / "A.out")

        # 빌드가 띄운 프로세스가 남아 있어도 다음 빌드는 기다리지 않는다
        assert build("C").wait(timeout=20) == 0
        assert "다른 터미널" not in read(tmp_path / "C.out")
    finally:
        release.touch()
        for p in procs:
            p.kill()
        for pid in read(tmp_path / "leftover").split():
            subprocess.run(["kill", pid], capture_output=True)
