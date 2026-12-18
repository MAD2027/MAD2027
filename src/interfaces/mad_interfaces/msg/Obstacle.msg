# [초안] ObstacleArray 의 객체 하나 (41번 계획서 2.1절). 좌표는 ObstacleArray.header.frame_id 기준

uint32 id                    # 추적 ID (추적하지 않으면 0)
geometry_msgs/Point position # 객체 중심 [m]
geometry_msgs/Vector3 size   # 길이(x)·폭(y)·높이(z) [m]
geometry_msgs/Vector3 velocity  # 속도 [m/s] (velocity_valid 일 때만 의미 있음)
bool velocity_valid          # 추적으로 속도를 추정했는지
bool on_path                 # 주행 경로 위에 있는지
