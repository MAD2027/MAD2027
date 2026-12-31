# src/lidar 지침 (라이다 팀)

이 지침은 `src/lidar` 안 파일에만 적용된다. 루트 `AGENTS.md` 의 규칙에 더하는 것이다.

- 고치는 범위는 `src/lidar` 안으로 한정한다. 다른 팀 폴더와 공용 영역(`src/interfaces`, `src/bringup`, `src/sim`, `src/tools`, `docker/`, `.github/`, `mad`)은 사용자가 명시적으로 요청할 때만 바꾼다.
- 다른 팀 코드는 복사하지 않는다. 팀 간 데이터는 `mad_interfaces` 메시지와 토픽으로만 주고받는다 (`docs/INTERFACES.md`).
- 새 패키지는 `src/lidar/<패키지이름>/` 에 만든다 (`src/lidar/README.md` 참고). 패키지 이름에 팀 이름을 붙여 다른 팀과 겹치지 않게 한다.
- 토픽을 새로 내보내거나 바꾸면 PR 에 적고, `src/fusion/mad_fusion/config/fusion_inputs.yaml` 반영이 필요한지 적는다.
- 점 좌표를 `base_link` 로 변환(tf2)하지 않은 채 결과의 `frame_id` 만 `base_link` 로 적지 않는다. 변환할 수 없으면 발행하지 않는다 (`src/lidar/README.md`).
