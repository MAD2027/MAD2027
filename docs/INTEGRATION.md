# 센서 융합과 통합 절차

카메라·GPS·라이다 팀이 각자 만든 코드를 하나로 합쳐 자율주행하기까지의 과정입니다. 융합(`src/fusion`)은 4팀이 함께 맡고, 작업마다 이슈의 Assignees 로 담당을 정합니다.

## 구조: 처음부터 워크스페이스 하나

```
src/camera ─▶ 카메라 출력 ─┐
src/gps    ─▶ GPS 출력 ────┼─▶ src/fusion (융합·판단) ─▶ 융합 결과 ─▶ src/control ─▶ 아두이노
src/lidar  ─▶ 라이다 출력 ─┘
     ▲ 메시지 형식 = src/interfaces (docs/INTERFACES.md)   ▲ 받을 토픽 목록 = fusion_inputs.yaml
```

- 저장소 전체가 colcon 워크스페이스 하나입니다. `./mad build` 한 번이 곧 통합 빌드이고, 마지막에 파일을 모아 합치는 작업이 없습니다.
- 융합은 센서 팀 코드에 의존하지 않고 토픽으로만 받습니다. 센서 팀이 실제로 약속한 토픽·형식으로 발행하는지는 CI 가 알 수 없으므로, 출력이 바뀌면 PR 에 적고 통합 실행(bag 재생, 실차)으로 확인합니다.

## 1단계. 출력이 정해질 때마다 약속에 넣기

마지막에 몰아서 하지 않고, 정해지는 순간 합니다.

| 정해진 것 | 할 일 |
|---|---|
| 표준 메시지로 충분한 출력 (예: `/gps/fix` `sensor_msgs/NavSatFix`) | `docs/INTERFACES.md` 표에 추가, `fusion_inputs.yaml` 에 추가 |
| 새 메시지가 필요한 출력 (예: 차선 정보, 장애물 목록) | `docs/INTERFACES.md` 의 절차대로 메시지 정의 → `fusion_inputs.yaml` 에 추가 |
| 센서 장착 위치 | 실측해서 `src/bringup/mad_bringup/config/static_tf.yaml` 에 적기 (`base_link` → `camera_link` 등) |

`src/fusion/mad_fusion/config/fusion_inputs.yaml` 예:

```yaml
inputs:
  - name: lane
    team: camera
    topic: /camera/lane_info
    type: mad_interfaces/msg/LaneInfo
    timeout_sec: 0.2     # 이보다 오래되면 끊김
    required: true       # 이 입력 없이는 융합하지 않음
```

입력을 추가하면 `fusion_node` 가 자동으로 구독하고, 끊긴 입력을 `/system/status` 로 경고합니다.

## 2단계. 차량에서 녹화 (Orin)

```bash
# 터미널 1: 전체 시스템 실행
./mad run
# 터미널 2: 녹화 (Ctrl+C 로 끝냄) → bags/<날짜_시각>_school_loop_20kmh_v3/
./mad record school_loop_20kmh_v3
```

녹화 규칙 (41번 계획서 8.3절):
- 이름은 `장소_코스_속도_파라미터버전` 으로 적는다. 날짜·시각은 자동으로 앞에 붙는다.
- 녹화 토픽은 `docs/INTERFACES.md` 표의 공통 토픽 + `fusion_inputs.yaml` 의 입력이다. 더 넣으려면 `EXTRA_TOPICS="/camera/image_compressed" ./mad record 이름`.
- 상시 녹화에는 압축 영상과 라이다 원시 패킷만 넣는다. 학습용 원본 영상은 필요한 구간만 따로 녹화한다.
- Orin 에서는 녹화 파일을 eMMC 가 아니라 NVMe 에 둔다: `export MAD_BAG_DIR=<NVMe 폴더>` (~/.bashrc 에 넣어 두면 편하다).
- 남은 용량이 100GB 아래면 `./mad record` 가 경고한다. 시험이 끝나면 녹화 파일을 팀 공유 드라이브로 옮기고 Orin 에서 지운다. git 에는 올리지 않는다.

## 3단계. 녹화 데이터로 융합 개발 (노트북)

```bash
# 컨테이너 터미널 1: 녹화 재생 (--clock: bag 의 시각을 /clock 으로 발행)
ros2 bag play bags/<날짜_시각>_school_loop_20kmh_v3 --clock --loop
# 컨테이너 터미널 2: bag 시각으로 실행
./mad run system use_sim_time:=true
```

- 융합 로직은 `fusion_node.py` 의 `fuse()` 에서 시작해 별도 모듈로 키웁니다. 순수 계산은 ROS 없이 단위 테스트합니다.
- 서로 다른 센서는 `header.stamp` 기준으로 맞추고, 좌표 변환은 `tf2_ros` 로 합니다.

## 4단계. 통합

1. 각 팀은 자기 패키지에 `launch/<팀>.launch.py` 를 두고, `src/bringup/mad_bringup/launch/system.launch.py` 의 `TEAM_LAUNCHES` 에 한 줄 추가하는 PR 을 올립니다.
2. 센서 장착 위치(실측)를 `static_tf.yaml` 에 적습니다.
3. Orin 에서 main 을 받아 `./mad build` → `./mad run` 으로 아래를 확인합니다.
4. 확인한 버전에 태그를 답니다: `git tag v0.x.0 && git push origin v0.x.0`. 시연·대회에는 태그 버전을 씁니다.

### 통합 체크리스트
- [ ] `./mad run` 으로 모든 팀 노드가 한 번에 뜬다
- [ ] `system_monitor` 에 하트비트 끊김·ERROR 가 없다 (`ros2 topic echo /system/status`)
- [ ] `fusion_node` 상태가 "모든 입력 수신 중" 이다
- [ ] `ros2 run tf2_tools view_frames` 의 TF 가 `map → odom → base_link → 센서` 로 이어진다
- [ ] 각 입력 토픽의 주기가 기대값과 맞다 (`ros2 topic hz <토픽>`)
- [ ] 녹화 bag 재생으로 노트북에서도 융합 결과가 나온다
