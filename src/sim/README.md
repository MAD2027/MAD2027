# src/sim

시뮬레이터(CarMaker) 연동 패키지 `mad_sim` 입니다 (41번 계획서 5장, 7장). 공용 영역입니다.

```bash
./mad run system source:=sim     # 센서·차량 거동 모두 시뮬레이터. 제어 명령(/control/cmd)도 시뮬레이터가 받는다
./mad run system source:=hil     # 센서는 시뮬레이터, 조향·구동·제동은 실물 (차를 띄우고, 계획서 7.3절 안전 조건)
```

- 시뮬레이터는 실차 드라이버와 **같은 토픽 이름·메시지**로 발행한다. 목록은 `mad_sim/config/sim_topics.yaml` 이고, `stage`(계획서 5.3절 연동 순서 1~3)로 단계별로 늘린다.
- 노이즈·5 Hz 갱신·RTK 품질 열화·지연은 시뮬레이터가 아니라 ROS 노드에서 더한다 (계획서 4.3절 G4, 5.1절).
- 지금 `sim_bridge` 는 뼈대다. 시뮬레이터에 연결하지 않고 맡을 토픽을 로그로 알린 뒤 `/system/status` 에 "미연결"(WARN)을 보고한다. CarMaker 연동(CMRosIF, 카메라·라이다는 RSDS)은 여기에 채운다.
- CarMaker 는 OMEN(Ubuntu)에서 돌리고 Orin 과는 유선 이더넷으로 연결한다. 보유 버전·RSI 라이선스·실시간 실행 보장은 [확인 필요].
