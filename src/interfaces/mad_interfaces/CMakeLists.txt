cmake_minimum_required(VERSION 3.8)
project(mad_interfaces)

find_package(ament_cmake REQUIRED)
find_package(rosidl_default_generators REQUIRED)
find_package(std_msgs REQUIRED)
find_package(geometry_msgs REQUIRED)

# msg/ 의 파일을 모두 빌드한다. 새 메시지는 파일만 만들면 된다 (CONFIGURE_DEPENDS: 다음 빌드 때 새 파일을 찾는다).
# std_msgs, geometry_msgs 말고 다른 패키지의 타입을 쓰면 위의 find_package 와 아래 DEPENDENCIES, package.xml 에 추가한다.
file(GLOB msg_files RELATIVE "${CMAKE_CURRENT_SOURCE_DIR}" CONFIGURE_DEPENDS "msg/*.msg")
rosidl_generate_interfaces(${PROJECT_NAME}
  ${msg_files}
  DEPENDENCIES std_msgs geometry_msgs
)

ament_export_dependencies(rosidl_default_runtime)
ament_package()
