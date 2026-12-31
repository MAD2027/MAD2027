# 폴더 사이의 토픽과 메시지 (인터페이스)

폴더(팀)끼리 주고받는 토픽과 메시지 형식의 목록입니다. 이 표가 팀 사이의 약속입니다.
메시지 정의는 `src/interfaces/mad_interfaces/msg/` 에만 둡니다.

## 토픽 추가하기

```bash
./mad topic add planning /planning/goal geometry_msgs/PoseStamped --sub control --rate 10Hz
```

- `src/planning/topics.yaml` 에 한 줄이 추가되고, 아래 표·흐름도와 `./mad record` 의 녹화 목록에 함께 반영됩니다. 다른 파일은 고치지 않습니다.
- 내용을 바꾸거나 지울 때는 `src/<폴더>/topics.yaml` 을 고치고 `./mad topic sync` 를 실행합니다. 잊으면 `./mad test` 가 알려 줍니다.
- **병합할 때 이 문서가 충돌하면** 고를 필요 없이 `./mad topic sync` 를 실행하고 `git add docs/INTERFACES.md` 뒤 커밋합니다. `topics.yaml` 이 충돌하면 먼저 양쪽 줄을 모두 남기고 충돌 표시만 지웁니다. 충돌이 없었어도 병합한 뒤에는 `./mad topic sync` 를 한 번 실행합니다.
- 폴더 안에서만 쓰는 토픽은 등록하지 않아도 됩니다.
- 융합이 받아야 하면 `src/fusion/mad_fusion/config/fusion_inputs.yaml` 에도 적습니다.

| 항목 | 뜻 | 안 적으면 |
|---|---|---|
| `topic`, `type` | 이름과 메시지 타입 (`nav_msgs/msg/Path`) | 필수 |
| `pub`, `sub` | 발행·구독하는 폴더나 노드 이름 | 폴더 이름, 없음 |
| `rate`, `note` | 주기, 설명 | 빈칸 |
| `status` | `초안` / `사용 중` | `초안` |
| `record` | `true` 늘 녹화 / `raw` 는 `./mad record --raw` 일 때만 (원본 영상·점군) / `false` 안 함 | `true` |

## 현재 목록

흐름도에는 스스로도 토픽을 내는 구독자만 그립니다 (앱·녹화·비교 도구는 아래 표에서 확인).

<!-- topics:begin (./mad topic sync 가 만든다. 직접 고치지 않는다) -->

```mermaid
flowchart LR
  n_camera["camera"]
  n_control["control"]
  n_control_driver["control_driver"]
  n_fusion["fusion"]
  n_gps["gps"]
  n_imu_driver["imu_driver"]
  n_lidar["lidar"]
  n_mad_sim["mad_sim"]
  n_nmea_navsat_driver["nmea_navsat_driver"]
  n_nmea_reader["nmea_reader"]
  n_ouster_ros["ouster_ros"]
  n_usb_cam["usb_cam"]
  n_usb_cam -->|"/camera/image_raw<br/>/camera/camera_info"| n_camera
  n_camera -->|"/camera/lane_info<br/>/camera/traffic_light<br/>/camera/stop_line"| n_fusion
  n_camera -->|"/camera/lane_info"| n_control
  n_control -->|"/control/cmd"| n_control_driver
  n_control -->|"/control/cmd"| n_mad_sim
  n_control_driver -->|"/vehicle/state"| n_control
  n_control_driver -->|"/vehicle/state"| n_gps
  n_fusion -->|"/fusion/behavior_state<br/>/planning/reference_path"| n_control
  n_nmea_navsat_driver -->|"/gps/fix<br/>/gps/vel"| n_gps
  n_nmea_reader -->|"/gps/nmea_sentence"| n_gps
  n_nmea_reader -->|"/gps/nmea_sentence"| n_nmea_navsat_driver
  n_imu_driver -->|"/imu/data"| n_gps
  n_gps -->|"/ego_state<br/>/gps/quality<br/>/gps/route"| n_fusion
  n_gps -->|"/ego_state"| n_control
  n_ouster_ros -->|"/ouster/points"| n_lidar
  n_lidar -->|"/lidar/obstacles"| n_fusion
  n_lidar -->|"/lidar/obstacles"| n_control
```

