"""GPS: NMEA 문장 → 수신 품질. 항목의 뜻은 templates/README.md."""

PRESET = {
    "IN_PKG": "nmea_msgs",
    "IN_TYPE": "Sentence",
    "IN_TOPIC": "/gps/nmea_sentence",
    "OUT_TYPE": "GpsQuality",
    "OUT_TOPIC": "/gps/quality",
    "FRAME": "gps_link",
    "RATE": "5.0",
    "OUT_PKG": "mad_interfaces",
    "DRIVER": [
        'Node(package="mad_bringup", executable="nmea_reader", parameters=[{"port": "/dev/gps"}], condition=real_sensor),',
        'Node(package="nmea_navsat_driver", executable="nmea_topic_driver", condition=real_sensor,',
        '     remappings=[("nmea_sentence", "/gps/nmea_sentence"), ("fix", "/gps/fix"), ("vel", "/gps/vel")]),',
    ],
    "IMPORTS": [
        "from mad_bringup.hwcheck import parse_gga",
    ],
    "SKIP_INPUT": '''        # 수신기는 GGA 말고도 여러 문장을 보낸다. 값은 mad_bringup.hwcheck.parse_gga 로 읽을 수 있다
        # (체크섬이 틀리면 None. package.xml 의 mad_bringup 의존성은 틀에 이미 있다)
        if not msg.sentence.split(",")[0].endswith("GGA"):
            return None
        gga = parse_gga(msg.sentence)  # (Fix 상태, 위성 수, HDOP). 체크섬이 틀리거나 잘렸으면 None
        if gga is None or not 0 <= gga[1] <= 255:  # 위성 수가 uint8 필드를 넘으면 노드가 죽는다
            self.skip_reason = "마지막으로 버린 문장: 깨진 GGA"
            self.get_logger().warn(self.skip_reason, throttle_duration_sec=5.0)
            return None
''',
    "FAKE_INPUT": '''        # 6번째 칸(4)이 Fix 상태(4=RTK Fixed). 값을 바꾸면 * 뒤 체크섬도 바꿔야 한다 (5=Float 이면 *43)
        msg.sentence = "$GPGGA,123519,4807.038,N,01131.000,E,4,08,0.9,545.4,M,46.9,M,,*42"
''',
    "BAD_INPUTS": '''    "빈 문장": {"sentence": ""},
    "이름만 있는 GGA": {"sentence": "$GPGGA"},
    "체크섬이 틀림": {"sentence": "$GPGGA,123519,4807.038,N,01131.000,E,4,08,0.9,545.4,M,46.9,M,,*00"},
    "위성 수 999": {"sentence": "$GPGGA,123519,4807.038,N,01131.000,E,4,999,0.9,545.4,M,46.9,M,,*73"},
''',
    "GOOD_INPUT_TEST": '''

def test_no_fix_sentence_is_still_published(node):
    """Fix 를 못 잡은 것은 깨진 문장이 아니다. 버리지 말고 "Fix 없음" 을 알려야 한다."""
    msg = node.make_fake_input()
    msg.sentence = "$GPGGA,123519,,,,,0,00,,,M,,M,,*6B"
    assert node.process(msg) is not None
''',
}
