"""의사 터미널(pty)로 흉내 낸 1/5 카 보드. 스케치(scale5_controller.ino)와 같은 규약으로 답한다.

첫 C 줄 전과 C 줄이 300 ms 없을 때 워치독 = 1, S 줄은 50 ms 마다, '?' 에는 H 줄로 답한다.
"""

import os
import pty
import re
import select
import threading
import time
import tty

from control_driver.protocol import PROTOCOL_VERSION, PULSE_MAX, PULSE_MIN

NEUTRAL_US = 1500
WATCHDOG_S = 0.3
STATUS_S = 0.05
LINE_MAX = 31  # 스케치의 줄 버퍼. 더 긴 줄은 통째로 버린다
COMMAND = re.compile(r"C,\s*([+-]?\d+),\s*([+-]?\d+)", re.ASCII)


def parse_command(line: str) -> tuple[int, int] | None:
    """스케치 handleCommand 처럼 C 줄을 해석한다. 잘리거나 깨진 줄은 None (무시), 맞으면 범위로 자른 (구동, 조향)."""
    line = line.replace("\r", "")
    match = COMMAND.fullmatch(line)
    if match is None or len(line) > LINE_MAX:
        return None
    drive, steer = (max(PULSE_MIN, min(PULSE_MAX, int(v))) for v in match.groups())
    return drive, steer


class FakeBoard:
    """link 경로에 가짜 USB 포트를 만든다. 받은 줄은 (monotonic 시각, 줄) 로 남긴다."""

    def __init__(self, link: str, answer_hello: bool = True) -> None:
        self.link, self.answer_hello = link, answer_hello
        self.estop = False  # True 면 비상정지처럼 명령이 와도 워치독 상태를 유지한다
        self.send_status = True
        self.lines: list[tuple[float, str]] = []
        self.master, self.slave = pty.openpty()
        tty.setraw(self.slave)  # 되울림(echo)을 끈다
        os.set_blocking(self.master, False)
        os.symlink(os.ttyname(self.slave), link)
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def _send(self, line: str) -> None:
        try:
            os.write(self.master, line.encode("ascii"))
        except BlockingIOError:
            pass  # 아무도 읽지 않아 버퍼가 가득 참

    def _run(self) -> None:
        buf, drive, steer, last_cmd, last_status = b"", NEUTRAL_US, NEUTRAL_US, None, 0.0
        while not self._stop.is_set():
            if select.select([self.master], [], [], 0.005)[0]:
                buf += os.read(self.master, 4096)
            now = time.monotonic()
            *done, buf = buf.split(b"\n")
            for line in (raw.decode("ascii", errors="replace") for raw in done):
                self.lines.append((now, line))
                command = parse_command(line)
                if line.replace("\r", "") == "?" and self.answer_hello:
                    self._send(f"H,MAD_SCALE5,{PROTOCOL_VERSION}\r\n")
                elif command is not None:
                    drive, steer = command
                    last_cmd = now
            if self.send_status and now - last_status >= STATUS_S:
                last_status = now
                watchdog = self.estop or last_cmd is None or now - last_cmd > WATCHDOG_S
                self._send(f"S,{NEUTRAL_US if watchdog else drive},{steer},{int(watchdog)}\r\n")

    def drives(self, since: float = 0.0) -> list[tuple[float, int]]:
        """since 뒤에 받아들인 C 줄의 (시각, 구동 펄스). 무시한 줄은 뺀다."""
        parsed = [(t, parse_command(line)) for t, line in list(self.lines) if t >= since]
        return [(t, command[0]) for t, command in parsed if command is not None]

    def unplug(self) -> None:
        """USB 를 뽑는다. 연 쪽은 이후 입출력에서 오류를 받는다."""
        if self._stop.is_set():
            return
        os.unlink(self.link)
        self._stop.set()
        self._thread.join()
        os.close(self.master)
        os.close(self.slave)
