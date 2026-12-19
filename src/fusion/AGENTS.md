# src/fusion 지침 (융합, 4팀 공동)

이 지침은 `src/fusion` 안 파일에만 적용된다. 루트 `AGENTS.md` 의 규칙에 더하는 것이다.

- 4팀 공동 영역이다. 고치는 범위는 `src/fusion` 안으로 한정하고, 센서 팀 폴더(`src/camera|gps|lidar|control`)는 사용자가 명시적으로 요청할 때만 바꾼다.
- 센서 팀 출력은 토픽으로만 받는다. 센서 팀 코드를 복사하지 않는다.
- 입력 목록은 `mad_fusion/config/fusion_inputs.yaml`. 서로 다른 센서는 `header.stamp` 기준으로 맞추고, 좌표 변환은 `tf2_ros` 와 static TF 로 한다.
- 순수 로직은 ROS 의존 없는 모듈로 분리해 단위 테스트한다 (`mad_fusion/inputs.py` 참고).
