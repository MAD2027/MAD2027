# 팀 간 메시지 (인터페이스)

팀끼리 주고받는 토픽과 메시지 형식의 목록입니다. 이 표가 팀 사이의 약속입니다.
메시지 정의는 `src/interfaces/mad_interfaces/msg/` 에만 둡니다.

## 현재 목록

인지 → 판단 → 제어 순서로 나눴다 (41번 계획서 1장 구조, 4.6절 센서 융합 순서).

![MAD2027 토픽 흐름도](images/topic_flow.png)

전체 흐름도: 실선 노드는 이미 있는 노드, 점선 노드는 아직 없는 노드다. 실선 화살표는 지금 쓰이는 토픽, 점선 화살표는 약속만 된(초안) 토픽이다. ★ 는 융합 필수 입력. 고칠 때는 `docs/images/topic_flow.py` 로 SVG 를 다시 만들고 PNG 도 함께 바꾼다.

```
센서 드라이버 ─▶ 인지(팀별) ─────────▶ 판단(fusion) ───────────────▶ 제어 ─▶ control_driver ─▶ 아두이노
 /gps/fix …      /ego_state /gps/quality   /fusion/behavior_state         /control/cmd     │
 /imu/data       /gps/route                /planning/reference_path       /control/debug   │
 /camera/…       /camera/lane_info …                                                        │
 /ouster/…       /lidar/obstacles                         ◀──────── /vehicle/state ◀───────┘
```

### 1. 센서 드라이버 (외부 패키지, `mad_bringup/package.xml`)

| 토픽 | 메시지 | 발행 | 구독 | 주기 | 상태 |
|---|---|---|---|---|---|
| `/gps/fix` | `sensor_msgs/NavSatFix` | nmea_navsat_driver (SMC-2000, `/dev/gps`) | GPS | 약 5Hz | 초안 |
| `/gps/vel` | `geometry_msgs/TwistStamped` | nmea_navsat_driver | GPS | 약 5Hz | 초안 |
| `/gps/nmea_sentence` | `nmea_msgs/Sentence` | `mad_bringup` 의 `nmea_reader` | GPS, 녹화 | 문장마다 | 초안 |
| `/imu/data` | `sensor_msgs/Imu` | IMU 드라이버 (iAHRS, GPS 팀 작성) | GPS | 100Hz 안팎 | 초안 |
| `/camera/image_raw` | `sensor_msgs/Image` | usb_cam (See3CAM_CU31) | 카메라 | 30Hz | 초안 |
| `/camera/image_raw/compressed` | `sensor_msgs/CompressedImage` | image_transport (usb_cam) | 녹화, 앱 | 30Hz | 초안 |
| `/camera/camera_info` | `sensor_msgs/CameraInfo` | usb_cam (내부 보정값) | 카메라 | 30Hz | 초안 |
| `/ouster/points` | `sensor_msgs/PointCloud2` | ouster_ros (OS1-32, 1024x20) | 라이다 | **20Hz** | 초안 |
| `/ouster/lidar_packets`, `/ouster/imu_packets`, `/ouster/metadata` | ouster_sensor_msgs, `std_msgs/String` | ouster_ros | 녹화 (재생 때 점군 복원) | 패킷마다 | 초안 |

