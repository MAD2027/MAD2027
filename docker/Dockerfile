# 노트북(x86)용 MAD 개발 이미지.
# GitHub 이 이 파일로 이미지를 만들어 ghcr.io/mad2027/mad-dev:humble 에 올리고,
# 팀원은 ./mad dev 로 그 이미지를 받아 쓴다 (모두 같은 환경).
# Orin 은 이 이미지를 쓰지 않고 orin/setup_orin.sh 로 직접 설치한다.
FROM ros:humble-ros-base-jammy

ENV DEBIAN_FRONTEND=noninteractive \
    ROS_DISTRO=humble

# ROS 데스크톱(rviz2, rqt), 녹화(mcap), 빌드·테스트 도구, ./mad check 용 ping·v4l2-ctl
RUN apt-get update && apt-get install -y --no-install-recommends \
        ros-humble-desktop \
        ros-humble-rosbag2-storage-mcap \
        python3-pip python3-pytest python3-colcon-common-extensions python3-rosdep \
        sudo git curl ca-certificates usbutils \
        iputils-ping v4l-utils \
    && rm -rf /var/lib/apt/lists/*

# 아두이노 컴파일 도구 (버전 고정)
ARG ARDUINO_CLI_VERSION=1.1.1
RUN curl -fsSL https://raw.githubusercontent.com/arduino/arduino-cli/v${ARDUINO_CLI_VERSION}/install.sh \
        | BINDIR=/usr/local/bin sh -s ${ARDUINO_CLI_VERSION}

# pip 패키지 (Orin 과 같은 파일을 쓴다)
COPY requirements.txt /tmp/requirements.txt
RUN pip3 install --no-cache-dir -r /tmp/requirements.txt

# 모든 ROS 패키지의 의존성(package.xml)을 미리 설치한다.
# .dockerignore 가 src/ 에서 package.xml 만 넘겨 주므로 코드만 바뀌면 이 단계는 다시 하지 않는다.
COPY src/ /tmp/deps/src/
RUN apt-get update \
    && (rosdep init 2>/dev/null || true) \
    && rosdep update --rosdistro humble \
    && rosdep install --from-paths /tmp/deps/src --ignore-src -y --rosdistro humble \
    && rm -rf /var/lib/apt/lists/* /tmp/deps

# 일반 사용자(uid 1000)로 작업한다 → 호스트와 파일 권한이 같다
RUN useradd -m -s /bin/bash -u 1000 ubuntu \
    && echo "ubuntu ALL=(ALL) NOPASSWD:ALL" > /etc/sudoers.d/ubuntu \
    && usermod -aG dialout,video,plugdev ubuntu \
    && printf '%s\n' \
        'source /opt/ros/humble/setup.bash' \
        '[ -f /ws/install/setup.bash ] && source /ws/install/setup.bash' \
        >> /etc/bash.bashrc
USER ubuntu
RUN rosdep update --rosdistro humble \
    && arduino-cli core update-index \
    && arduino-cli core install arduino:avr@1.8.6

WORKDIR /ws
