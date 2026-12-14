# 팀 간 메시지 (인터페이스)

팀끼리 주고받는 토픽과 메시지 형식의 목록입니다. 이 표가 팀 사이의 약속입니다.
메시지 정의는 `src/interfaces/mad_interfaces/msg/` 에만 둡니다.

## 현재 목록

| 토픽 | 메시지 | 발행 | 구독 | 주기 | 상태 |
|---|---|---|---|---|---|
| `/system/status` | `mad_interfaces/NodeStatus` | 모든 노드 | `mad_bringup/system_monitor` | 1Hz 이상 | 사용 중 |
| `/tf`, `/tf_static` | `tf2_msgs/TFMessage` | 각 팀 노드, 통합 런치(static TF) | 모두 | - | 사용 중 |

<!-- 41번 계획서(인지·판단·제어 통합 검증 시스템) 2.1절의 공용 메시지는 재구축 PR 7 에서 초안으로 추가한다 -->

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
