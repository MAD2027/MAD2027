"""범용: 프리셋이 없는 폴더에 쓴다. 표준 메시지(PointStamped)를 받아 같은 메시지를 낸다. 항목의 뜻은 templates/README.md."""

PRESET = {
    "IN_PKG": "geometry_msgs",
    "IN_TYPE": "PointStamped",
    "IN_TOPIC": "/@PACKAGE@/input",
    "OUT_PKG": "geometry_msgs",
    "OUT_TYPE": "PointStamped",
    "OUT_TOPIC": "/@PACKAGE@/output",
    "FRAME": "base_link",
    "RATE": "10.0",
    "DRIVER": ["받을 센서 드라이버가 있으면 Node(...) 로 추가한다 (condition=real_sensor)"],
    "IMPORTS": ["import math"],
    "SKIP_INPUT": '''        # NaN·inf 는 크기 비교를 모두 통과해 계산에 섞인다. 입력 메시지를 바꾸면 이 조건과 BAD_INPUTS(시험)도 함께 바꾼다
        if not all(math.isfinite(v) for v in (msg.point.x, msg.point.y, msg.point.z)):
            self.skip_reason = "마지막으로 버린 입력: 숫자가 아닌 값(NaN·inf)"
            self.get_logger().warn(self.skip_reason, throttle_duration_sec=5.0)
            return None
''',
    "BAD_INPUTS": '''    "x 가 NaN": {"point": Point(x=math.nan)},
    "y 가 inf": {"point": Point(y=math.inf)},
    "z 가 -inf": {"point": Point(z=-math.inf)},
''',
    "BAD_IMPORTS": "from geometry_msgs.msg import Point\n",
}
