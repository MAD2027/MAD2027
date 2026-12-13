#!/usr/bin/env bash
# Jetson AGX Orin(JetPack 6, Ubuntu 22.04)에 차량 실행 환경을 직접 설치한다. 컨테이너를 쓰지 않는다.
# 다시 실행해도 결과가 같다 (이미 된 단계는 건너뛰거나 그대로 덮어쓴다).
#
#   ./orin/setup_orin.sh
#
# 설치하는 것: ROS 2 Humble(ros-base) + mcap 녹화, colcon·rosdep, 저장소 package.xml 의 의존성(센서 드라이버 포함),
#             requirements.txt, arduino-cli, 장치 접근 권한, ~/.bashrc 설정
# 센서 드라이버는 이 스크립트에 따로 적지 않는다. 각 팀 패키지의 package.xml 에 <exec_depend> 로 적으면
# 아래 rosdep 단계가 노트북 이미지와 똑같이 설치한다.
#   [확인 필요] Ouster 라이다: ros-humble-ouster-ros 의 arm64 패키지 여부
#   [확인 필요] See3CAM 카메라: UVC 장치로 v4l2 드라이버(ros-humble-v4l2-camera 등) 사용 가능 여부
#   [확인 필요] SMC-2000 GPS: 출력 형식(NMEA 직렬 등)과 드라이버
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")/.."

# 내 계정으로 실행한다 (필요한 곳에서만 sudo 를 쓴다). sudo 로 실행하면 ~/.bashrc 와 권한이 root 에게 적용된다
if [ "$(id -u)" = 0 ] && [ -n "${SUDO_USER:-}" ]; then
  echo "❌ sudo 없이 실행하세요: ./orin/setup_orin.sh (비밀번호는 필요할 때 묻습니다)" >&2
  exit 1
fi
SUDO=sudo
[ "$(id -u)" = 0 ] && SUDO=
ARDUINO_CLI_VERSION=1.1.1

step() { echo; echo "▶ $*"; }

# ── 0. 확인 ─────────────────────────────────────────────
# shellcheck disable=SC1091
. /etc/os-release
if [ "${VERSION_CODENAME:-}" != jammy ]; then
  echo "❌ Ubuntu 22.04(jammy) 가 필요합니다. 지금: ${PRETTY_NAME:-알 수 없음}. JetPack 6 계열을 설치하세요." >&2
  exit 1
fi
if [ -f /etc/nv_tegra_release ]; then
  echo "Jetson: $(head -1 /etc/nv_tegra_release)"
else
  echo "⚠️  Jetson 이 아닌 장치입니다 ($(uname -m)). 시험용으로만 계속합니다." >&2
fi

# ── 1. ROS 2 Humble ─────────────────────────────────────
step "1/6 ROS 2 Humble"
if [ ! -f /etc/apt/sources.list.d/ros2.list ] && ! dpkg -s ros2-apt-source >/dev/null 2>&1; then
  # ROS 공식 저장소 등록 (ros2-apt-source 패키지, ROS 2 공식 설치 문서 방식)
  $SUDO apt-get update
  $SUDO apt-get install -y curl software-properties-common
  $SUDO add-apt-repository -y universe
  ver=$(curl -fsSL https://api.github.com/repos/ros-infrastructure/ros-apt-source/releases/latest | grep -F '"tag_name"' | cut -d'"' -f4)
  curl -fsSL -o /tmp/ros2-apt-source.deb \
    "https://github.com/ros-infrastructure/ros-apt-source/releases/download/${ver}/ros2-apt-source_${ver}.jammy_all.deb"
  $SUDO apt-get install -y /tmp/ros2-apt-source.deb
  rm -f /tmp/ros2-apt-source.deb
fi
$SUDO apt-get update
$SUDO apt-get install -y --no-install-recommends \
  ros-humble-ros-base ros-humble-rosbag2-storage-mcap \
  python3-colcon-common-extensions python3-rosdep python3-pip python3-pytest \
  git curl usbutils

# ── 2. 저장소 패키지의 의존성 (package.xml) ─────────────
step "2/6 package.xml 의존성 (rosdep)"
[ -f /etc/ros/rosdep/sources.list.d/20-default.list ] || $SUDO rosdep init
rosdep update --rosdistro humble
rosdep install --from-paths src --ignore-src -y --rosdistro humble

# ── 3. pip 패키지 (노트북 이미지와 같은 파일) ───────────
step "3/6 requirements.txt"
python3 -m pip install --user -r requirements.txt

# ── 4. 아두이노 ─────────────────────────────────────────
step "4/6 arduino-cli $ARDUINO_CLI_VERSION"
if ! arduino-cli version 2>/dev/null | grep -qF "$ARDUINO_CLI_VERSION"; then
  curl -fsSL "https://raw.githubusercontent.com/arduino/arduino-cli/v${ARDUINO_CLI_VERSION}/install.sh" \
    | $SUDO env BINDIR=/usr/local/bin sh -s "$ARDUINO_CLI_VERSION"
fi
arduino-cli core update-index
arduino-cli core install arduino:avr@1.8.6

# ── 5. 장치 접근 권한 (센서, 아두이노 USB) ──────────────
step "5/6 장치 권한 (dialout, video, plugdev)"
user=$(id -un)
for g in dialout video plugdev; do
  getent group "$g" >/dev/null && $SUDO usermod -aG "$g" "$user"
done

# ── 6. ~/.bashrc ────────────────────────────────────────
step "6/6 ~/.bashrc"
add_line() { grep -qxF "$1" ~/.bashrc 2>/dev/null || echo "$1" >> ~/.bashrc; }
add_line 'source /opt/ros/humble/setup.bash'
add_line "[ -f $PWD/install/setup.bash ] && source $PWD/install/setup.bash"
# 차량은 0번 (README 의 ROS_DOMAIN_ID 표). 이미 다른 값을 적어 두었으면 그대로 둔다
grep -q '^export ROS_DOMAIN_ID=' ~/.bashrc 2>/dev/null || echo 'export ROS_DOMAIN_ID=0' >> ~/.bashrc

echo
echo "✅ 설치 완료. 새 터미널을 열고(또는 로그아웃 후 로그인, 장치 권한 적용) 저장소 폴더에서:"
echo "   ./mad build"
echo "   ./mad run"
