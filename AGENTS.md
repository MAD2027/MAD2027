# AI 코딩 도구 지침

이 저장소에서 일하는 모든 AI 코딩 도구(Claude Code, Codex 등)가 따르는 규칙이다. 본문은 `AGENTS.md` 하나에 있고, 같은 폴더의 `CLAUDE.md` 는 그 파일을 가리키는 심볼릭 링크다 (Codex 는 `AGENTS.md`, Claude Code 는 `CLAUDE.md` 만 자동으로 읽기 때문). 고칠 때는 `AGENTS.md` 만 고친다. `CLAUDE.md` 를 일반 파일로 바꾸거나 `@AGENTS.md` 불러오기로 바꾸지 않는다 (하위 폴더에서 시작하면 루트 규칙이 빠지는 것을 확인했다).
사람용 안내는 `README.md`, 융합·통합 절차는 `docs/INTEGRATION.md`, 팀 간 메시지 목록은 `docs/INTERFACES.md`.

## 팀 폴더별 지침
- `src/camera`, `src/gps`, `src/lidar`, `src/control`, `src/fusion` 에는 각각 `AGENTS.md`(본문)와 그 링크인 `CLAUDE.md` 가 있다. 그 폴더 안 파일에만 적용된다.
- 팀 지침은 이 파일의 규칙에 더하는 것이다. 다른 팀 폴더의 지침 파일을 고치지 않는다.
- 도구마다 읽는 방식이 다르다: Claude Code 는 그 폴더 파일을 읽을 때 자동으로 붙이고, Codex 는 시작한 폴더 기준으로만 읽는다. Codex 로 팀 폴더 파일을 고칠 때는 그 팀 폴더의 `AGENTS.md` 도 직접 읽는다.

## 프로젝트
- 자율주행 차량: ROS 2 Humble, Ubuntu 22.04, Python 3.10 (일부 C++), 아두이노
- 차량 연산 장치: Jetson AGX Orin (arm64, 컨테이너 없이 직접 설치). 개발: 노트북(x86)의 개발 컨테이너
- 팀 폴더: `src/camera`, `src/gps`, `src/lidar`, `src/control` + `firmware/`, `src/fusion`(4팀 공동). 새 폴더는 `./mad new <폴더> <패키지>` 로 자유롭게 추가한다
- 공용 코드에 폴더·패키지·토픽 목록을 적지 않는다. 각자 등록한다: 런치는 그 패키지 `package.xml` 의 `<mad_launch>`, 토픽은 `src/<폴더>/topics.yaml`, 패키지 틀은 `templates/presets/`
- 공용 영역: `src/interfaces`(팀 간 메시지), `src/bringup`(통합 런치·상태 감시·차량 제원), `src/sim`, `src/tools`(공통 지표), `templates/`(`./mad new` 의 틀), `docker/`, `orin/`, `.github/`, `mad`
- 시간·파라미터 버전·녹화·지표 규칙은 `docs/DATA_RULES.md`. 디버그·판단 메시지에는 `param_version` 을 싣는다.

## 명령은 `./mad` 하나
```bash
./mad dev               # 내 PC 터미널에서: 개발 컨테이너에 들어감 (노트북 전용)
./mad new <폴더> <패키지>  # 어디서나: 새 Python 패키지 만들기 (ros2 pkg create 대신 쓴다). 없던 폴더도 된다
./mad topic             # 어디서나: 폴더 사이의 토픽 목록. 추가는 ./mad topic add <폴더> <토픽> <타입>
./mad build [패키지]    # 컨테이너 안·Orin: 빌드 (패키지와 의존 패키지만)
./mad test [패키지]     # 빌드 후 테스트, 결과 요약
./mad run [이름]        # 전체 실행. 폴더나 패키지 이름을 적으면 그것만
./mad record [이름]     # 공통 토픽을 bags/ 에 mcap 으로 녹화
./mad check             # 어디서나: 런치 전 하드웨어 점검 (ROS 불필요)
./mad devices           # 내 PC 터미널·Orin: 센서 udev 고정 이름, 수신 버퍼, 권한 설치
```
- 빌드·테스트는 컨테이너 안이나 Orin 에서만 된다. 컨테이너 밖이면 사용자에게 `./mad dev` 로 들어가라고 알린다.
- 빌드·테스트를 실행할 수 없는 환경(클라우드 에이전트 등)이면 PR 의 "테스트 방법"에 실행하지 못했다고 적는다.