- **카메라 영상 형식**: usb_cam 은 `pixel_format` 에 따라 `yuv422`(uyvy), `yuv422_yuy2`(yuyv, 기본값), `rgb8`(uyvy2rgb 등)을 낸다. 영상을 받는 노드는 실제 설정의 형식을 처리해야 한다.
- **RTK 보정**: SMC-2000 이 안의 USIM·LTE 로 보정 정보를 직접 받고, PC 에는 보정이 끝난 위치가 NMEA 로 들어온다 (2026 GPS 백서 2장). 그래서 ROS 에는 보정(RTCM/NTRIP) 토픽을 두지 않는다. USB-C(LTE 쪽)는 PC 가 아니라 보조배터리에 꽂는다 (PC 에 꽂으면 USIM 데이터를 써 버린다).
- **RTK Fixed 판정**: nmea_navsat_driver 는 GGA Fix 상태 4(Fixed)·5(Float)를 `/gps/fix` 의 status 2 로 똑같이 바꾼다. 그래서 GPS 팀은 `/gps/nmea_sentence` 의 GGA 원래 값(Fix 상태, 위성 수, HDOP)으로 `GpsQuality` 를 판정하고, 원문을 녹화에 남긴다. GGA 를 못 읽을 때만 `/gps/fix` 의 σ(√covariance ≤ 0.30 m → Fixed)를 쓴다 (백서 4.5절).
- **GGA → `GpsQuality.fix_type`**: 번호 순서가 달라 값을 그대로 넣으면 안 된다. GGA 0 → `NO_FIX`, 1 → `SPS`, 2 → `DGPS`, 4 → `RTK_FIXED`(4), 5 → `RTK_FLOAT`(3). GGA 를 읽는 함수는 `mad_bringup.hwcheck.parse_gga` 에 있다.
- **라이다 주기**: 20Hz 로 정했다 (1024x20, 2026-12-18). 41번 계획서 8.2절의 라이다 녹화 용량(10Hz 기준)은 약 2배로 본다.

### 2. 인지 (팀 출력)

| 토픽 | 메시지 | 발행 | 구독 | 주기 | 상태 |
|---|---|---|---|---|---|
| `/ego_state` | `mad_interfaces/EgoState` | GPS | 융합, 제어, 앱 | 20Hz | 초안 |
| `/gps/quality` | `mad_interfaces/GpsQuality` | GPS | 융합(경로 가중치), 앱 | GPS 출력 주기 | 초안 |
| `/gps/route` | `mad_interfaces/ReferencePath` | GPS (매핑 경로, 곡률·구간 속도 제한 포함) | 융합, 앱(미니맵) | 경로를 읽을 때·바뀔 때 (transient_local) | 초안 |
| `/camera/lane_info` | `mad_interfaces/LaneInfo` | 카메라 | 융합, 제어, 앱 | 카메라 FPS | 초안 |
| `/camera/traffic_light` | `mad_interfaces/TrafficLight` | 카메라 | 융합(판단), 앱 | 카메라 FPS | 초안 |
| `/camera/stop_line` | `mad_interfaces/StopLine` | 카메라 | 융합(판단), 앱 | 카메라 FPS | 초안 |
| `/lidar/obstacles` | `mad_interfaces/ObstacleArray` | 라이다 | 융합(판단), 제어, 앱 | 20Hz | 초안 |

- TF `map` → `odom` → `base_link` 는 GPS 팀이 발행한다 (`/ego_state` 와 같은 값). `base_link` → 센서는 통합 런치의 static TF.

### 3. 판단 (융합, 4팀 공동)

| 토픽 | 메시지 | 발행 | 구독 | 주기 | 상태 |
|---|---|---|---|---|---|
| `/fusion/behavior_state` | `mad_interfaces/BehaviorState` | 융합(판단) | 제어, 앱 | 상태 바뀔 때 + 주기 발행 | 초안 |
| `/planning/reference_path` | `mad_interfaces/ReferencePath` | 융합(판단): w·GPS 경로 + (1−w)·차선 경로, 계획 속도 포함 | 제어, 앱 | 20Hz | 초안 |

### 4. 제어

| 토픽 | 메시지 | 발행 | 구독 | 주기 | 상태 |
|---|---|---|---|---|---|
| `/control/cmd` | `ackermann_msgs/AckermannDriveStamped` | 제어(제어기) | `control_driver`(실차·1/5카), `mad_sim`(source:=sim) | 10Hz 이상 (0.3 s 넘게 끊기면 정지) | 사용 중 |
| `/control/debug` | `mad_interfaces/ControlDebug` | 제어 | 앱, 비교 도구 | 제어 주기 | 초안 |
| `/vehicle/state` | `mad_interfaces/VehicleState` | `control_driver` (source:=sim 이면 `mad_sim`) | 제어, GPS(바퀴 속도), 앱, 비교 도구 | 보드 보고 주기 (20Hz 이상) | 초안 |

