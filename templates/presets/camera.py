"""카메라: 영상 → 차선. 항목의 뜻은 templates/README.md."""

PRESET = {
    "IN_PKG": "sensor_msgs",
    "IN_TYPE": "Image",
    "IN_TOPIC": "/camera/image_raw",
    "OUT_TYPE": "LaneInfo",
    "OUT_TOPIC": "/camera/lane_info",
    "FRAME": "base_link",
    "RATE": "30.0",
    "OUT_PKG": "mad_interfaces",
    "DRIVER": [
        'Node(package="usb_cam", executable="usb_cam_node_exe", namespace="camera",',
        '     parameters=[{"video_device": "/dev/camera", "frame_id": "camera_link"}], condition=real_sensor),',
    ],
    "SKIP_INPUT": '''        # 크기가 0 이거나 data 가 모자란 영상 (영상 형식별 step 은 지원할 형식을 정한 뒤 더 엄격히 본다)
        if msg.width == 0 or msg.height == 0 or msg.step < msg.width or len(msg.data) < msg.step * msg.height:
            self.skip_reason = "마지막으로 버린 영상: 크기나 data 길이가 맞지 않음"
            self.get_logger().warn(self.skip_reason, throttle_duration_sec=5.0)
            return None
''',
    "FAKE_INPUT": '''        msg.encoding, msg.width, msg.height, msg.step = "mono8", 4, 2, 4  # 가장 작은 4x2 검은 영상
        msg.data = bytes(msg.step * msg.height)
''',
    "BAD_INPUTS": '''    "빈 영상": {"width": 0, "height": 0, "step": 0, "data": b""},
    "폭 0": {"width": 0},
    "높이 0": {"height": 0},
    "step 0": {"step": 0},
    "data 가 잘림": {"data": b"\\0"},
''',
}
