"""제어: 자차 상태 → 제어 디버그. 항목의 뜻은 templates/README.md."""

PRESET = {
    "IN_PKG": "mad_interfaces",
    "IN_TYPE": "EgoState",
    "IN_TOPIC": "/ego_state",
    "OUT_TYPE": "ControlDebug",
    "OUT_TOPIC": "/control/debug",
    "FRAME": "base_link",
    "RATE": "20.0",
    "OUT_PKG": "mad_interfaces",
    "DRIVER": [
        "보드 연결은 control_driver 가 맡으므로 추가할 것이 없다",
    ],
    "IMPORTS": [
        "import math",
    ],
    "SKIP_INPUT": '''        # NaN·inf 는 크기 비교를 모두 통과해 조향·속도 계산에 섞인다
        values = (msg.position.x, msg.position.y, msg.heading, msg.speed, msg.yaw_rate)
        if not all(math.isfinite(v) for v in values):
            self.skip_reason = "마지막으로 버린 상태: 숫자가 아닌 값(NaN·inf)"
            self.get_logger().warn(self.skip_reason, throttle_duration_sec=5.0)
            return None
''',
    "BAD_INPUTS": '''    "위치 x 가 inf": {"position": Point(x=math.inf)},
    "위치 y 가 NaN": {"position": Point(y=math.nan)},
    "헤딩이 NaN": {"heading": math.nan},
    "속도가 NaN": {"speed": math.nan},
    "속도가 -inf": {"speed": -math.inf},
    "요레이트가 NaN": {"yaw_rate": math.nan},
''',
    "BAD_IMPORTS": '''from geometry_msgs.msg import Point
''',
    "PV_IMPORT": '''
from rcl_interfaces.msg import SetParametersResult''',
    "PV_DEPEND": '''
  <depend>rcl_interfaces</depend>''',
    "PV_DECLARE": '''        self.param_version = self.declare_parameter("param_version", "v1").value
        self.add_on_set_parameters_callback(self.on_set_parameters)
''',
    "PV_METHOD": '''    def on_set_parameters(self, params) -> SetParametersResult:
        """ros2 param set 을 거부한다. 선언할 때(has_parameter 가 False)와 rclpy 의 use_sim_time 은 받는다."""
        if any(p.name != "use_sim_time" and self.has_parameter(p.name) for p in params):
            return SetParametersResult(successful=False, reason="실행 중에는 바꿀 수 없습니다. 설정 파일을 고쳐 다시 띄우세요")
        return SetParametersResult(successful=True)

''',
    "PV_FILL": '''        out.param_version = self.param_version
''',
    "PV_CONFIG": '''
    param_version: "v1"          # 값을 바꿔 커밋할 때마다 올린다 (docs/DATA_RULES.md)''',
    "PV_TEST": '''

def test_param_version_is_published_and_set_is_rejected(node):
    assert "param_version:" in (PKG / "config" / "@TEAM@.yaml").read_text(encoding="utf-8")
    other = type(node)(parameter_overrides=[Parameter("param_version", value="v7-test")])
    try:
        for name in ("param_version", "frame_id"):
            assert not other.set_parameters([Parameter(name, value="changed")])[0].successful
        assert other.set_parameters([Parameter("use_sim_time", value=False)])[0].successful
        assert other.process(other.make_fake_input()).param_version == "v7-test"
    finally:
        other.destroy_node()
''',
    "HARDWARE": "true",
}