- `ControlDebug.actual_steering` 은 `/vehicle/state` 의 `steering_angle` 을 옮겨 적는다.

### 5. 시스템·앱·시뮬레이션

| 토픽 | 메시지 | 발행 | 구독 | 주기 | 상태 |
|---|---|---|---|---|---|
| `/system/status` | `mad_interfaces/NodeStatus` | 모든 노드 (연산 장치 상태는 `system_monitor`, `team: system`) | `mad_bringup/system_monitor`, 앱 | 1Hz 이상 | 사용 중 |
| `/tf`, `/tf_static` | `tf2_msgs/TFMessage` | GPS(map→odom→base_link), 통합 런치(static TF) | 모두 | - | 사용 중 |
| `/robot_description` | `std_msgs/String` | 통합 런치 (`viewer:=true`) | 앱 | 한 번 (transient_local) | 사용 중 |
| `/camera/debug_image/compressed` | `sensor_msgs/CompressedImage` | 카메라 (차선·신호등 인지 결과를 그린 영상) | 앱 | 10Hz 이하 | 초안 |
| `/lidar/points_filtered` | `sensor_msgs/PointCloud2` | 라이다 (지면 제거·축소 점군) | 앱 | 10Hz 이하 | 초안 |
| `/sim/ground_truth` | `nav_msgs/Odometry` | `mad_sim` | 비교 도구 | 시뮬레이터 주기 | 초안 |

- 앱으로 보내는 디버그 토픽은 무선 대역 때문에 압축·축소하고 주기를 낮춘다 (계획서 9.2절).

### 이 표에 대해

공통 규칙:
- 단위는 SI(m, rad, s). `header.frame_id` 를 채우고 `header.stamp` 에는 센서 측정 시각을 넣는다 (발행 시각 아님).
- TF: `map` → `odom` → `base_link` → `camera_link` / `gps_link` / `lidar_link` / `imu_link`
- QoS: 팀 결과는 기본값(`create_publisher(타입, 토픽, 10)`, RELIABLE)으로 발행한다. `sensor_data`(BEST_EFFORT)로 발행하면 `ros2 topic echo` 로는 보여도 융합은 받지 못한다. 센서 드라이버 토픽을 구독할 때는 `qos_profile_sensor_data` 를 쓴다.
- 끊긴 노드는 `/system/status` 에 새 메시지를 낼 수 없으므로, `system_monitor` 가 자기 상태(`team: system`)를 ERROR 로 내고 `message` 에 `하트비트 끊김: [팀] 노드이름` 을 싣는다. 끊긴 노드 이름으로는 발행하지 않는다. `/system/status` 를 보는 앱은 `system_monitor` 의 상태도 표시하고, `system_monitor` 메시지가 끊기는 것은 스스로 판단해야 한다.
- 결과가 없어도(예: 장애물 0개) 빈 메시지를 주기대로 발행한다. 발행을 멈추면 융합이 입력 끊김으로 본다.
- 융합 노드가 받는 입력은 `src/fusion/mad_fusion/config/fusion_inputs.yaml` 에도 적는다.

## 메시지를 추가하거나 바꾸는 절차

1. GitHub 에 이슈를 만든다 (종류: 팀 간 메시지 변경). 무엇을 왜 바꾸는지, 영향 받는 팀을 적는다.
2. 영향 받는 팀이 이슈에서 동의한다.
3. 메시지만 바꾸는 PR 을 올린다: `.msg` 파일, `CMakeLists.txt`, 이 문서의 표. 각 팀 코드는 그다음 PR 로 따로 맞춘다.

- 기존 필드는 삭제·이름 변경·타입 변경하지 않는다. 필드 추가만 한다. 꼭 바꿔야 하면 새 메시지를 만들고 옛 메시지는 모든 팀이 옮긴 뒤 지운다.
- 표준 메시지(`sensor_msgs`, `geometry_msgs`, `nav_msgs` 등)로 충분하면 새로 만들지 않는다.
