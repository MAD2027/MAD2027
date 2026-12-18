"""아두이노 포트 자동 탐색 (가짜 /dev, /sys 로 확인)."""

import os

from control_driver.ports import candidate_ports, usb_vendor


def make_tty(sys_root, name: str, vid: str | None) -> None:
    usb = os.path.join(sys_root, "devices", "usb1", f"1-{name}")
    iface = os.path.join(usb, f"1-{name}:1.0")
    os.makedirs(iface)
    if vid:
        with open(os.path.join(usb, "idVendor"), "w", encoding="ascii") as f:
            f.write(vid + "\n")
    tty = os.path.join(sys_root, "class", "tty", name)
    os.makedirs(tty)
    os.symlink(iface, os.path.join(tty, "device"))


def make_dev(dev_root, *names: str) -> None:
    for n in names:
        open(os.path.join(dev_root, n), "w").close()


def test_usb_vendor(tmp_path):
    sys_root = str(tmp_path / "sys")
    make_tty(sys_root, "ttyACM0", "2341")
    make_tty(sys_root, "ttyUSB0", None)
    assert usb_vendor("ttyACM0", sys_root) == "2341"
    assert usb_vendor("ttyUSB0", sys_root) is None
    assert usb_vendor("ttyACM9", sys_root) is None


def test_candidates_skip_gps_imu_and_prefer_arduino(tmp_path):
    sys_root, dev_root = str(tmp_path / "sys"), str(tmp_path / "dev")
    os.makedirs(dev_root)
    make_dev(dev_root, "ttyACM0", "ttyACM1", "ttyUSB0", "ttyUSB1")
    make_tty(sys_root, "ttyACM0", "1546")  # u-blox GPS
    make_tty(sys_root, "ttyACM1", "2341")  # 아두이노
    make_tty(sys_root, "ttyUSB0", "10c4")  # IMU
    make_tty(sys_root, "ttyUSB1", "1a86")  # CH340 호환 아두이노
    os.symlink("ttyACM0", os.path.join(dev_root, "gps"))
    os.symlink("ttyUSB0", os.path.join(dev_root, "imu"))
    ports = [os.path.basename(p) for p in candidate_ports(dev_root, sys_root)]
    assert ports == ["ttyACM1", "ttyUSB1"]


def test_unknown_ports_come_last(tmp_path):
    sys_root, dev_root = str(tmp_path / "sys"), str(tmp_path / "dev")
    os.makedirs(dev_root)
    make_dev(dev_root, "ttyACM0", "ttyUSB0")
    make_tty(sys_root, "ttyACM0", "0403")
    make_tty(sys_root, "ttyUSB0", "2a03")
    assert [os.path.basename(p) for p in candidate_ports(dev_root, sys_root)] == ["ttyUSB0", "ttyACM0"]
