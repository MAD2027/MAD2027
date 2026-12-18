#!/usr/bin/env bash
# 센서 장치 설정을 이 컴퓨터(Orin 또는 우분투 노트북)에 설치한다. ./mad devices 가 부른다.
#   1) udev 규칙: /dev/gps, /dev/imu, /dev/camera 고정 이름
#   2) sysctl: 카메라 원본 영상용 DDS 수신 버퍼
#   3) 장치 권한 그룹: dialout(시리얼), video(카메라), plugdev
#   4) (--lidar-iface 를 주면) 라이다 유선 LAN 고정 IP
# 다시 실행해도 결과가 같다.
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"

LIDAR_IFACE=""
LIDAR_PC_IP=192.168.6.100/24   # 2026 라이다 백서: 센서 192.168.6.11, PC 192.168.6.100/24
while [ $# -gt 0 ]; do
  case "$1" in
    --lidar-iface) LIDAR_IFACE=${2:?--lidar-iface 뒤에 유선 LAN 이름(예: eno1)을 적으세요}; shift 2 ;;
    --lidar-pc-ip) LIDAR_PC_IP=${2:?}; shift 2 ;;
    *) echo "❌ 알 수 없는 인자: $1" >&2; exit 1 ;;
  esac
done

SUDO=sudo
[ "$(id -u)" = 0 ] && SUDO=

echo "▶ 1/4 udev 규칙 → /etc/udev/rules.d/99-mad-sensors.rules"
$SUDO install -m 644 99-mad-sensors.rules /etc/udev/rules.d/99-mad-sensors.rules
if command -v udevadm >/dev/null; then
  $SUDO udevadm control --reload-rules && $SUDO udevadm trigger
else
  echo "⚠️  udevadm 이 없습니다 (WSL 등). 고정 이름이 만들어지지 않을 수 있습니다." >&2
fi

echo "▶ 2/4 DDS 수신 버퍼 → /etc/sysctl.d/60-mad-dds.conf"
$SUDO install -m 644 60-mad-dds.conf /etc/sysctl.d/60-mad-dds.conf
$SUDO sysctl -q -p /etc/sysctl.d/60-mad-dds.conf

echo "▶ 3/4 장치 권한 그룹 (dialout, video, plugdev)"
user=${SUDO_USER:-$(id -un)}
for g in dialout video plugdev; do
  getent group "$g" >/dev/null && $SUDO usermod -aG "$g" "$user"
done

echo "▶ 4/4 라이다 유선 LAN"
if [ -z "$LIDAR_IFACE" ]; then
  echo "   건너뜀. 라이다(Ouster)를 연결할 컴퓨터면: ./mad devices --lidar-iface <유선LAN이름>  (이름은 ip -br link 로 확인)"
elif ! command -v nmcli >/dev/null; then
  echo "⚠️  nmcli 가 없어 고정 IP 를 설정하지 못했습니다. $LIDAR_IFACE 에 $LIDAR_PC_IP 를 직접 설정하세요." >&2
else
  # 인터넷 경로(gateway)는 주지 않는다: 라이다 전용 LAN
  if nmcli -t -f NAME connection show | grep -qx mad-lidar; then
    $SUDO nmcli connection modify mad-lidar connection.interface-name "$LIDAR_IFACE" \
      ipv4.method manual ipv4.addresses "$LIDAR_PC_IP" ipv6.method ignore
  else
    $SUDO nmcli connection add type ethernet con-name mad-lidar ifname "$LIDAR_IFACE" \
      ipv4.method manual ipv4.addresses "$LIDAR_PC_IP" ipv6.method ignore
  fi
  $SUDO nmcli connection up mad-lidar || echo "⚠️  지금은 연결을 올리지 못했습니다 (케이블 확인). 꽂으면 자동으로 올라갑니다." >&2
fi

echo
echo "✅ 장치 설정 완료. 그룹 권한은 로그아웃 후 다시 로그인해야 적용됩니다."
echo "   센서를 모두 꽂은 뒤 ./mad check 로 확인하세요."
