"""가짜 보드 자체 확인: 잘리거나 깨진 줄에도 스케치처럼 계속 동작한다."""

import os
import select
import time

import pytest

pytest.importorskip("control_driver")

from fake_board import FakeBoard  # noqa: E402


def read_until(fd: int, text: bytes, timeout: float = 2.0) -> bytes:
    data, end = b"", time.monotonic() + timeout
    while time.monotonic() < end and text not in data:
        if select.select([fd], [], [], 0.05)[0]:
            data += os.read(fd, 4096)
    return data


def test_broken_lines_are_ignored_and_board_keeps_answering(tmp_path):
    board = FakeBoard(str(tmp_path / "port"))
    fd = os.open(board.link, os.O_RDWR | os.O_NOCTTY)
    try:
        os.write(fd, b"C,1?\n\xff\xfe\nC,1710\n" + b"C,1710,1500" + b" " * 40 + b"\n")
        time.sleep(0.1)
        os.write(fd, b"?\r\n")
        assert b"H,MAD_SCALE5," in read_until(fd, b"H,MAD_SCALE5,")
        assert b"S,1500,1500,1" in read_until(fd, b"S,1500,1500,1")  # 무시한 줄은 워치독을 풀지 않는다
        assert board.drives() == []
    finally:
        os.close(fd)
        board.unplug()
