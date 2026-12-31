# src/control

`control` 팀의 ROS 2 패키지를 이 폴더 아래에 둡니다.

새 패키지 만들기 (`./mad new` 가 노드·런치·설정·테스트를 만들어 준다):

```bash
./mad new control control_pursuit      # 패키지 이름은 control_기능
./mad test control_pursuit
```

`❌ 이미 있는 패키지입니다` 가 나오면 `control_pursuit` 이 벌써 있는 것이므로 `./mad new` 줄을 건너뛰고 `./mad test` 부터 합니다. 다른 패키지를 새로 만들 때는 다른 이름(예: `control_pid`)을 씁니다.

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
| `control_driver/missing_config.py` | `vehicle:=` 의 설정 파일이 없을 때 대신 떠서 `/system/status` 에 "제어 없음"(WARN) 발행 |
| `config/scale5.yaml` | 1/5 카 설정값 (실측 전 시작값) |

배선 (가정): 우노 D9 → ESC 신호, D10 → 조향 서보 신호, GND 공통. 서보 전원은 ESC BEC 나 별도 전원.

### 실행과 시험 (바퀴를 띄우고 시작)

```bash
./mad build control_driver
source install/setup.bash                                        # 저장소 폴더에서. 처음 빌드한 터미널에서 한 번
ros2 launch control_driver control.launch.py                     # 포트 자동 탐색
ros2 launch control_driver control.launch.py port:=/dev/ttyACM0  # 포트 고정
```

다른 터미널에서 0.5 m/s, 왼쪽 0.1 rad 명령 (10Hz 로 계속 보내야 한다. 멈추면 0.3 초 뒤 정지):

```bash
ros2 topic pub -r 10 /control/cmd ackermann_msgs/msg/AckermannDriveStamped "{drive: {speed: 0.5, steering_angle: 0.1}}"
```

상태 확인: `ros2 topic echo /system/status` (team: control).

통합 런치에도 들어 있다: `./mad run` (전체), `./mad run system only:=control` (제어만).
rosbag 재생(`use_sim_time:=true`) 때는 통합 런치가 제어를 띄우지 않는다 (`only:=control_driver` 처럼 패키지 이름으로 직접 고르면 띄운다). 제어 설정이 없는 차량(`vehicle:=xe26`)이면 제어만 건너뛴다.

### 안전 장치

- 명령이 `cmd_timeout_sec`(0.3 s) 넘게 없으면 노드가 구동을 중립으로 보낸다.
- `use_sim_time:=true` 인데 `/clock` 이 없거나, `cmd_timeout_sec` 넘게 멈추거나, 실제 시간의 1/4 보다 느리면 명령이 와도 중립을 보낸다 (`--clock` 없는 재생, 한 걸음씩 넘기기 포함). 제대로 가면 0 부터 가속한다. 녹화를 되풀이하면 처음으로 돌아갈 때마다 잠깐 선다. **보통 속도로 재생하면 녹화된 `/control/cmd` 대로 구동한다**: `--remap` 을 붙인다 (docs/INTEGRATION.md 3단계).
- 노드나 USB 가 끊기면 보드가 300 ms 뒤 스스로 중립으로 세운다 (보드 워치독). 켜질 때도 중립.
- 보드가 명령대로 움직이는 중임이 확인될 때만 가속한다. USB 미연결, 보드 워치독 동작(비상정지 포함), 상태 줄이 0.5 초 넘게 없음 중 하나면
  중립을 보내고, 풀리면 명령이 계속 오고 있어도 0 부터 `max_accel_mps2` 로 가속한다. **풀리면 스스로 다시 출발한다**: 세워 두려면 속도 0 을 보낸다.
- 연결 확인 중에 USB 가 빠져도 노드를 다시 띄울 필요가 없다. 2 초마다 다시 찾는다.
- `ros2 param set` 은 검증해서 바로 적용하거나 이유와 함께 거부한다 (아래 "실행 중 값 바꾸기").
- 속도 상한 `max_speed_mps`, 가속 제한 `max_accel_mps2`, 후진은 `allow_reverse: true` 일 때만.
- 소프트웨어 정지는 비상정지를 대신하지 않는다. 차량에 전원 차단 스위치를 따로 둔다.

### 실행 중 값 바꾸기 (`ros2 param set /control_node <이름> <값>`)

차를 멈춘 상태에서 바꾼다 (`docs/DATA_RULES.md` 2장). 노드를 다시 시작하면 설정 파일 값으로 돌아간다.

| 파라미터 | 멈춘 상태 | 주행 중 |
|---|---|---|
| 안전 한계: `max_speed_mps`, `max_accel_mps2`, `cmd_timeout_sec`, `drive_forward_max_us`, `drive_reverse_max_us`, `allow_reverse` | 시작 값 이하로만 | 낮추기만 |
| 보정값: `steer_*`, `max_steer_rad`, `drive_us_per_mps`, `drive_deadband_us`, `drive_invert` | 적용 | 거부 |
| `port`, `baud`, `cmd_topic`, `send_rate_hz`, `drive_neutral_us` | 거부 (다시 시작) | 거부 (다시 시작) |

"주행 중" 은 노드가 0 이 아닌 속도를 내보내는 동안이다 (실제 바퀴 속도는 재지 않는다).
안전 한계를 시작 값보다 늘리려면 설정 파일을 고치고 노드를 다시 시작한다. 범위를 벗어난 값(음수, NaN 등)도 거부한다.

### 보정 순서

`config/scale5.yaml` 의 주석 순서대로 조향 중심 → 조향 범위·최대각 → ESC 불감대 → 속도 기울기를 실측한다.
값을 바꾼 뒤 `./mad build control_driver` 로 다시 설치한다 (값만 바꿨으면 바로 반영되고, 설정 파일을 추가·삭제했으면 다시 빌드한다).
스케치를 바꾸면 `protocol.py` 와 `PROTOCOL_VERSION` 을 같이 올린다 (`test/test_protocol.py` 가 맞는지 본다).
