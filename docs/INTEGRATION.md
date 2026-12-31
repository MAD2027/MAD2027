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
| 표준 메시지로 충분한 출력 (예: `/gps/fix` `sensor_msgs/NavSatFix`) | `./mad topic add` 로 등록, `fusion_inputs.yaml` 에 추가 |
| 새 메시지가 필요한 출력 (예: 차선 정보, 장애물 목록) | `docs/INTERFACES.md` 의 절차대로 메시지 정의 → `fusion_inputs.yaml` 에 추가 |
| 센서 장착 위치 | 실측해서 `src/bringup/mad_bringup/config/static_tf/<차량>.yaml` 에 적기 (`base_link` → `camera_link` 등). `base_link` = 뒷차축 좌우 중앙을 지면에 내린 점 |
| 외부 드라이버 출력 (nmea, usb_cam, ouster 등 `/system/status` 를 내지 않는 노드) | `src/bringup/mad_bringup/config/watched_topics.yaml` 에 토픽과 기대 주기 추가 → `topic_monitor` 가 대신 보고 |

`src/fusion/mad_fusion/config/fusion_inputs.yaml` 예:

```yaml
inputs:
  - name: lane
    team: camera
    topic: /camera/lane_info
    type: mad_interfaces/msg/LaneInfo
    timeout_sec: 0.2     # 이보다 오래되면 끊김
    required: true       # 이 입력 없이는 융합하지 않음
    qos: reliable        # 기본값. 센서 드라이버(BEST_EFFORT, 예: Ouster)를 직접 받으면 sensor_data
                         # 한 번 발행하고 남겨 두는 토픽(/gps/route)은 transient_local + timeout_sec: 0
```

발행 쪽이 BEST_EFFORT 인데 `reliable` 로 구독하면 메시지가 하나도 들어오지 않습니다. 드라이버 토픽은 `ros2 topic info -v <토픽>` 으로 QoS 를 확인합니다.

입력을 추가하면 `fusion_node` 가 자동으로 구독하고, 끊긴 입력을 `/system/status` 로 경고합니다.

### GPS 드라이버 띄우기

원문을 읽는 노드와 해석하는 노드 두 개를 띄웁니다. GPS 팀 런치에도 같은 노드와 remap 을 씁니다.

```bash
ros2 run mad_bringup nmea_reader --ros-args -p port:=/dev/gps      # /dev/gps → /gps/nmea_sentence
ros2 run nmea_navsat_driver nmea_topic_driver --ros-args \
  -r nmea_sentence:=/gps/nmea_sentence -r fix:=/gps/fix -r vel:=/gps/vel
```

- `/gps/fix` 의 `frame_id` 는 `nmea_reader` 의 `frame_id`(기본 `gps_link`)를 따릅니다.
- Ctrl+C 로 끌 때 `nmea_topic_driver` 가 내는 `Traceback ... KeyboardInterrupt` 는 외부 패키지의 종료 처리 때문이며 문제가 아닙니다.

`nmea_navsat_driver` 의 `nmea_topic_serial_reader` 는 2.0.1 에서 첫 문장을 받고 종료되므로 쓰지 않습니다. `nmea_serial_driver` 는 원문(`/gps/nmea_sentence`)을 내지 않습니다.

## 필요한 것만 실행하기

전체를 다 띄우지 않아도 됩니다. 시험하려는 것에 맞춰 고릅니다. 센서를 꽂아 시험할 때는 언제나 **장치를 모두 꽂고 → `./mad check` → 런치** 순서입니다 (런치 뒤에 꽂으면 노드끼리 포트를 다툴 수 있습니다).

