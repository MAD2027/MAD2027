# src/sim

시뮬레이터 연동 패키지(`mad_sim`)를 둡니다. 지금은 빈 패키지입니다.

시뮬레이터가 정해지면 여기에 시뮬레이터 ↔ ROS 2 연결 노드와 `launch/sim.launch.py` 를 만들고,
`./mad run sim` 으로 실행할 수 있도록 `mad_bringup/launch/sim.launch.py` 에서 포함합니다.
시뮬레이터도 실제 차량과 같은 토픽·메시지(docs/INTERFACES.md)를 쓰도록 맞춥니다.