### `src/bringup`: 시스템 공통

| 토픽 | 메시지 | 발행 | 구독 | 주기 | 녹화 | 상태 | 설명 |
|---|---|---|---|---|---|---|---|
| `/tf` | `tf2_msgs/TFMessage` | gps | 모두 | - | O | 사용 중 | map→odom→base_link (`/ego_state` 와 같은 값) |
| `/tf_static` | `tf2_msgs/TFMessage` | 통합 런치 | 모두 | 한 번 | O | 사용 중 | base_link → 센서 |
| `/system/status` | `mad_interfaces/NodeStatus` | 모든 노드 | system_monitor, 앱 | 1Hz 이상 | O | 사용 중 | 연산 장치 상태는 `system_monitor` 가 `team: system` 으로 낸다 |
| `/robot_description` | `std_msgs/String` | 통합 런치 | 앱 | 한 번 | O | 사용 중 | transient_local. `viewer:=true` 일 때 |

### `src/camera`: 카메라

| 토픽 | 메시지 | 발행 | 구독 | 주기 | 녹화 | 상태 | 설명 |
|---|---|---|---|---|---|---|---|
| `/camera/image_raw` | `sensor_msgs/Image` | usb_cam | camera | 30Hz | `--raw` | 초안 | See3CAM_CU31 |
| `/camera/image_raw/compressed` | `sensor_msgs/CompressedImage` | usb_cam | 녹화, 앱 | 30Hz | O | 초안 | image_transport |
| `/camera/camera_info` | `sensor_msgs/CameraInfo` | usb_cam | camera | 30Hz | O | 초안 | 내부 보정값 |
| `/camera/lane_info` | `mad_interfaces/LaneInfo` | camera | fusion, control, 앱 | 카메라 FPS | O | 초안 |  |
| `/camera/traffic_light` | `mad_interfaces/TrafficLight` | camera | fusion, 앱 | 카메라 FPS | O | 초안 |  |
| `/camera/stop_line` | `mad_interfaces/StopLine` | camera | fusion, 앱 | 카메라 FPS | O | 초안 |  |
| `/camera/debug_image/compressed` | `sensor_msgs/CompressedImage` | camera | 앱 | 10Hz 이하 | O | 초안 | 차선·신호등 인지 결과를 그린 영상 |

### `src/control`: 제어

| 토픽 | 메시지 | 발행 | 구독 | 주기 | 녹화 | 상태 | 설명 |
|---|---|---|---|---|---|---|---|
| `/control/cmd` | `ackermann_msgs/AckermannDriveStamped` | control | control_driver, mad_sim | 10Hz 이상 | O | 사용 중 | 0.3 s 넘게 끊기면 정지. `mad_sim` 은 source:=sim 일 때만 받는다 |
| `/control/debug` | `mad_interfaces/ControlDebug` | control | 앱, 비교 도구 | 제어 주기 | O | 초안 | `actual_steering` 은 `/vehicle/state` 의 `steering_angle` 을 옮겨 적는다 |
| `/vehicle/state` | `mad_interfaces/VehicleState` | control_driver | control, gps, 앱, 비교 도구 | 보드 보고 주기 (20Hz 이상) | O | 초안 | source:=sim 이면 `mad_sim` 이 낸다 |

### `src/fusion`: 융합·판단

| 토픽 | 메시지 | 발행 | 구독 | 주기 | 녹화 | 상태 | 설명 |
|---|---|---|---|---|---|---|---|
| `/fusion/behavior_state` | `mad_interfaces/BehaviorState` | fusion | control, 앱 | 상태 바뀔 때 + 주기 발행 | O | 초안 |  |
| `/planning/reference_path` | `mad_interfaces/ReferencePath` | fusion | control, 앱 | 20Hz | O | 초안 | w·GPS 경로 + (1−w)·차선 경로, 계획 속도 포함 |

### `src/gps`: GPS·IMU