| 하고 싶은 것 | 명령 | 같이 뜨는 것 |
|---|---|---|
| 내 패키지만 (개발 중) | `./mad run <내패키지>` | 내 런치 + 상태 감시 + TF. `auto` 가 `false` 여도 뜬다. 내 노드만 띄우려면 `ros2 launch <내패키지> <폴더>.launch.py` |
| 센서 하나만 (통합 환경과 같게) | `./mad run system only:=gps` | `src/gps` 의 런치(`auto="true"`) + 상태 감시 + 센서 장착 위치 TF |
| 센서 없이 (가짜 입력) | 위 명령 뒤에 `fake:=true` | 센서 팀 노드가 가짜 입력으로 돈다. 차를 움직이는 `control_driver` 는 띄우지 않는다 (`only:=control_driver` 처럼 패키지 이름으로 직접 고르면 뜬다). |
| 앞 단계만 가짜로 (폴더 사이 연결 확인) | `./mad run parking,behavior fake:=parking` | `parking` 만 가짜 입력으로 돌고 `behavior` 는 `parking` 이 낸 토픽을 받는다. `fake:=true` 면 둘 다 자기 가짜 입력을 써서 이어지지 않는다 |
| 센서 몇 개 + 융합 | `./mad run system only:=gps,lidar,fusion` | 고른 팀 런치 + 상태 감시 + TF |
| 전체 | `./mad run` | `package.xml` 의 `<mad_launch>` 에 `auto="true"` 로 적은 패키지 전체 |
| 제어만 (1/5 카) | `./mad run system only:=control` | 제어 노드 + 상태 감시 + TF. 바퀴를 띄우고 시험 (`src/control/README.md`) |
| 금색차 | 위 명령 뒤에 `vehicle:=xe26` | 금색차 장착 위치 (`static_tf/xe26.yaml`). 기본은 1/5 스케일카 `scale5` |
| 시뮬레이터 입력 | 위 명령 뒤에 `source:=sim` (차량 거동도 시뮬레이터) / `source:=hil` (액추에이터는 실물) | `mad_sim` 이 실차 드라이버와 같은 토픽으로 발행. 팀 런치는 `source` 가 `real` 이 아니면 자기 드라이버를 띄우지 않는다 |
| 뷰어로 보기 | 위 명령 뒤에 `viewer:=true` | 차량 모델(`vehicle/<차량>.yaml` 의 차체 상자) + 뷰어 연결(`foxglove_bridge`, 포트 8765) |

- `only:=` 에는 `src/` 아래 폴더 이름이나 패키지 이름을 씁니다. 그 폴더에 패키지가 있어야 하므로 `gps` 처럼 아직 비어 있는 폴더는 `모르는 이름` 이라고 나옵니다. `./mad run gps` 는 `./mad run system only:=gps` 와 같습니다. 폴더 이름은 `auto="true"` 인 패키지만, 패키지 이름은 `auto` 와 상관없이 띄웁니다.
- 빌드하지 않았거나 등록하지 않은 이름을 적으면 아무것도 띄우지 않고 쓸 수 있는 이름을 알려 줍니다.
- 팀 런치는 `use_sim_time`, `vehicle`, `source`, `fake` 인자를 받습니다 (`./mad new` 로 만든 런치에 들어 있습니다). 센서 팀 런치는 `source:=real` 일 때만 드라이버(nmea, ouster, usb_cam 등)를 띄우고, 처리 노드는 언제나 띄웁니다. 그래야 실차·시뮬레이션·HIL 에서 같은 노드 코드가 돕니다 (41번 계획서 1장 핵심 원칙).
- `vehicle:=` 은 팀 런치에도 넘어갑니다. 제어는 `control_driver/config/<차량>.yaml` 을 고르고, 그 차량의 설정이 없으면(지금은 `xe26`) 제어만 빠지고 나머지는 뜹니다.
- **rosbag 재생(`use_sim_time:=true`) 때는 `control_driver` 를 띄우지 않습니다.** 녹화 데이터를 보다가 실제 차가 움직이지 않게 하기 위해서입니다. `package.xml` 의 `<mad_launch>` 에 `hardware="true"` 로 적은 패키지는 폴더와 상관없이 모두 그렇습니다 (`source:=sim`, `fake:=true` 도 같음). **차를 실제로 움직이는 패키지를 새로 만들면 반드시 `true` 로 적습니다.** 꼭 필요하면 `only:=control_driver,...` 처럼 패키지 이름을 직접 적습니다. 폴더 이름(`only:=control`)만으로는 이때 뜨지 않습니다.
- 상태 감시(`system_monitor`)는 항상 같이 뜹니다. 다른 터미널에서 `ros2 topic echo /system/status` 로 각 노드 상태를 봅니다. 하트비트가 2초(`timeout_sec`) 넘게 끊긴 노드는 `system_monitor` 의 상태가 ERROR 가 되고 문구에 `하트비트 끊김: [팀] 노드이름` 이 실립니다. 그 노드가 돌아오거나 감시 노드를 다시 띄울 때까지 계속 나오며, 일부러 끈 노드도 마찬가지입니다. 상태를 한 번도 내지 않은 노드(뜨다가 죽은 경우 포함)와 `system_monitor` 자신이 죽은 것은 나오지 않습니다.
- 런치 없이 드라이버 하나만 직접 띄워도 됩니다 (예: 위 "GPS 드라이버 띄우기"). 그때는 TF·상태 감시가 없습니다.

