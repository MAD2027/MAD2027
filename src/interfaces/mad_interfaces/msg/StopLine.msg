# [초안] 카메라 팀 → 융합(판단)·앱. 정지선 인지 결과 (41번 계획서 4.6절, 2026 정지선 3초 정지 미션)
# header.frame_id = base_link, header.stamp = 영상 촬영 시각

std_msgs/Header header
bool detected                # 정지선 검출 여부
float32 distance             # base_link(뒷차축) 에서 정지선까지 앞쪽 거리 [m], 검출 못 하면 NaN
float32 angle                # 차량 진행 방향 대비 정지선 기울기 [rad], 수직이면 0
float32 confidence           # 신뢰도 0~1
uint32 detected_frames       # 연속 검출한 프레임 수