| 토픽 | 메시지 | 발행 | 구독 | 주기 | 녹화 | 상태 | 설명 |
|---|---|---|---|---|---|---|---|
| `/gps/fix` | `sensor_msgs/NavSatFix` | nmea_navsat_driver | gps | 약 5Hz | O | 초안 | SMC-2000, `/dev/gps` |
| `/gps/vel` | `geometry_msgs/TwistStamped` | nmea_navsat_driver | gps | 약 5Hz | O | 초안 |  |
| `/gps/nmea_sentence` | `nmea_msgs/Sentence` | nmea_reader | gps, nmea_navsat_driver | 문장마다 | O | 초안 | GGA 원문. RTK Fixed(4)·Float(5) 구별용 (`/gps/fix` status 로는 못 함) |
| `/imu/data` | `sensor_msgs/Imu` | imu_driver | gps | 100Hz 안팎 | O | 초안 | iAHRS, 드라이버는 GPS 팀 작성 |
| `/ego_state` | `mad_interfaces/EgoState` | gps | fusion, control, 앱 | 20Hz | O | 초안 |  |
| `/gps/quality` | `mad_interfaces/GpsQuality` | gps | fusion, 앱 | GPS 출력 주기 | O | 초안 | 융합의 경로 가중치 |
| `/gps/route` | `mad_interfaces/ReferencePath` | gps | fusion, 앱 | 경로를 읽을 때·바뀔 때 | O | 초안 | transient_local. 매핑 경로, 곡률·구간 속도 제한 포함 |

### `src/lidar`: 라이다

| 토픽 | 메시지 | 발행 | 구독 | 주기 | 녹화 | 상태 | 설명 |
|---|---|---|---|---|---|---|---|
| `/ouster/points` | `sensor_msgs/PointCloud2` | ouster_ros | lidar | 20Hz | `--raw` | 초안 | OS1-32, 1024x20 |
| `/ouster/lidar_packets` | `ouster_sensor_msgs/PacketMsg` | ouster_ros | 녹화 | 패킷마다 | O | 초안 | 재생 때 점군 복원 |
| `/ouster/imu_packets` | `ouster_sensor_msgs/PacketMsg` | ouster_ros | 녹화 | 패킷마다 | O | 초안 |  |
| `/ouster/metadata` | `std_msgs/String` | ouster_ros | 녹화 | 한 번 | O | 초안 | 점군 복원에 필요 |
| `/lidar/obstacles` | `mad_interfaces/ObstacleArray` | lidar | fusion, control, 앱 | 20Hz | O | 초안 |  |
| `/lidar/points_filtered` | `sensor_msgs/PointCloud2` | lidar | 앱 | 10Hz 이하 | O | 초안 | 지면 제거·축소 점군 |

### `src/sim`: 시뮬레이션

| 토픽 | 메시지 | 발행 | 구독 | 주기 | 녹화 | 상태 | 설명 |
|---|---|---|---|---|---|---|---|
| `/sim/ground_truth` | `nav_msgs/Odometry` | mad_sim | 비교 도구 | 시뮬레이터 주기 | O | 초안 | 시뮬레이터만 아는 정답값 |

<!-- topics:end -->

## 센서 드라이버 참고

- **카메라 영상 형식**: usb_cam 은 `pixel_format` 에 따라 `yuv422`(uyvy), `yuv422_yuy2`(yuyv, 기본값), `rgb8`(uyvy2rgb 등)을 낸다. 영상을 받는 노드는 실제 설정의 형식을 처리해야 한다.
- **RTK 보정**: SMC-2000 이 안의 USIM·LTE 로 보정 정보를 직접 받고, PC 에는 보정이 끝난 위치가 NMEA 로 들어온다 (2026 GPS 백서 2장). 그래서 ROS 에는 보정(RTCM/NTRIP) 토픽을 두지 않는다. USB-C(LTE 쪽)는 PC 가 아니라 보조배터리에 꽂는다 (PC 에 꽂으면 USIM 데이터를 써 버린다).
- **RTK Fixed 판정**: nmea_navsat_driver 는 GGA Fix 상태 4(Fixed)·5(Float)를 `/gps/fix` 의 status 2 로 똑같이 바꾼다. 그래서 GPS 팀은 `/gps/nmea_sentence` 의 GGA 원래 값(Fix 상태, 위성 수, HDOP)으로 `GpsQuality` 를 판정하고, 원문을 녹화에 남긴다. GGA 를 못 읽을 때만 `/gps/fix` 의 σ(√covariance ≤ 0.30 m → Fixed)를 쓴다 (백서 4.5절).
- **GGA → `GpsQuality.fix_type`**: 번호 순서가 달라 값을 그대로 넣으면 안 된다. GGA 0 → `NO_FIX`, 1 → `SPS`, 2 → `DGPS`, 4 → `RTK_FIXED`(4), 5 → `RTK_FLOAT`(3). GGA 를 읽는 함수는 `mad_bringup.hwcheck.parse_gga` 에 있다.
- **라이다 주기**: 20Hz 로 정했다 (1024x20, 2026-12-18). 41번 계획서 8.2절의 라이다 녹화 용량(10Hz 기준)은 약 2배로 본다.

