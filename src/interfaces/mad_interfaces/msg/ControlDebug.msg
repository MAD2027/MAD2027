# [초안] 제어 팀 → 앱·비교 도구. 제어 디버그 (41번 계획서 2.1절)
# 조향각은 도로휠 기준 [rad], 왼쪽 +

std_msgs/Header header
float32 target_steering      # 목표 조향각 [rad]
float32 actual_steering      # 실제 조향각 [rad] (조향각 센서)
float32 target_speed         # 목표 속도 [m/s]
float32 actual_speed         # 실제 속도 [m/s]
float32 lateral_error        # 횡오차 [m]
float32 heading_error        # 헤딩 오차 [rad]
float32 lookahead_distance   # 전방 주시 거리 [m]
geometry_msgs/Point target_point  # 목표점 (base_link 기준, m)
float32 steering_feedforward # 조향 피드포워드 성분 [rad]
float32 steering_feedback    # 조향 피드백 성분 [rad]
string param_version         # 파라미터 버전 (예: v3)
