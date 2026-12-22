"""런치 전 하드웨어 점검 (./mad check). ROS 없이 표준 라이브러리만 쓴다.

장치를 모두 꽂은 뒤, 런치를 띄우기 전에 실행한다. 런치가 포트를 잡고 있으면 GPS·IMU 를 읽을 수 없다.
판정: OK(정상) / WARN(없거나 확인 필요, 계속 가능) / FAIL(꽂혀 있는데 이상). FAIL 이 하나라도 있으면 종료 코드 1.
기준값의 출처는 2026 GPS·제어·카메라·라이다 백서.

  python3 hwcheck.py                     # 전체 점검
  python3 hwcheck.py --quick             # 포트를 열지 않음 (GPS Fix 상태·IMU 데이터는 확인 안 함)
  python3 hwcheck.py --require gps,imu   # 이 장치가 없으면 FAIL
"""

from __future__ import annotations

import argparse
import glob
import os
import shutil
import subprocess
import sys
import time
from dataclasses import dataclass

OK, WARN, FAIL = "OK", "WARN", "FAIL"
MARK = {OK: "✅", WARN: "⚠️ ", FAIL: "❌"}

# GGA Fix 상태 (2026 GPS 백서 표 4-1). 주행은 4(RTK Fixed)에서만 한다
FIX_LABEL = {0: "측위 불가", 1: "단독측위(SPS)", 2: "DGPS/SBAS", 4: "RTK Fixed", 5: "RTK Float", 6: "추측항법"}
# 아두이노 USB 제조사 번호: 정품, CH340 호환, 2a03 (2026 제어 백서 2.3.2)
ARDUINO_VIDS = {"2341", "1a86", "2a03"}
GPS_VID, IMU_VID_PID = "1546", ("10c4", "ea60")
MIN_RMEM = 10 * 1024 * 1024  # 카메라 원본 영상 수신에 필요한 커널 UDP 수신 버퍼 (10 MB)
CAMERA_FORMATS = ("UYVY", "YUYV", "MJPG")  # 1920x1080 에서 쓸 수 있는 형식 우선순위


@dataclass
class Result:
    name: str
    level: str
    message: str


# ── NMEA GGA ─────────────────────────────────────────────


def nmea_checksum_ok(line: str) -> bool:
    """$...*HH 의 체크섬 확인. 체크섬이 없으면 False."""
    line = line.strip()
    if not line.startswith("$") or "*" not in line:
        return False
    body, _, given = line[1:].rpartition("*")
    calc = 0
    for ch in body:
        calc ^= ord(ch)
    try:
        return calc == int(given[:2], 16)
    except ValueError:
        return False


def parse_gga(line: str) -> tuple[int, int, float | None] | None:
    """GGA 문장 → (Fix 상태, 위성 수, HDOP). GGA 가 아니거나 깨졌으면 None.

    $GNGGA,시각,위도,N,경도,E,Fix상태,위성수,HDOP,고도,M,... (문장 이름부터 7·8·9번째 칸)
    """
    line = line.strip()
    if not nmea_checksum_ok(line):
        return None
    fields = line[1:].split("*")[0].split(",")
    if len(fields) < 9 or not fields[0].endswith("GGA"):
        return None
    try:
        quality = int(fields[6] or 0)
        sats = int(fields[7] or 0)
    except ValueError:
        return None
    try:
        hdop = float(fields[8]) if fields[8] else None
    except ValueError:
        hdop = None
    return quality, sats, hdop


def judge_gps(lines: list[str]) -> Result:
    """읽은 NMEA 줄로 GPS 판정. 가장 좋았던 Fix 상태를 본다 (check 와 같은 방식)."""
    ggas = [g for g in (parse_gga(x) for x in lines) if g is not None]
    nmea = sum(1 for x in lines if x.strip().startswith("$"))
    if not ggas:
        if nmea:
            return Result("GPS", FAIL, f"NMEA {nmea}문장, GGA 없음 (수신기 출력 설정 확인)")
        return Result("GPS", FAIL, "NMEA 문장이 들어오지 않음 (케이블·포트·다른 프로그램이 포트 사용 중인지 확인)")
    # 4(RTK Fixed) 를 가장 좋게, 그다음 5 > 2 > 1 > 6 > 0
    rank = {4: 5, 5: 4, 2: 3, 1: 2, 6: 1}
    quality, sats, hdop = max(ggas, key=lambda g: (rank.get(g[0], 0), g[1]))
    label = FIX_LABEL.get(quality, f"Fix {quality}")
    detail = f"{label} | 위성 {sats}개 | HDOP {hdop if hdop is not None else '-'} | NMEA {nmea}문장"
    if quality == 4:
        return Result("GPS", OK, detail)
    if quality == 0:
        return Result("GPS", WARN, f"{detail} — 하늘이 트인 곳인지, 안테나 연결 확인")
    hint = "보정 확정 대기" if quality == 5 else "RTK 보정 미수신: 보정용 전원(USB-C 는 보조배터리)·USIM 데이터 확인"
    return Result("GPS", WARN, f"{detail} — {hint}. 주행은 RTK Fixed 에서만")