## 공통 규칙

- 단위는 SI(m, rad, s). `header.frame_id` 를 채우고 `header.stamp` 에는 센서 측정 시각을 넣는다 (발행 시각 아님).
- TF: `map` → `odom` → `base_link` → `camera_link` / `gps_link` / `lidar_link` / `imu_link`
- QoS: 팀 결과는 기본값(`create_publisher(타입, 토픽, 10)`, RELIABLE)으로 발행한다. `sensor_data`(BEST_EFFORT)로 발행하면 `ros2 topic echo` 로는 보여도 융합은 받지 못한다. 센서 드라이버 토픽을 구독할 때는 `qos_profile_sensor_data` 를 쓴다.
- 끊긴 노드는 `/system/status` 에 새 메시지를 낼 수 없으므로, `system_monitor` 가 자기 상태(`team: system`)를 ERROR 로 내고 `message` 에 `하트비트 끊김: [팀] 노드이름` 을 싣는다. 끊긴 노드 이름으로는 발행하지 않는다. `/system/status` 를 보는 앱은 `system_monitor` 의 상태도 표시하고, `system_monitor` 메시지가 끊기는 것은 스스로 판단해야 한다.
- 결과가 없어도(예: 장애물 0개) 빈 메시지를 주기대로 발행한다. 발행을 멈추면 융합이 입력 끊김으로 본다.
- 융합 노드가 받는 입력은 `src/fusion/mad_fusion/config/fusion_inputs.yaml` 에도 적는다 (필수 여부·끊김 시간은 받는 쪽이 정한다).
- TF `map` → `odom` → `base_link` 는 GPS 팀이 발행한다 (`/ego_state` 와 같은 값). `base_link` → 센서는 통합 런치의 static TF.
- 앱으로 보내는 디버그 토픽은 무선 대역 때문에 압축·축소하고 주기를 낮춘다 (계획서 9.2절).

## 메시지를 추가하거나 바꾸는 절차

1. GitHub 에 이슈를 만든다 (종류: 팀 간 메시지 변경). 무엇을 왜 바꾸는지, 영향 받는 팀을 적는다.
2. 영향 받는 팀이 이슈에서 동의한다.
3. 메시지만 바꾸는 PR 을 올린다: `.msg` 파일을 만들고 `./mad topic add` 로 토픽을 등록한다. 각 팀 코드는 그다음 PR 로 따로 맞춘다.

- 아직 받는 팀이 없는 새 메시지·토픽은 1~2번(동의)을 건너뛰고 기능 PR 에 함께 넣어도 된다. 다른 팀이 받거나 이미 쓰는 메시지면 위 순서를 지킨다.
- `.msg` 파일은 `msg/` 폴더에 두기만 하면 빌드된다. 이때 나오는 `GLOB mismatch!` 는 새 파일을 찾았다는 뜻이며 오류가 아니다. `std_msgs`, `geometry_msgs` 말고 다른 패키지의 타입을 필드로 쓸 때만 `CMakeLists.txt`(`find_package`, `DEPENDENCIES`)와 `package.xml` 에 그 패키지를 추가한다.
- 기존 필드는 삭제·이름 변경·타입 변경하지 않는다. 필드 추가만 한다. 꼭 바꿔야 하면 새 메시지를 만들고 옛 메시지는 모든 팀이 옮긴 뒤 지운다.
- 표준 메시지(`sensor_msgs`, `geometry_msgs`, `nav_msgs` 등)로 충분하면 새로 만들지 않는다.
