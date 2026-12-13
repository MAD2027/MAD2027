# [초안] GPS 팀 → 융합·제어·앱. 차량 상태 (41번 계획서 2.1절)
# header.frame_id = map

std_msgs/Header header
geometry_msgs/Point position # map 좌표 위치 [m] (base_link 원점)
float64 heading              # 헤딩 [rad], map 의 x 축에서 반시계 방향 +
float32 speed                # 속도 [m/s]
float32 yaw_rate             # 요레이트 [rad/s], 반시계 +
bool dead_reckoning          # GPS 없이 추측 항법(DR)으로 낸 값인지
