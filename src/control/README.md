# src/control

`control` 팀의 ROS 2 패키지를 이 폴더 아래에 둡니다.

새 패키지 만들기 (컨테이너 안에서):

```bash
cd src/control
ros2 pkg create <패키지이름> --build-type ament_python --license Apache-2.0 --dependencies rclpy mad_interfaces   # C++ 은 ament_cmake, rclcpp
cd ../..
./mad build <패키지이름>
```
