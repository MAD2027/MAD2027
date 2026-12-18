# [초안] GPS 팀 → 융합(경로 가중치)·앱. GPS 품질 (41번 계획서 2.1절)

uint8 NO_FIX=0
uint8 SPS=1
uint8 DGPS=2
uint8 RTK_FLOAT=3
uint8 RTK_FIXED=4

std_msgs/Header header
uint8 fix_type               # 위 상수 중 하나 (클수록 좋음)
float32 horizontal_sigma     # 수평 오차 추정 σ [m]
float32 fix_age              # 마지막 원시 fix 이후 지난 시간 [s]
float32 rtk_fixed_ratio      # 최근 10 s 동안 RTK Fixed 비율 0~1
uint8 num_satellites         # 사용 위성 수 (앱 GPS 패널, 41번 계획서 9.1절)
float32 hdop                 # 수평 정밀도 저하율 HDOP (작을수록 좋음, 안테나 이상 판단, GPS 백서 4.2절)
