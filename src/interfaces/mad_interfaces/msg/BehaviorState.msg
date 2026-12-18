# [초안] 융합(판단) → 제어·앱. 판단 상태 (41번 계획서 2.1절, 4.5절)

uint8 DRIVE=0                # 주행
uint8 SIGNAL_APPROACH=1      # 신호 접근
uint8 SIGNAL_WAIT=2          # 신호 대기
uint8 STOP_LINE_STOP=3       # 정지선 정지 (3초 정지 포함)
uint8 AVOID=4                # 장애물 회피
uint8 STOP=5                 # 정지 (장애물, 안전 장치 등)
uint8 PARKING=6              # 주차

std_msgs/Header header
uint8 state                  # 위 상수 중 하나
float32 gps_weight           # 경로 출처 가중치 w (기준 경로 = w·GPS + (1−w)·차선), 0~1
float32 target_speed         # 목표 속도 [m/s]
string reason                # 마지막 상태 전이 사유 (앱 표시용)
float32 path_divergence      # GPS 경로와 차선 경로 사이 횡거리 [m] (차선 경로가 없으면 NaN, 계획서 4.5절)
bool divergence_warning      # 어긋남이 기준(예: 0.5 m)을 넘어 감속 중인지 (앱 경고)
