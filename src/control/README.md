# src/control

`control` 팀의 ROS 2 패키지를 이 폴더 아래에 둡니다.

새 패키지 만들기 (`./mad new` 가 노드·런치·설정·테스트를 만들어 준다):

```bash
./mad new control control_pursuit      # 패키지 이름은 control_기능
./mad test control_pursuit
```

고칠 곳과 노드를 추가하는 방법, C++ 패키지는 루트 [README](../../README.md) 3장 "새 패키지 만들기" 를 본다.

## control_driver: 1/5 스케일카 제어

`/control/cmd` (`ackermann_msgs/AckermannDriveStamped`, 속도 m/s · 조향각 rad 왼쪽 +) 를 받아
아두이노 우노(`firmware/arduino/scale5_controller`)로 ESC·조향 서보 펄스를 보낸다.

| 파일 | 내용 |
|---|---|
| `control_driver/vehicle_model.py` | 속도·조향 → 펄스 변환, 속도·가속 제한 (ROS 없음) |
| `control_driver/protocol.py` | 보드 시리얼 규약 (스케치와 짝) |
| `control_driver/ports.py` | 아두이노 포트 자동 탐색 (`/dev/gps`, `/dev/imu` 는 뺀다) |
| `control_driver/control_node.py` | ROS 노드. `/system/status` 에 상태 발행 |
| `config/scale5.yaml` | 1/5 카 설정값 (실측 전 시작값) |

배선 (가정): 우노 D9 → ESC 신호, D10 → 조향 서보 신호, GND 공통. 서보 전원은 ESC BEC 나 별도 전원.

### 실행과 시험 (바퀴를 띄우고 시작)

```bash
./mad build control_driver
ros2 launch control_driver control.launch.py                     # 포트 자동 탐색
ros2 launch control_driver control.launch.py port:=/dev/ttyACM0  # 포트 고정
```

다른 터미널에서 0.5 m/s, 왼쪽 0.1 rad 명령 (10Hz 로 계속 보내야 한다. 멈추면 0.3 초 뒤 정지):

```bash
ros2 topic pub -r 10 /control/cmd ackermann_msgs/msg/AckermannDriveStamped "{drive: {speed: 0.5, steering_angle: 0.1}}"
```

상태 확인: `ros2 topic echo /system/status` (team: control).

통합 런치에도 들어 있다: `./mad run` (전체), `./mad run system only:=control` (제어만).
rosbag 재생(`use_sim_time:=true`) 때는 통합 런치가 제어를 띄우지 않는다. 제어 설정이 없는 차량(`vehicle:=xe26`)이면 제어만 건너뛴다.

### 안전 장치

- 명령이 `cmd_timeout_sec`(0.3 s) 넘게 없으면 노드가 구동을 중립으로 보낸다.
- 노드나 USB 가 끊기면 보드가 300 ms 뒤 스스로 중립으로 세운다 (보드 워치독). 켜질 때도 중립.
- 속도 상한 `max_speed_mps`, 가속 제한 `max_accel_mps2`, 후진은 `allow_reverse: true` 일 때만.
- 소프트웨어 정지는 비상정지를 대신하지 않는다. 차량에 전원 차단 스위치를 따로 둔다.

### 보정 순서

`config/scale5.yaml` 의 주석 순서대로 조향 중심 → 조향 범위·최대각 → ESC 불감대 → 속도 기울기를 실측한다.
값을 바꾼 뒤 `./mad build control_driver` 로 다시 설치한다 (설정 파일은 install 폴더로 복사된다).
스케치를 바꾸면 `protocol.py` 와 `PROTOCOL_VERSION` 을 같이 올린다 (`test/test_protocol.py` 가 맞는지 본다).
