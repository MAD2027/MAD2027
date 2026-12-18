"""아두이노 시리얼 포트 후보 찾기 (ROS 의존성 없음). 포트를 열지는 않는다.

GPS(/dev/gps)·IMU(/dev/imu) 가 가리키는 실제 포트는 빼고, 아두이노 USB 제조사 번호
(정품 2341, CH340 호환 1a86, 2a03) 포트를 먼저, 나머지 ttyACM/ttyUSB 를 뒤에 둔다.
"""

from __future__ import annotations

import glob
import os

ARDUINO_VIDS = {"2341", "1a86", "2a03"}


def usb_vendor(tty_name: str, sys_root: str = "/sys") -> str | None:
    """ttyACM0 → USB VID (소문자). sysfs 에서 USB 장치 폴더까지 올라가며 찾는다."""
    root = os.path.realpath(sys_root)
    path = os.path.realpath(os.path.join(sys_root, "class", "tty", tty_name, "device"))
    while path.startswith(root) and path != root:
        vid = os.path.join(path, "idVendor")
        if os.path.isfile(vid):
            with open(vid, encoding="ascii") as f:
                return f.read().strip().lower()
        path = os.path.dirname(path)
    return None


def candidate_ports(dev_root: str = "/dev", sys_root: str = "/sys") -> list[str]:
    exclude = {os.path.realpath(os.path.join(dev_root, n)) for n in ("gps", "imu") if os.path.exists(os.path.join(dev_root, n))}
    ports = sorted(glob.glob(os.path.join(dev_root, "ttyACM*")) + glob.glob(os.path.join(dev_root, "ttyUSB*")))
    ports = [p for p in ports if os.path.realpath(p) not in exclude]
    arduino = [p for p in ports if usb_vendor(os.path.basename(p), sys_root) in ARDUINO_VIDS]
    return arduino + [p for p in ports if p not in arduino]