def read_serial_lines(path: str, seconds: float, baud: int = 115200) -> list[str]:
    """시리얼 포트를 raw 로 열어 seconds 동안 줄을 읽는다 (pyserial 없이 termios)."""
    import termios
    import tty

    fd = os.open(path, os.O_RDONLY | os.O_NOCTTY | os.O_NONBLOCK)
    try:
        tty.setraw(fd)
        attrs = termios.tcgetattr(fd)
        speed = getattr(termios, f"B{baud}")
        attrs[4] = attrs[5] = speed
        termios.tcsetattr(fd, termios.TCSANOW, attrs)
        termios.tcflush(fd, termios.TCIFLUSH)
        buf = b""
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            try:
                chunk = os.read(fd, 4096)
            except BlockingIOError:
                chunk = b""
            if chunk:
                buf += chunk
            else:
                time.sleep(0.02)
        return buf.decode("ascii", errors="replace").splitlines()
    finally:
        os.close(fd)


# ── USB 장치 목록 (sysfs) ────────────────────────────────


def usb_ids(tty_name: str, sys_root: str = "/sys") -> tuple[str, str] | None:
    """ttyACM0 → (VID, PID) 소문자. sysfs 에서 USB 장치 폴더까지 올라가며 찾는다."""
    path = os.path.realpath(os.path.join(sys_root, "class", "tty", tty_name, "device"))
    while path.startswith(os.path.realpath(sys_root)) and path != "/":
        vid, pid = os.path.join(path, "idVendor"), os.path.join(path, "idProduct")
        if os.path.isfile(vid) and os.path.isfile(pid):
            with open(vid, encoding="ascii") as fv, open(pid, encoding="ascii") as fp:
                return fv.read().strip().lower(), fp.read().strip().lower()
        path = os.path.dirname(path)
    return None


def find_arduinos(dev_root: str = "/dev", sys_root: str = "/sys", exclude: set[str] | None = None) -> list[str]:
    """아두이노로 보이는 시리얼 포트 (GPS·IMU 실제 경로는 제외). 포트를 열지 않는다 (열면 보드가 리셋된다)."""
    exclude = exclude or set()
    found = []
    for path in sorted(glob.glob(os.path.join(dev_root, "ttyACM*")) + glob.glob(os.path.join(dev_root, "ttyUSB*"))):
        if os.path.realpath(path) in exclude:
            continue
        ids = usb_ids(os.path.basename(path), sys_root)
        if ids and ids[0] in ARDUINO_VIDS:
            found.append(path)
    return found


# ── 개별 점검 ────────────────────────────────────────────


def judge_rmem(value: int) -> Result:
    mb = value / 1024 / 1024
    if value >= MIN_RMEM:
        return Result("수신 버퍼", OK, f"net.core.rmem_max {mb:.0f} MB")
    return Result("수신 버퍼", WARN, f"net.core.rmem_max {mb:.1f} MB < 10 MB — 카메라 원본 영상 유실. ./mad devices 실행")


def judge_camera_formats(v4l2_output: str) -> Result:
    """v4l2-ctl --list-formats-ext 출력에서 1920x1080 을 낼 수 있는 형식을 찾는다."""
    fmt, ok = None, []
    for line in v4l2_output.splitlines():
        line = line.strip()
        if line.startswith("[") and "'" in line:
            fmt = line.split("'")[1]
        elif "1920x1080" in line and fmt and fmt not in ok:
            ok.append(fmt)
    usable = [f for f in CAMERA_FORMATS if f in ok]
    if usable:
        return Result("카메라", OK, f"/dev/camera 1920x1080 형식 {', '.join(usable)} (우선 {usable[0]})")
    return Result("카메라", WARN, f"/dev/camera 에서 1920x1080 {'/'.join(CAMERA_FORMATS)} 형식을 찾지 못함")


def check_links(dev_root: str = "/dev") -> list[Result]:
    out = []
    for name in ("gps", "imu", "camera"):
        path = os.path.join(dev_root, name)
        if os.path.exists(path):
            out.append(Result(f"/dev/{name}", OK, f"→ {os.path.realpath(path)}"))
        else:
            out.append(Result(f"/dev/{name}", WARN, "없음 (장치 미연결이거나 ./mad devices 미실행)"))
    return out


def check_gps(quick: bool, seconds: float) -> Result:
    if not os.path.exists("/dev/gps"):
        return Result("GPS", WARN, "/dev/gps 없음")
    if quick:
        return Result("GPS", OK, "/dev/gps 있음 (--quick: Fix 상태 확인 안 함)")
    try:
        return judge_gps(read_serial_lines("/dev/gps", seconds))
    except OSError as e:
        return Result("GPS", FAIL, f"/dev/gps 를 열 수 없음: {e} (권한: dialout 그룹, 다른 프로그램이 사용 중인지)")


