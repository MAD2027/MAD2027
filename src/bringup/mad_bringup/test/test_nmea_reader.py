"""nmea_reader 를 의사 터미널(pty)에 붙여 문장이 str 로 발행되는지 확인한다."""

import os
import pty
import time

import pytest

pytest.importorskip("rclpy", reason="ROS2 환경(컨테이너/CI)에서만 실행")

GGA = "$GPGGA,123519,4807.038,N,01131.000,E,4,08,0.9,545.4,M,46.9,M,,*42"


def test_decode_sentence():
    from mad_bringup.nmea_reader import decode_sentence

    assert decode_sentence(GGA.encode() + b"\r\n") == GGA
    assert decode_sentence(b"") is None
    assert decode_sentence(b"038,N,01131.000,E\r\n") is None  # 앞이 잘린 줄


def test_reads_from_serial_port():
    import rclpy
    from mad_bringup.nmea_reader import NmeaReader

    master, slave = pty.openpty()
    rclpy.init(args=["--ros-args", "-p", f"port:={os.ttyname(slave)}"])
    node = NmeaReader()
    sent = []
    node.pub.publish = sent.append
    try:
        end = time.monotonic() + 5.0
        while not sent and time.monotonic() < end:
            os.write(master, GGA.encode() + b"\r\n")
            time.sleep(0.05)
        assert sent and sent[0].sentence == GGA
        assert sent[0].header.frame_id == "gps_link"
    finally:
        node.close()
        node.destroy_node()
        rclpy.shutdown()
        os.close(master)
        os.close(slave)
