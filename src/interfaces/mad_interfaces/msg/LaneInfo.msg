# [초안] 카메라 팀 → 융합·제어·앱. 차선 인지 결과 (41번 계획서 2.1절)
# header.frame_id = base_link, header.stamp = 영상 촬영 시각

std_msgs/Header header
geometry_msgs/Point[] path   # 차선 중심 경로점 (base_link 기준, m, 가까운 점부터)
float32 curvature            # 곡률 [1/m], 왼쪽으로 굽으면 +
float32 lateral_error        # 횡오차 [m], 차량이 차선 중심보다 왼쪽이면 +
float32 heading_error        # 헤딩 오차 [rad], 차량이 차선 방향보다 왼쪽을 보면 +
bool left_detected           # 왼쪽 차선 검출 여부
bool right_detected          # 오른쪽 차선 검출 여부
float32 confidence           # 신뢰도 0~1
