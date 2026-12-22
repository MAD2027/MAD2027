"""의사 터미널(pty)로 흉내 낸 1/5 카 보드. 스케치(scale5_controller.ino)와 같은 규약으로 답한다.

첫 C 줄 전과 C 줄이 300 ms 없을 때 워치독 = 1, S 줄은 50 ms 마다, '?' 에는 H 줄로 답한다.
"""

import os
import pty
import select
import threading
import time
import tty

NEUTRAL_US = 1500
WATCHDOG_S = 0.3
STATUS_S = 0.05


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
            for line in (raw.decode("ascii") for raw in done):
                self.lines.append((now, line))
                if line == "?" and self.answer_hello:
                    self._send("H,MAD_SCALE5,1\r\n")
                elif line.startswith("C,"):
                    drive, steer = (int(v) for v in line.split(",")[1:])
                    last_cmd = now
            if self.send_status and now - last_status >= STATUS_S:
                last_status = now
                watchdog = self.estop or last_cmd is None or now - last_cmd > WATCHDOG_S
                self._send(f"S,{NEUTRAL_US if watchdog else drive},{steer},{int(watchdog)}\r\n")

    def drives(self, since: float = 0.0) -> list[tuple[float, int]]:
        """since 뒤에 받은 C 줄의 (시각, 구동 펄스)."""
        return [(t, int(line.split(",")[1])) for t, line in list(self.lines) if t >= since and line.startswith("C,")]

    def unplug(self) -> None:
        """USB 를 뽑는다. 연 쪽은 이후 입출력에서 오류를 받는다."""
        if self._stop.is_set():
            return
        os.unlink(self.link)
        self._stop.set()
        self._thread.join()
        os.close(self.master)
        os.close(self.slave)
