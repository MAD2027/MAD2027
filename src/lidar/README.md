# src/lidar

`lidar` 팀의 ROS 2 패키지를 이 폴더 아래에 둡니다.

새 패키지 만들기 (`./mad new` 가 노드·런치·설정·테스트를 만들어 준다):

```bash
./mad new lidar lidar_obstacle      # 패키지 이름은 lidar_기능
./mad test lidar_obstacle
```

고칠 곳과 노드를 추가하는 방법, C++ 패키지는 루트 [README](../../README.md) 3장 "새 패키지 만들기" 를 본다.

## 센서 좌표 → base_link

`/ouster/points` 는 센서 좌표계 값이고 결과(`/lidar/obstacles`)는 `base_link` 기준이다. 그래서 `./mad new lidar` 로 만든 노드는
입력의 `frame_id` 가 결과 `frame_id` 와 다르면 버리고 경고한다. 실제 센서를 쓰려면 그 `if` 를 아래처럼 바꾼다.
`do_transform_cloud` 는 점 뒤에 빈 바이트가 있는 점군(Ouster 형식 등)에서 `AssertionError` 를 내므로 점 배열만 옮긴다.

```python
# 노드 파일 위쪽
from rclpy.time import Time
from tf2_ros import Buffer, TransformException, TransformListener
from tf2_sensor_msgs.tf2_sensor_msgs import transform_points

# __init__ 안
self.tf_buffer = Buffer()
self.tf_listener = TransformListener(self.tf_buffer, self)

# process() 안. 틀의 좌표계 if 를 아래로 바꾼다. 틀은 그 위에서 쓸 수 있는 점만 xyz (N×3, 센서 좌표) 에 담아 둔다
if msg.header.frame_id != self.frame_id:
    try:
        transform = self.tf_buffer.lookup_transform(self.frame_id, msg.header.frame_id, Time())
    except TransformException as e:
        self.get_logger().warn(f"좌표 변환을 몰라 버립니다: {e}", throttle_duration_sec=5.0)
        return None
    xyz = transform_points(xyz, transform.transform)
# 여기부터 xyz 는 base_link 좌표의 N×3 배열
```

`package.xml` 에는 `tf2_ros`, `tf2_sensor_msgs` 를 `<exec_depend>` 로 추가한다 (`sensor_msgs_py`, `python3-numpy` 는 `./mad new` 가 넣어 둔다. 직접 만든 패키지면 함께 추가).
변환은 통합 런치의 static TF(`src/bringup/mad_bringup/config/static_tf/<차량>.yaml`)에서 온다. 팀 런치만 띄우면 TF 가 없어 버려진다.
새 패키지는 `src/bringup/mad_bringup/launch/system.launch.py` 의 `TEAM_LAUNCHES` 에 등록해야 `./mad run` 으로 함께 뜬다.
코드를 바꾸고 통합 런치를 띄워도 아래 두 가지가 맞지 않으면 결과가 나오지 않는다.

- **장착 위치**: 기본 차량 `scale5` 의 파일은 비어 있다(`static_transforms: []`). 라이다 장착 위치를 실측해 `base_link` → `lidar_link` 를 먼저 채운다.
- **좌표계 연결**: 점군의 `frame_id` 가 `lidar_link` 이거나 TF 로 `lidar_link` 에 이어져 있어야 한다. 드라이버가 `os_lidar` 같은 다른 이름으로
  보내고 둘을 잇는 TF 가 없으면 버려진다.

점군의 `frame_id` 는 `ros2 topic echo --once --field header.frame_id /ouster/points`, 연결은
`ros2 run tf2_ros tf2_echo base_link <그 frame_id>` 로 확인한다.