## 반드시 지킬 것
1. ROS 2 Humble API 만 쓴다. ROS1(`rospy`, `roscpp`, `catkin`) 금지. Python 은 `ament_python` + `rclpy`, C++ 은 `ament_cmake` + `rclcpp`.
2. 요청받은 팀 폴더 안에서만 고친다. 다른 팀 폴더와 공용 영역은 사용자가 명시적으로 요청할 때만 바꾼다.
3. 팀 간 메시지는 `src/interfaces/mad_interfaces/msg/` 에만 정의한다. 기존 필드는 삭제·이름 변경·타입 변경하지 않는다(추가만). 바꿔야 하면 코드보다 먼저 사용자에게 알린다. 토픽을 추가하면 `./mad topic add`, `topics.yaml` 을 고치면 `./mad topic sync` (`docs/INTERFACES.md` 의 표는 직접 고치지 않는다).
4. 의존성: apt/ROS 패키지는 그 패키지의 `package.xml`, pip 는 `requirements.txt` 에 `이름==버전`. `apt install`/`pip install` 을 직접 실행하고 끝내지 않는다 (노트북 이미지와 Orin 이 같은 두 파일을 쓴다).
5. 비밀값(API 키, 토큰, 비밀번호)을 코드·설정·로그·커밋에 쓰지 않는다. 환경 변수나 GitHub Secrets 로 받는다.
6. 하드코딩 대신 ROS 파라미터(`declare_parameter`)와 `config/*.yaml` 을 쓴다. 각 노드는 `/system/status` 에 `mad_interfaces/NodeStatus` 를 1Hz 이상 발행한다.
7. 좌표계와 시간: TF 는 `map` → `odom` → `base_link` → 센서(`camera_link`, `gps_link`, `lidar_link`, `imu_link`). 단위는 SI(m, rad, s). `header.frame_id` 를 채우고 `header.stamp` 는 센서 측정 시각을 넣는다. bag 재생 때는 `use_sim_time:=true`.
   `base_link` 는 뒷차축 좌우 중앙을 지면에 내린 점. 센서 장착 위치는 `src/bringup/mad_bringup/config/static_tf/<차량>.yaml`(`scale5`, `xe26`). USB 센서는 번호(`/dev/ttyACM0`) 대신 고정 이름(`/dev/gps`, `/dev/imu`, `/dev/camera`)을 쓴다.
   차를 실제로 움직이는 패키지는 `<mad_launch>` 에 `hardware="true"` 를 적는다. 재생·시뮬레이션·가짜 입력 때 바퀴가 돌지 않게 하는 안전 장치이므로 `false` 로 바꾸지 않는다.
8. 테스트를 지우거나 건너뛰게 만들어서 통과시키지 않는다.
9. 로그는 `self.get_logger()`, `print` 금지(스크립트 제외). 주석과 안내 문구는 한국어, 식별자는 영어.

## 융합 (`src/fusion`)
- 센서 팀 출력은 토픽으로만 받는다. 센서 팀 코드를 복사하지 않는다.
- 입력 목록은 `src/fusion/mad_fusion/config/fusion_inputs.yaml`. 다른 팀에 보내는 토픽이 생기거나 바뀌면 여기에 반영이 필요하다고 PR 에 적는다.
- 서로 다른 센서는 `header.stamp` 기준으로 맞추고, 좌표 변환은 `tf2_ros` 와 static TF(통합 런치)로 한다.
- 순수 로직은 ROS 의존 없는 모듈로 분리해 단위 테스트한다 (`mad_fusion/inputs.py` 참고).

## GitHub 작업 흐름: 이슈 → 브랜치 → PR → main
- 시작 전에 사용자에게 이슈 번호를 받는다. 없으면 이슈부터 만들게 한다.
- 브랜치 이름: `팀/짧은설명` (예: `camera/lane-info`). `main` 에 직접 커밋·푸시하지 않는다.
- 커밋 메시지: `<팀>: <무엇을 했는지> (#이슈)`. `git push --force` 를 쓰지 않는다.
- PR 은 `.github/pull_request_template.md` 를 채운다. 만들 수 있으면 Draft 로 만든다. CI("빌드·테스트")가 통과해야 병합된다.
- AI 는 PR 을 승인하거나 병합하지 않고, 자동 병합도 켜지 않는다.
