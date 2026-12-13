# [초안] 카메라 팀 → 융합(판단)·앱. 신호등 인지 결과 (41번 계획서 2.1절)

uint8 UNKNOWN=0
uint8 RED=1
uint8 YELLOW=2
uint8 GREEN=3

std_msgs/Header header
uint8 state                  # 위 상수 중 하나
bool left_arrow              # 좌회전 화살표 점등 여부 (적색·녹색과 함께 켜질 수 있음)
float32 confidence           # 신뢰도 0~1
float32 distance             # 신호등까지 추정 거리 [m], 모르면 NaN
uint32 detected_frames       # 같은 상태로 연속 검출한 프레임 수
