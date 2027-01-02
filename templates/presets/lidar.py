"""라이다: 점군 → 장애물 목록. 항목의 뜻은 templates/README.md."""

PRESET = {
    "IN_PKG": "sensor_msgs",
    "IN_TYPE": "PointCloud2",
    "IN_TOPIC": "/ouster/points",
    "OUT_TYPE": "ObstacleArray",
    "OUT_TOPIC": "/lidar/obstacles",
    "FRAME": "base_link",
    "RATE": "20.0",
    "OUT_PKG": "mad_interfaces",
    "DRIVER": [
        "ouster_ros 의 driver.launch.py 를 IncludeLaunchDescription 으로 추가 (condition=real_sensor)",
    ],
    "IMPORTS": [
        "import numpy as np",
        "from sensor_msgs_py import point_cloud2",
    ],
    "DEPENDS": [
        "python3-numpy",
        "sensor_msgs_py",
    ],
    "SKIP_INPUT": '''        # 점을 먼저 읽어 쓸 수 있는 것만 xyz (N×3) 에 담는다. 좌표 변환은 이 아래에서 하므로 다시 읽어 덮어쓰지 않는다
        if msg.height > 1 and msg.row_step != msg.width * msg.point_step:  # read_points 는 row_step 을 보지 않는다
            self.skip_reason = "마지막으로 버린 점군: 줄 끝에 여백이 있음"
            self.get_logger().warn(self.skip_reason, throttle_duration_sec=5.0)
            return None
        try:
            points = point_cloud2.read_points(msg, field_names=("x", "y", "z"))
            xyz = np.stack([points["x"], points["y"], points["z"]], axis=1).astype(float)
        except (AssertionError, KeyError, TypeError, ValueError):  # x, y, z 필드가 없거나 data 가 잘림
            xyz = np.empty((0, 3))
        # NaN·inf 와 (0,0,0)은 반사가 없는 점이라 뺀다. 하나도 안 남으면 "장애물 0개" 가 아니라 센서 고장이므로 버린다
        xyz = xyz[np.isfinite(xyz).all(axis=1) & (xyz != 0).any(axis=1)]
        if not len(xyz):
            self.skip_reason = "마지막으로 버린 점군: 쓸 수 있는 점이 없음"
            self.get_logger().warn(self.skip_reason, throttle_duration_sec=5.0)
            return None
        # xyz 는 아직 센서 좌표계 값이다. 옮기지 않고 frame_id 만 바꾸면 조용히 틀린 결과가 나가므로 버린다
        # 쓰려면 이 if 를 xyz 의 tf2 변환으로 바꾼다 (src/lidar/README.md "센서 좌표 → base_link")
        if msg.header.frame_id != self.frame_id:
            self.skip_reason = f"마지막으로 버린 점군: {msg.header.frame_id!r} 좌표"  # /system/status 문구에 붙인다
            self.get_logger().warn(
                f"점군이 {msg.header.frame_id!r} 좌표라 버립니다. {self.frame_id!r} 로 변환하는 코드가 필요합니다 "
                "(src/lidar/README.md)", throttle_duration_sec=5.0)
            return None
''',
    "FAKE_INPUT": '''        msg.header.frame_id = self.frame_id  # 가짜 점은 처음부터 결과 좌표계 값으로 만든다
        msg = point_cloud2.create_cloud_xyz32(msg.header, [(5.0, 0.0, 0.5)])  # 앞 5 m 의 점 하나
''',
    "BAD_INPUTS": '''    "점 0개": {"width": 0, "row_step": 0, "data": b""},
    "data 가 잘림": {"data": b"\\0"},
    "x, y, z 필드 없음": {"fields": []},
    "모든 점이 NaN": {"data": struct.pack("<fff", math.nan, math.nan, math.nan)},
    "모든 점이 inf": {"data": struct.pack("<fff", math.inf, 0.0, 0.0)},
    "모든 점이 (0,0,0)": {"data": bytes(12)},
    "줄 끝에 여백": {"height": 2, "row_step": 16, "data": struct.pack("<fff4x", 5.0, 0.0, 0.5) * 2},
    "다른 좌표계": {"header": Header(frame_id="os_lidar")},
''',
    "BAD_STDLIB": '''import struct
''',
    "BAD_IMPORTS": '''from std_msgs.msg import Header
''',
    "GOOD_INPUT_TEST": '''

def test_cloud_with_some_nan_points_is_published(node):
    """반사가 없는 점은 NaN 으로 올 수 있다. 쓸 점이 하나라도 있으면 점군을 버리지 않는다."""
    msg = node.make_fake_input()
    msg.width, msg.row_step = 2, 2 * msg.point_step
    msg.data = struct.pack("<ffffff", math.nan, math.nan, math.nan, 5.0, 0.0, 0.5)
    assert node.process(msg) is not None
''',
    "EXTRA_TEST": '''def test_other_frame_is_not_published(node):
    msg = node.make_fake_input()
    msg.header.frame_id = "os_lidar"  # 변환(TF)을 모르는 센서 좌표
    assert node.process(msg) is None


''',
}
