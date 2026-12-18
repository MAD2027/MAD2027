# [초안] 경로 (41번 계획서 4.3절 G5, 4.5절)
#   /gps/route              GPS 팀 → 융합·앱. 매핑한 경로 (한 번 발행 + 바뀔 때, transient_local)
#   /planning/reference_path 융합(판단) → 제어·앱. 기준 경로 = w·GPS + (1−w)·차선, 차량 앞 일정 거리만
# header.frame_id = map, header.stamp = 이 경로를 만든 입력의 측정 시각

uint8 SOURCE_GPS=0
uint8 SOURCE_LANE=1
uint8 SOURCE_BLENDED=2

std_msgs/Header header
ReferencePoint[] points      # 가까운 점부터 (경로 전체면 출발점부터)
uint8 source                 # 위 SOURCE_ 상수
float32 gps_weight           # 섞을 때 쓴 w (0~1). source 가 GPS 면 1, LANE 이면 0
string route_id              # 경로 파일 이름·버전 (예: kcity_qual_v2). 지표 비교에서 같은 경로인지 확인
