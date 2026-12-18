# [초안] control_driver(아두이노) → 제어·GPS·앱·비교 도구. 액추에이터 피드백 (41번 계획서 4.4절 K1·K7, 7장 H1~H3)
# header.frame_id = base_link, header.stamp = 보드가 측정한 값을 받은 시각
# 측정하지 못하는 값(예: 1/5 카의 조향각 센서)은 NaN

std_msgs/Header header
float32 steering_angle       # 실제 도로휠 조향각 [rad], 왼쪽 + (조향각 센서 SAS-001 값을 링크비로 환산)
float32 steering_sensor_angle # 조향각 센서 원래 값 [rad] (환산 전, 링크비 검증용)
float32 wheel_speed          # 바퀴(엔코더) 속도 [m/s]
float32 brake_pressure       # 제동 압력 [Pa] (Euro-XPD)
float32 drive_command        # 보드가 실제로 내보낸 구동 명령 (정규화 -1~1, 후진 -)
float32 steering_command     # 보드가 실제로 내보낸 조향 명령 [rad] (제한 적용 후)
bool watchdog                # 명령이 끊겨 보드가 스스로 정지시킨 상태
bool estop                   # 비상정지(하드웨어) 눌림
bool autonomous              # 자율주행 허용 상태 (수동 전환 스위치가 있으면 그 값)
