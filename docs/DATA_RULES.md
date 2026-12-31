# 시간·파라미터·녹화·지표 규칙

41번 계획서(인지·판단·제어 통합 검증 시스템) 2장 "0단계 공통 기반"의 규칙 중 코드만으로는 드러나지 않는 약속입니다.
실차 녹화와 시뮬레이션(CarMaker) 녹화를 같은 기준으로 비교하려면 네 팀이 모두 이 규칙을 지켜야 합니다.
"[미정]" 이 붙은 항목은 장비가 오거나 실측한 뒤 정하고, 정하면 이 문서를 고칩니다.

## 1. 시간

| 규칙 | 내용 |
|---|---|
| `header.stamp` | 센서가 **측정한 시각**을 넣는다. 발행 시각이 아니다. 드라이버가 측정 시각을 주면 그 값을, 안 주면 수신 직후 시각을 쓴다 |
| 가공한 결과 | 차선·장애물·융합 결과처럼 입력을 가공한 메시지는 **입력의 stamp** 를 그대로 물려준다. 그래야 단계별 지연(센서 → 제어 명령)을 계산할 수 있다 |
| 여러 입력을 합친 결과 | 가장 오래된 입력의 stamp 를 쓴다 |
| 녹화 재생 | `ros2 bag play ... --clock` 과 `use_sim_time:=true` 를 함께 쓰고, `/control/cmd`·`/system/status` 는 `--remap` 으로 돌린다 ([INTEGRATION.md](INTEGRATION.md) 3단계) |
| 실차 HIL | CarMaker 를 1배속으로 돌리고 `use_sim_time` 은 끈다 (계획서 7.1절) |

### 시계 맞추기

- Orin 의 시계를 GPS 시각에 맞춘다. 방법은 [미정]: (a) GPS 수신기의 PPS 선 + NMEA 로 chrony 를 맞추는 방법(정밀), (b) 인터넷이 되면 NTP 로만 맞추는 방법. PPS 배선이 가능한지 GPS 팀이 확인한다 (계획서 4.3절 G1).
- 노트북과 Orin 이 토픽을 주고받으며 지연을 잴 때는 노트북 시계를 Orin 에 맞춘다(chrony). 맞추지 않았으면 서로 다른 PC 의 stamp 를 빼서 지연이라고 하지 않는다.
- 단계별 지연은 같은 PC 안에서 잰 값을 기준으로 한다.

## 2. 파라미터 버전

현장에서 바꾼 값과 녹화가 짝지어지지 않으면 비교가 무의미해집니다 (계획서 2장, 9.2절).

- 제어·판단 노드는 문자열 파라미터 `param_version` 을 선언하고, `ControlDebug.param_version` 처럼 디버그 메시지에 실어 발행한다. 그래야 녹화 파일에 버전이 남는다.
- 설정 파일(`config/*.yaml`)의 값을 바꿔 커밋할 때마다 그 파일의 `param_version` 을 올린다 (`v1` → `v2`). 커밋 메시지에도 버전을 적는다.
- 현장에서 `ros2 param set` 으로 바꿀 때는 차가 **멈춘 상태에서만** 바꾸고, `param_version` 도 같이 바꾼다 (예: `v3-field1`). 시험이 끝나면 쓸 값만 설정 파일에 옮겨 새 버전으로 커밋한다.
- `ros2 param set` 을 거부하는 노드(`./mad new control` 의 틀 등)는 차를 **멈춘 상태에서** 설정 파일의 값과 `param_version` 을 고치고 노드를 다시 띄운다.
- 녹화 이름의 마지막 칸은 파라미터 버전이다 (아래 3절).
- 파라미터를 파일 하나로 모을지(계획서의 `params_vX.yaml`), 패키지마다 둘지는 제어 팀이 K3·K4 단계에서 정한다 [미정]. 어느 쪽이든 위 규칙은 같다.

## 3. 녹화

`./mad record <이름>` 으로 녹화합니다 (자세한 사용법은 [INTEGRATION.md](INTEGRATION.md) 2단계).

- 이름: `장소_코스_속도_파라미터버전` (예: `school_loop_20kmh_v3`). 날짜·시각은 자동으로 앞에 붙는다 → `bags/20270301_101500_school_loop_20kmh_v3/`
- 녹화 토픽: `src/bringup/mad_bringup/config/record_topics.yaml`(공통 토픽 + 압축 영상·라이다 원시 패킷) + `fusion_inputs.yaml` 의 입력. 원본 영상·점군은 `--raw` 를 붙였을 때만 넣는다 (학습 데이터용 구간만).
- Orin 에서는 `MAD_BAG_DIR` 을 NVMe 폴더로 지정한다. `system_monitor` 가 그 폴더의 남은 용량을 `/system/status` 로 알리고, 100 GB 아래면 경고한다.
- 시험이 끝나면 녹화 파일과 주행 기록(아래 양식)을 팀 공유 드라이브로 옮기고 Orin 에서 지운다. git 에는 올리지 않는다.

