"""보드 시리얼 규약 (스케치 firmware/arduino/scale5_controller 와 같아야 한다)."""

import pytest
from control_driver.protocol import (
    HELLO_REQUEST,
    PROTOCOL_VERSION,
    BoardStatus,
    encode_command,
    parse_hello,
    parse_status,
)


def test_encode_command():
    assert encode_command(1590, 1420) == "C,1590,1420\n"
    assert HELLO_REQUEST == "?\n"


@pytest.mark.parametrize("drive,steer", [(799, 1500), (1500, 2201)])
def test_encode_rejects_out_of_range(drive, steer):
    with pytest.raises(ValueError):
        encode_command(drive, steer)


def test_parse_status():
    assert parse_status("S,1500,1480,1\r\n") == BoardStatus(1500, 1480, True)
    assert parse_status("S,1590,1420,0") == BoardStatus(1590, 1420, False)
    for bad in ("", "# scale5_controller start", "S,1500,1480", "S,a,b,0", "S,1500,1480,2", "C,1500,1500"):
        assert parse_status(bad) is None


def test_parse_hello():
    assert parse_hello(f"H,MAD_SCALE5,{PROTOCOL_VERSION}\r\n") == PROTOCOL_VERSION
    assert parse_hello("H,OTHER_BOARD,1") is None
    assert parse_hello("H,MAD_SCALE5,x") is None
    assert parse_hello("S,1500,1500,0") is None


def test_sketch_matches_protocol():
    """스케치의 규약 버전·펄스 범위가 파이썬 쪽과 같은지 (저장소 안에서만 확인)."""
    import os
    import re

    sketch = os.path.join(
        os.path.dirname(__file__), "..", "..", "..", "..", "firmware", "arduino", "scale5_controller", "scale5_controller.ino"
    )
    if not os.path.isfile(sketch):
        pytest.skip("저장소 밖에서 실행 (스케치 없음)")
    with open(sketch, encoding="utf-8") as f:
        text = f.read()
    from control_driver import protocol

    assert int(re.search(r"PROTOCOL_VERSION = (\d+);", text).group(1)) == protocol.PROTOCOL_VERSION
    assert int(re.search(r"PULSE_MIN = (\d+);", text).group(1)) == protocol.PULSE_MIN
    assert int(re.search(r"PULSE_MAX = (\d+);", text).group(1)) == protocol.PULSE_MAX
    assert f'"H,{protocol.BOARD_NAME},"' in text