### 뷰어로 보기 (41번 계획서 4.6절, 9.2절 1단계)

`viewer:=true` 를 붙이면 차량 모델과 `foxglove_bridge` 가 같이 뜹니다. 노트북·태블릿의 Foxglove 계열 뷰어(오픈소스 판 Lichtblick 등)에서 **Open connection → Foxglove WebSocket** 으로 `ws://<Orin 또는 내 PC 주소>:8765` 에 접속합니다. 녹화 파일(mcap)은 같은 뷰어에서 파일로 열어 재생합니다.

```bash
./mad run system viewer:=true                          # 실차·센서
./mad run system use_sim_time:=true viewer:=true       # 녹화 재생과 함께
```

- 3D 패널에서 고정 프레임을 `base_link`(또는 `map`)로 두면 차체 상자와 센서 TF 가 보입니다. 화면에 올릴 요소와 팀별 순서는 계획서 4.6절 표를 따릅니다.
- 연산 장치 상태(녹화 공간, 온도, 부하, 메모리)는 `/system/status` 의 `team: system` 메시지로 나옵니다.
- 차량 제원(휠베이스, 최대 조향 등)은 `src/bringup/mad_bringup/config/vehicle/<차량>.yaml` 에 있습니다. 시간·파라미터 버전·녹화·지표 규칙은 [DATA_RULES.md](DATA_RULES.md).

### 융합 시험

`fusion_node` 는 `fusion_inputs.yaml` 의 `required: true` 입력이 모두 `timeout_sec` 안에 들어올 때만 `fuse()` 를 실행합니다. 빠진 입력은 `/system/status` 에 WARN 으로 보고하고, 문구로 두 경우를 구분합니다.

| `/system/status` 문구 | 뜻 |
|---|---|
| `필수 입력 없음/지연: … → fuse() 멈춤` | `required: true` 입력이 빠져 융합이 돌지 않습니다. 그 입력을 내는 노드를 확인합니다. 뒤에 `\| 선택 입력 없음/지연: …` 이 함께 붙을 수 있습니다. |
| `선택 입력 없음/지연: … (없어도 fuse() 는 실행)` | `required: false` 입력만 빠졌고 융합은 돕니다. `fake:=true` 에서는 `gps_route`, `stop_line` 을 내는 노드가 없어 이 문구가 정상입니다. 목록에 다른 이름이 있으면 그 노드를 확인합니다. |

- **센서 일부만 있을 때**: 없는 센서의 입력을 `required: false` 로 바꾼 파일을 하나 만들어 그 파일로 띄웁니다. 저장소의 `fusion_inputs.yaml` 은 바꾸지 않습니다.
  ```bash
  ros2 launch mad_fusion fusion.launch.py   # 기본 입력 목록
  ros2 run mad_fusion fusion_node --ros-args -p inputs_file:=/ws/my_inputs.yaml   # 내 입력 목록
  ```
- **센서 없이 (노트북)**: 차량에서 녹화한 bag 을 재생합니다 (아래 3단계). 센서 팀 노드는 띄우지 않고 융합만 띄웁니다: `./mad run system only:=fusion use_sim_time:=true`
- **센서 팀 노드를 새로 고쳤을 때**: 원본 센서 토픽(`/ouster/points` 등)만 녹화한 bag 을 재생하고, 그 위에 센서 팀 노드와 융합을 같이 띄웁니다 (`only:=lidar,fusion`). bag 에 팀 노드 출력이 이미 들어 있으면 같은 토픽이 두 번 발행되므로, 재생할 때 `--topics` 로 원본 토픽만 고릅니다.

## 2단계. 차량에서 녹화 (Orin)

```bash
# 터미널 1: 전체 시스템 실행
./mad run
# 터미널 2: 녹화 (Ctrl+C 로 끝냄) → bags/<날짜_시각>_school_loop_20kmh_v3/
./mad record school_loop_20kmh_v3
```

