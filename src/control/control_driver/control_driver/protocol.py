"""1/5 스케일카 아두이노 시리얼 규약 (ROS 의존성 없음 → 단위 테스트 용이).

USB 시리얼 115200 bps, 텍스트 한 줄씩. 스케치(firmware/arduino/scale5_controller)와 짝이다.
한쪽을 바꾸면 다른 쪽과 이 파일의 테스트를 같이 바꾼다.

  PC → 보드  C,<구동µs>,<조향µs>\\n      예) C,1590,1420
             ?\\n                          연결 확인. 보드는 HELLO 줄로 답한다
  보드 → PC  S,<구동µs>,<조향µs>,<워치독>\\n   50 ms 마다. 실제로 내보내는 펄스, 워치독 1 = 명령 끊겨 중립
             H,MAD_SCALE5,<규약버전>\\n       ? 에 대한 답
             # ...                             진단 줄 (무시)

보드는 WATCHDOG_MS(300 ms) 동안 C 줄이 없으면 구동을 중립으로 바꾼다. 그래서 PC 는 명령이 같아도 주기적으로 보낸다.
"""

from __future__ import annotations

from dataclasses import dataclass

PROTOCOL_VERSION = 1
BOARD_NAME = "MAD_SCALE5"
HELLO_REQUEST = "?\n"
PULSE_MIN, PULSE_MAX = 800, 2200  # 보드도 같은 범위로 자른다


@dataclass(frozen=True)
class BoardStatus:
    drive_us: int
    steer_us: int
    watchdog: bool  # True = 명령이 끊겨 보드가 중립으로 세움


def encode_command(drive_us: int, steer_us: int) -> str:
    """구동·조향 펄스 → 보낼 줄. 범위를 벗어나면 ValueError (변환부의 버그를 숨기지 않는다)."""
    for name, value in (("drive_us", drive_us), ("steer_us", steer_us)):
        if not PULSE_MIN <= int(value) <= PULSE_MAX:
            raise ValueError(f"{name}={value} 가 {PULSE_MIN}~{PULSE_MAX} µs 를 벗어납니다")
    return f"C,{int(drive_us)},{int(steer_us)}\n"


def parse_status(line: str) -> BoardStatus | None:
    """S 줄 → BoardStatus. 다른 줄이거나 깨졌으면 None."""
    parts = line.strip().split(",")
    if len(parts) != 4 or parts[0] != "S":
        return None
    try:
        drive, steer, wd = int(parts[1]), int(parts[2]), int(parts[3])
    except ValueError:
        return None
    if wd not in (0, 1):
        return None
    return BoardStatus(drive, steer, bool(wd))


def parse_hello(line: str) -> int | None:
    """H 줄 → 규약 버전. 우리 보드가 아니면 None."""
    parts = line.strip().split(",")
    if len(parts) != 3 or parts[0] != "H" or parts[1] != BOARD_NAME:
        return None
    try:
        return int(parts[2])
    except ValueError:
        return None
