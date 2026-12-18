cmake_minimum_required(VERSION 3.8)
project(mad_interfaces)

find_package(ament_cmake REQUIRED)
find_package(rosidl_default_generators REQUIRED)
find_package(std_msgs REQUIRED)
find_package(geometry_msgs REQUIRED)

# 새 메시지를 추가하면 여기에도 등록한다.
rosidl_generate_interfaces(${PROJECT_NAME}
  "msg/NodeStatus.msg"
  # 41번 계획서 2.1절 공용 메시지 (초안)
  "msg/LaneInfo.msg"
  "msg/TrafficLight.msg"
  "msg/Obstacle.msg"
  "msg/ObstacleArray.msg"
  "msg/GpsQuality.msg"
  "msg/EgoState.msg"
  "msg/BehaviorState.msg"
  "msg/ControlDebug.msg"
  "msg/StopLine.msg"
  "msg/ReferencePoint.msg"
  "msg/ReferencePath.msg"
  "msg/VehicleState.msg"
  DEPENDENCIES std_msgs geometry_msgs
)

ament_export_dependencies(rosidl_default_runtime)
ament_package()
