# [초안] ReferencePath 의 경로점 하나 (41번 계획서 4.3절 G5, 4.4절 K4, 4.5절)
# 좌표는 ReferencePath.header.frame_id 기준 (보통 map)

uint8 ZONE_NORMAL=0
uint8 ZONE_SCHOOL=1          # 어린이보호구역 (2026 예선 30 km/h 이하)
uint8 ZONE_SIGNAL_APPROACH=2 # 신호 접근
uint8 ZONE_INTERSECTION=3    # 교차로 회전
uint8 ZONE_STOP_LINE=4       # 정지선 앞
uint8 ZONE_PARKING=5         # 주차

geometry_msgs/Point position # 경로점 [m]
float32 heading              # 경로 방향 [rad], frame 의 x 축에서 반시계 +
float32 curvature            # 곡률 [1/m], 왼쪽으로 굽으면 +
float32 s                    # 경로 시작점부터의 거리 [m] (지표 비교의 기준 위치)
float32 speed_limit          # 구간 속도 제한 [m/s] (규정·미션). 없으면 NaN
float32 target_speed         # 계획 속도 [m/s] (곡률·횡가속도 한계·속도 제한 반영). 계획 전이면 NaN
uint8 zone                   # 위 ZONE_ 상수
