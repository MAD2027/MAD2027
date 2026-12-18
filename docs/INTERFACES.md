# 팀 간 메시지 (인터페이스)

팀끼리 주고받는 토픽과 메시지 형식의 목록입니다. 이 표가 팀 사이의 약속입니다.
메시지 정의는 `src/interfaces/mad_interfaces/msg/` 에만 둡니다.

## 현재 목록

| 토픽 | 메시지 | 발행 | 구독 | 주기 | 상태 |
|---|---|---|---|---|---|
| `/system/status` | `mad_interfaces/NodeStatus` | 모든 노드 (연산 장치 상태는 `system_monitor`, `team: system`) | `mad_bringup/system_monitor`, 앱 | 1Hz 이상 | 사용 중 |
| `/tf`, `/tf_static` | `tf2_msgs/TFMessage` | 각 팀 노드, 통합 런치(static TF) | 모두 | - | 사용 중 |
| `/camera/lane_info` | `mad_interfaces/LaneInfo` | 카메라 | 융합, 제어, 앱 | 카메라 FPS | 초안 |
| `/camera/traffic_light` | `mad_interfaces/TrafficLight` | 카메라 | 융합(판단), 앱 | 카메라 FPS | 초안 |
| `/lidar/obstacles` | `mad_interfaces/ObstacleArray` | 라이다 | 융합(판단), 제어, 앱 | 10Hz | 초안 |
| `/gps/quality` | `mad_interfaces/GpsQuality` | GPS | 융합(경로 가중치), 앱 | GPS 출력 주기 | 초안 |
| `/ego_state` | `mad_interfaces/EgoState` | GPS | 융합, 제어, 앱 | 20Hz | 초안 |
| `/fusion/behavior_state` | `mad_interfaces/BehaviorState` | 융합(판단) | 제어, 앱 | 상태 바뀔 때 + 주기 발행 | 초안 |
| `/control/debug` | `mad_interfaces/ControlDebug` | 제어 | 앱, 비교 도구 | 제어 주기 | 초안 |
| `/control/cmd` | `ackermann_msgs/AckermannDriveStamped` | 제어(제어기) | `control_driver`(실차·1/5카), `mad_sim`(source:=sim) | 10Hz 이상 (0.3 s 넘게 끊기면 정지) | 사용 중 |

- "초안" 메시지는 41번 계획서(인지·판단·제어 통합 검증 시스템) 2.1절의 주요 필드로 만든 첫 정의다. 토픽 이름과 주기도 초안이다. 각 팀이 실제로 발행을 시작하기 전까지는 아래 절차 없이 필드를 고쳐도 되고, 발행을 시작하면 "사용 중" 으로 바꾸고 아래 절차를 따른다.
- 앱과 비교 도구는 이 표의 메시지만 읽는다. 팀 내부 토픽이 바뀌어도 이 메시지가 유지되면 앱과 비교 도구를 고치지 않는다.
- `./mad record` 는 이 표의 토픽을 모두 녹화한다.

공통 규칙:
- 단위는 SI(m, rad, s). `header.frame_id` 를 채우고 `header.stamp` 에는 센서 측정 시각을 넣는다 (발행 시각 아님).
- TF: `map` → `odom` → `base_link` → `camera_link` / `gps_link` / `lidar_link` / `imu_link`
- 융합 노드가 받는 입력은 `src/fusion/mad_fusion/config/fusion_inputs.yaml` 에도 적는다.

## 메시지를 추가하거나 바꾸는 절차

1. GitHub 에 이슈를 만든다 (종류: 팀 간 메시지 변경). 무엇을 왜 바꾸는지, 영향 받는 팀을 적는다.
2. 영향 받는 팀이 이슈에서 동의한다.
3. 메시지만 바꾸는 PR 을 올린다: `.msg` 파일, `CMakeLists.txt`, 이 문서의 표. 각 팀 코드는 그다음 PR 로 따로 맞춘다.

- 기존 필드는 삭제·이름 변경·타입 변경하지 않는다. 필드 추가만 한다. 꼭 바꿔야 하면 새 메시지를 만들고 옛 메시지는 모든 팀이 옮긴 뒤 지운다.
- 표준 메시지(`sensor_msgs`, `geometry_msgs`, `nav_msgs` 등)로 충분하면 새로 만들지 않는다.