### 주행 기록 양식

녹화 하나마다 한 줄을 남깁니다. 공유 드라이브의 같은 날짜 폴더에 `기록.md`(또는 시트)로 둡니다.

| 항목 | 예 |
|---|---|
| 녹화 이름 | `20270301_101500_school_loop_20kmh_v3` |
| 차량 | `xe26` / `scale5` |
| 장소·코스 | 학교 시험 코스 한 바퀴 |
| 목표 속도 | 20 km/h |
| 파라미터 버전 | v3 |
| 날씨·노면·조명 | 맑음, 마른 노면, 역광 구간 있음 |
| GPS 상태 | RTK Fixed 유지 / 건물 옆에서 Float |
| 결과 | 완주, 랩 타임 95 s |
| 문제 | 2번 곡선에서 바깥으로 밀림 |
| 다음 할 일 | 곡률 감속 계수 올려서 v4 |
| 기록한 사람 | |

## 4. 지표

실차와 시뮬레이션에 **같은 코드**(`src/tools/mad_metrics`)를 씁니다 (계획서 3장, 10장).

```bash
# 컨테이너 안에서
ros2 run mad_metrics mad_metrics bags/20270301_101500_school_loop_20kmh_v3 --vehicle xe26
# 구간별 지표 + 결과를 CSV 에 한 줄 추가 (실차·시뮬레이션을 같은 CSV 에 쌓아 비교)
ros2 run mad_metrics mad_metrics <녹화> --vehicle xe26 \
    --segments src/tools/mad_metrics/config/segments_example.yaml --path route.csv \
    --csv runs.csv --condition source=real --condition target_kmh=20
```

- `/control/debug`(ControlDebug)와 `/ego_state`(EgoState)를 읽는다. 둘 중 하나가 없으면 그 토픽으로 계산하는 지표만 비우고(NaN) 결과의 `missing_topics` 에 적는다. 둘 다 없으면 오류다.
- NaN·inf 는 빼고 계산하고, 그런 값이 든 메시지 수를 `nonfinite_samples` 에 적는다. `max_decel`·`jerk_rms` 는 속도가 0.5초보다 길게 NaN 이면 비운다.
- 위치(속도 적분이면 속도)를 0.5초보다 길게 모르면(메시지 누락·NaN) 그 표본 수를 `unlocated_samples` 에 적고, 그런 곳을 안에 두거나 바로 앞뒤에 닿은 구간은 `samples` 를 뺀 지표를 모두 비운 뒤 이름을 `incomplete_segments` 에 적는다. `--path` 가 없으면 긴 빈틈 뒤의 누적 거리를 알 수 없어 그 뒤는 모두 모르는 것으로 친다.
- 위치 기록의 처음보다 앞서거나 끝보다 뒤인 시각은 0.1초까지만 이어 쓰고, 그보다 벗어나면 위치를 모르는 것으로 친다.
- `header.stamp` 가 1초 넘게 되돌아가면(여러 주행이 섞인 녹화) 모든 지표를, 0 인 stamp 가 섞이면 시각이 필요한 지표와 구간 지표를 비우고 `time_problem` 에 적는다.
- **알아내지 못하는 것**: 1초 안에서 겹쳐 섞인 녹화(0.4초 어긋난 두 발행자에서 `steer_rate_max` 0.2 → 1.39, 두 제어 노드가 같은 시각으로 내면 `cte_rms` 0.07 → 0.357). 시각 순서대로 이어진 두 주행은 `time` 이 합쳐진다. 주행마다 따로 녹화한다.
- `--path` 가 없을 때 s 의 0 은 `/ego_state` 가 처음 나온 곳이다 (녹화 시작 지점이나 출발선이 아닐 수 있다).
- 비교는 시간이 아니라 경로 위치 s(출발선부터의 거리) 기준이다. `--path` 로 기준 경로(x, y 열 CSV)를 주면 차량 위치를 경로에 투영하고, 없으면 달린 누적 거리를 쓴다.
- 구간 파일은 코스마다 `segments_example.yaml` 을 복사해 만든다.
- 지표를 고치면 실차·시뮬레이션 결과를 모두 다시 계산한다.

## 5. 차량 제원

- 차량마다 `src/bringup/mad_bringup/config/vehicle/<차량>.yaml` 하나 (`scale5`, `xe26`). 1/5 스케일카와 실차는 파일을 나눈다 (계획서 6.3절).
- 실측하면 `null` 항목을 채운다. CarMaker 차량 모델(계획서 K2)도 이 파일의 값을 입력값으로 쓴다.
- 코드에서는 `mad_bringup.vehicle.load_vehicle("<차량>")` 으로 읽는다.