def check_imu(quick: bool, seconds: float = 1.5) -> Result:
    if not os.path.exists("/dev/imu"):
        return Result("IMU", WARN, "/dev/imu 없음")
    if quick:
        return Result("IMU", OK, "/dev/imu 있음 (--quick: 데이터 확인 안 함)")
    try:
        lines = read_serial_lines("/dev/imu", seconds)
    except OSError as e:
        return Result("IMU", FAIL, f"/dev/imu 를 열 수 없음: {e}")
    if any(x.strip() for x in lines):
        return Result("IMU", OK, f"데이터 {len(lines)}줄 수신")
    return Result("IMU", FAIL, f"{seconds}초 동안 데이터 없음")


def check_camera() -> Result:
    if not os.path.exists("/dev/camera"):
        return Result("카메라", WARN, "/dev/camera 없음 (See3CAM_CU31 미연결, 다른 카메라는 ls /dev/video* 확인)")
    if not shutil.which("v4l2-ctl"):
        return Result("카메라", OK, "/dev/camera 있음 (v4l2-ctl 없음: 형식 확인 안 함)")
    proc = subprocess.run(
        ["v4l2-ctl", "-d", "/dev/camera", "--list-formats-ext"], capture_output=True, text=True, timeout=5, check=False
    )
    return judge_camera_formats(proc.stdout)


def check_lidar(ip: str) -> Result:
    if not shutil.which("ping"):
        return Result("라이다", WARN, "ping 명령이 없어 확인하지 못함")
    proc = subprocess.run(["ping", "-c", "1", "-W", "1", ip], capture_output=True, text=True, check=False)
    if proc.returncode == 0:
        return Result("라이다", OK, f"{ip} 응답")
    return Result("라이다", WARN, f"{ip} 응답 없음 (전원·LAN 케이블, PC 유선 LAN 192.168.6.100/24 확인)")


def check_arduino() -> Result:
    exclude = {os.path.realpath(p) for p in ("/dev/gps", "/dev/imu") if os.path.exists(p)}
    boards = find_arduinos(exclude=exclude)
    if boards:
        return Result("아두이노", OK, f"후보 포트 {', '.join(boards)} (포트는 열지 않음)")
    return Result("아두이노", WARN, "아두이노 USB 장치 없음")


def check_rmem(path: str = "/proc/sys/net/core/rmem_max") -> Result:
    try:
        with open(path, encoding="ascii") as f:
            return judge_rmem(int(f.read().strip()))
    except (OSError, ValueError) as e:
        return Result("수신 버퍼", WARN, f"확인 실패: {e}")


# ── 실행 ─────────────────────────────────────────────────


def pad(text: str, width: int) -> str:
    """한글(화면 폭 2칸)을 고려해 오른쪽을 공백으로 채운다."""
    shown = sum(2 if ord(ch) >= 0x1100 else 1 for ch in text)
    return text + " " * max(0, width - shown)

# --require 이름 → 결과 이름
REQUIRE_NAMES = {"gps": "GPS", "imu": "IMU", "camera": "카메라", "lidar": "라이다", "arduino": "아두이노"}


def apply_require(results: list[Result], require: set[str]) -> list[Result]:
    """--require 로 지정한 장치의 WARN 을 FAIL 로 올린다."""
    names = {REQUIRE_NAMES[r] for r in require}
    return [Result(r.name, FAIL, r.message) if r.name in names and r.level == WARN else r for r in results]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="런치 전 하드웨어 점검")
    parser.add_argument("--quick", action="store_true", help="포트를 열지 않는다 (GPS·IMU 데이터 확인 생략)")
    parser.add_argument("--require", default="", help=f"없으면 실패로 볼 장치 (쉼표 구분: {','.join(REQUIRE_NAMES)})")
    parser.add_argument("--gps-seconds", type=float, default=4.0, help="GPS GGA 를 읽는 시간 [s]")
    parser.add_argument("--lidar-ip", default="192.168.6.11", help="라이다 IP")
    args = parser.parse_args(argv)
    require = {x.strip() for x in args.require.split(",") if x.strip()}
    unknown = require - set(REQUIRE_NAMES)
    if unknown:
        parser.error(f"--require 에 모르는 장치: {', '.join(sorted(unknown))}")

    results = check_links()
    results.append(check_gps(args.quick, args.gps_seconds))
    results.append(check_imu(args.quick))
    results.append(check_camera())
    results.append(check_lidar(args.lidar_ip))
    results.append(check_arduino())
    results.append(check_rmem())
    results = apply_require(results, require)

    for r in results:
        print(f"{MARK[r.level]} {pad(r.name, 12)} {r.message}")
    fails = [r.name for r in results if r.level == FAIL]
    print()
    if fails:
        print(f"❌ 점검 실패: {', '.join(fails)}. 고친 뒤 다시 ./mad check")
        print("   센서 없이 개발하는 중이면 이 점검은 필요 없습니다. fake:=true 로 실행하세요 (docs/INTEGRATION.md).")
        return 1
    if not any(r.level == OK and r.name in REQUIRE_NAMES.values() for r in results):
        print("⚠️  연결된 센서가 하나도 없습니다. 센서 없이 개발하려면 fake:=true 로 실행하세요 (docs/INTEGRATION.md).")
        return 0
    print("✅ 점검 끝. 런치를 띄워도 됩니다 (⚠️ 항목은 이번 시험에 필요한 장치인지 확인).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