녹화 규칙 (41번 계획서 8.3절):
- 이름은 `장소_코스_속도_파라미터버전` 으로 적는다. 날짜·시각은 자동으로 앞에 붙는다.
- 녹화 토픽은 `src/<폴더>/topics.yaml` 에 등록된 토픽 + `fusion_inputs.yaml` 의 입력이다 (`./mad topic` 으로 확인). 더 넣으려면 `EXTRA_TOPICS="/my/topic" ./mad record 이름`.
- 원하는 토픽만 녹화하려면 `./mad record 이름 --only /ego_state /gps/fix`. 적은 토픽만 녹화하며 위 목록과 `EXTRA_TOPICS` 는 들어가지 않는다 (`--raw` 와 함께 쓸 수 없다).
- 상시 녹화에는 압축 영상(`/camera/image_raw/compressed`)과 라이다 원시 패킷(`/ouster/lidar_packets`)만 넣는다. 학습용 원본 영상·점군은 필요한 구간만 `./mad record 이름 --raw` 로 따로 녹화한다.
- Orin 에서는 녹화 파일을 eMMC 가 아니라 NVMe 에 둔다: `export MAD_BAG_DIR=<NVMe 폴더>` (~/.bashrc 에 넣어 두면 편하다).
- 남은 용량이 100GB 아래면 `./mad record` 가 경고한다. 시험이 끝나면 녹화 파일을 팀 공유 드라이브로 옮기고 Orin 에서 지운다. git 에는 올리지 않는다.
- 녹화마다 주행 기록을 남기고, 지표는 `ros2 run mad_metrics mad_metrics <녹화>` 로 계산한다 ([DATA_RULES.md](DATA_RULES.md)).

## 3단계. 녹화 데이터로 융합 개발 (노트북)

```bash
# 컨테이너 터미널 1: 녹화 재생 (--clock: bag 의 시각을 /clock 으로 발행)
ros2 bag play bags/<날짜_시각>_school_loop_20kmh_v3 --clock --loop \
  --remap /control/cmd:=/replay/control/cmd /system/status:=/replay/system/status
# 컨테이너 터미널 2: bag 시각으로 실행
./mad run system only:=fusion use_sim_time:=true
```

`only:=fusion` 을 빼면 팀 노드도 떠서 bag 에 든 토픽을 한 번 더 발행합니다. 팀 노드를 같이 시험하는 방법은 위 "융합 시험"을 따릅니다.

> ⚠️ **차량이나 제어 보드가 연결된 상태에서 재생하지 않습니다.** 녹화에는 `/control/cmd` 가 들어 있어, 위의 `--remap` 없이 재생할 때 제어 노드가 떠 있으면(다른 터미널, 같은 ROS_DOMAIN_ID 의 다른 PC 포함) 녹화된 명령으로 **실제 바퀴가 돕니다**. `use_sim_time:=true` 는 그 런치가 제어를 띄우지 않게 할 뿐, 이미 떠 있는 제어 노드는 막지 못합니다.

`--remap` 은 녹화된 명령과 상태를 `/replay/...` 로 돌립니다. 녹화 내용은 그 토픽에서 볼 수 있고, `/system/status` 에는 지금 떠 있는 노드만 나옵니다.

- 융합 로직은 `fusion_node.py` 의 `fuse()` 에서 시작해 별도 모듈로 키웁니다. 순수 계산은 ROS 없이 단위 테스트합니다.
- 서로 다른 센서는 `header.stamp` 기준으로 맞추고, 좌표 변환은 `tf2_ros` 로 합니다.

## 4단계. 통합

1. 내 패키지의 `package.xml` 에서 `<mad_launch>` 의 `auto` 를 `true` 로 바꾸는 PR 을 올립니다 (`./mad new` 가 줄을 넣어 둔다. C++ 패키지는 `<export>` 안에 직접 적는다: `<mad_launch area="폴더" file="폴더.launch.py" auto="true" hardware="false"/>`). 공용 파일은 고치지 않습니다.
2. 센서 장착 위치(실측)를 `static_tf/<차량>.yaml` 에 적습니다.
3. Orin 에서 main 을 받아 `./mad build` → `./mad run` 으로 아래를 확인합니다.
4. 확인한 버전에 태그를 답니다: `git tag v0.x.0 && git push origin v0.x.0`. 시연·대회에는 태그 버전을 씁니다.

### 통합 체크리스트
- [ ] `./mad run` 으로 모든 팀 노드가 한 번에 뜬다
- [ ] `system_monitor` 에 하트비트 끊김·ERROR 가 없다 (`ros2 topic echo /system/status`)
- [ ] `fusion_node` 상태가 "모든 입력 수신 중" 이다
- [ ] 센서를 모두 꽂고 `./mad check` 에 ❌ 가 없다 (GPS 는 RTK Fixed)
- [ ] `ros2 run tf2_tools view_frames` 의 TF 가 `map → odom → base_link → 센서` 로 이어진다
- [ ] 각 입력 토픽의 주기가 기대값과 맞다 (`ros2 topic hz <토픽>`)
- [ ] 녹화 bag 재생으로 노트북에서도 융합 결과가 나온다
