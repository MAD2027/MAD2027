"""./mad check 의 판정 로직 (장치 없이 확인)."""

import os

from mad_bringup.hwcheck import (
    FAIL,
    OK,
    WARN,
    Result,
    apply_require,
    find_arduinos,
    judge_camera_formats,
    judge_gps,
    judge_rmem,
    nmea_checksum_ok,
    parse_gga,
    usb_ids,
)


def nmea(body: str) -> str:
    """체크섬을 붙인 NMEA 문장."""
    calc = 0
    for ch in body:
        calc ^= ord(ch)
    return f"${body}*{calc:02X}"


def gga(quality: int, sats: int = 18, hdop: str = "0.6") -> str:
    return nmea(f"GNGGA,123519.00,3723.2475,N,12658.1234,E,{quality},{sats:02d},{hdop},45.0,M,18.0,M,1.0,0000")


def test_checksum():
    line = gga(4)
    assert nmea_checksum_ok(line)
    assert not nmea_checksum_ok(line[:-2] + "00")
    assert not nmea_checksum_ok("$GNGGA,1,2,3")  # 체크섬 없음


def test_parse_gga():
    assert parse_gga(gga(4, 21, "0.55")) == (4, 21, 0.55)
    assert parse_gga(gga(0, 0, "")) == (0, 0, None)
    assert parse_gga(nmea("GNRMC,123519.00,A,3723.2475,N")) is None
    assert parse_gga("쓰레기") is None


def test_gps_best_quality_wins():
    r = judge_gps([gga(5), gga(4), gga(1), nmea("GNRMC,1,A")])
    assert r.level == OK and "RTK Fixed" in r.message and "NMEA 4문장" in r.message


def test_gps_float_and_sps_are_warnings():
    assert judge_gps([gga(5)]).level == WARN
    sps = judge_gps([gga(1)])
    assert sps.level == WARN and "USB-C" in sps.message


def test_gps_no_data_is_failure():
    assert judge_gps([]).level == FAIL
    assert judge_gps([nmea("GNRMC,1,A")]).level == FAIL


def test_rmem():
    assert judge_rmem(33554432).level == OK
    assert judge_rmem(212992).level == WARN


V4L2 = """ioctl: VIDIOC_ENUM_FMT
	Type: Video Capture

	[0]: 'UYVY' (UYVY 4:2:2)
		Size: Discrete 1920x1080
		Size: Discrete 1920x1536
	[1]: 'MJPG' (Motion-JPEG, compressed)
		Size: Discrete 1280x720
"""


def test_camera_formats():
    r = judge_camera_formats(V4L2)
    assert r.level == OK and "UYVY" in r.message and "MJPG" not in r.message
    assert judge_camera_formats("").level == WARN


def make_tty(tmp_path, name: str, vid: str, pid: str) -> None:
    """가짜 sysfs: /sys/class/tty/<name>/device → .../usb/1-1/1-1:1.0, idVendor 는 1-1 에."""
    usb = tmp_path / "sys" / "devices" / "usb" / f"1-{name}"
    iface = usb / "1-1:1.0"
    iface.mkdir(parents=True)
    (usb / "idVendor").write_text(vid + "\n")
    (usb / "idProduct").write_text(pid + "\n")
    tty = tmp_path / "sys" / "class" / "tty" / name
    tty.mkdir(parents=True)
    os.symlink(iface, tty / "device")
    (tmp_path / "dev").mkdir(exist_ok=True)
    (tmp_path / "dev" / name).write_text("")


def test_usb_ids_and_arduino_search(tmp_path):
    make_tty(tmp_path, "ttyACM0", "1546", "01a9")  # GPS
    make_tty(tmp_path, "ttyACM1", "2341", "0042")  # 정품 Mega
    make_tty(tmp_path, "ttyUSB0", "1A86", "7523")  # CH340 (대문자도 처리)
    make_tty(tmp_path, "ttyUSB1", "10c4", "ea60")  # IMU
    sys_root, dev_root = str(tmp_path / "sys"), str(tmp_path / "dev")
    assert usb_ids("ttyACM0", sys_root) == ("1546", "01a9")
    assert usb_ids("ttyACM9", sys_root) is None
    assert find_arduinos(dev_root, sys_root) == [f"{dev_root}/ttyACM1", f"{dev_root}/ttyUSB0"]
    exclude = {os.path.realpath(f"{dev_root}/ttyUSB0")}
    assert find_arduinos(dev_root, sys_root, exclude) == [f"{dev_root}/ttyACM1"]


def test_require_turns_missing_into_failure():
    results = [Result("GPS", WARN, "없음"), Result("IMU", WARN, "없음"), Result("라이다", OK, "응답")]
    out = apply_require(results, {"gps", "lidar"})
    assert [r.level for r in out] == [FAIL, WARN, OK]
