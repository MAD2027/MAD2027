# src/control 지침 (제어 팀)

이 지침은 `src/control` 안 파일에만 적용된다. 루트 `AGENTS.md` 의 규칙에 더하는 것이다.

- 고치는 범위는 `src/control` 안으로 한정한다. 다른 팀 폴더와 공용 영역(`src/interfaces`, `src/bringup`, `src/sim`, `src/tools`, `docker/`, `.github/`, `mad`)은 사용자가 명시적으로 요청할 때만 바꾼다.
- 다른 팀 코드는 복사하지 않는다. 팀 간 데이터는 `mad_interfaces` 메시지와 토픽으로만 주고받는다 (`docs/INTERFACES.md`).
- 새 패키지는 `src/control/<패키지이름>/` 에 만든다 (`src/control/README.md` 참고). 패키지 이름에 팀 이름을 붙여 다른 팀과 겹치지 않게 한다.
- 토픽을 새로 내보내거나 바꾸면 PR 에 적고, `src/fusion/mad_fusion/config/fusion_inputs.yaml` 반영이 필요한지 적는다.
- 실차·바퀴가 도는 시험은 안전이 우선이다. 속도 상한, 가속 제한, 명령 타임아웃(`cmd_timeout_sec`), 보드 워치독을 약하게 바꾸는 수정은 사용자에게 먼저 알린다 (`src/control/README.md` 의 "안전 장치").
- 스케치(`firmware/arduino/scale5_controller`)를 바꾸면 `control_driver/protocol.py` 와 `PROTOCOL_VERSION` 을 같이 올린다. `firmware/` 는 제어 팀이 맡는 영역이다.
