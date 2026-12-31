"""새 팀 패키지 만들기 (./mad new). ROS 없이 표준 라이브러리만 쓰므로 어디서나 실행된다.

  ./mad new camera camera_lane     # src/camera/camera_lane/ 생성

templates/python_package/ 의 *.tmpl 을 복사하면서 @이름@ 을 팀별 값으로 바꾼다.
만든 패키지는 고치지 않아도 빌드·테스트·실행된다 (CI 가 팀마다 만들어서 확인한다).
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

TEMPLATE = Path(__file__).resolve().parent / "python_package"
REPO = TEMPLATE.parent.parent

# 팀별 대표 입력 → 출력 (docs/INTERFACES.md). 다른 토픽을 쓰면 만든 뒤 config 와 노드에서 바꾼다.
TEAMS = {
    "camera": {
        "IN_PKG": "sensor_msgs", "IN_TYPE": "Image", "IN_TOPIC": "/camera/image_raw",
        "OUT_TYPE": "LaneInfo", "OUT_TOPIC": "/camera/lane_info", "FRAME": "base_link", "RATE": "30.0",
    },
    "gps": {
        "IN_PKG": "nmea_msgs", "IN_TYPE": "Sentence", "IN_TOPIC": "/gps/nmea_sentence",
        "OUT_TYPE": "GpsQuality", "OUT_TOPIC": "/gps/quality", "FRAME": "gps_link", "RATE": "5.0",
    },
    "lidar": {
        "IN_PKG": "sensor_msgs", "IN_TYPE": "PointCloud2", "IN_TOPIC": "/ouster/points",
        "OUT_TYPE": "ObstacleArray", "OUT_TOPIC": "/lidar/obstacles", "FRAME": "base_link", "RATE": "20.0",
    },
    # 제어는 /control/cmd 가 아니라 디버그 토픽으로 시작한다 (가짜 입력으로 바퀴가 돌지 않게)
    "control": {
        "IN_PKG": "mad_interfaces", "IN_TYPE": "EgoState", "IN_TOPIC": "/ego_state",
        "OUT_TYPE": "ControlDebug", "OUT_TOPIC": "/control/debug", "FRAME": "base_link", "RATE": "20.0",
    },
}

# 런치에 주석으로 넣는 드라이버 예시
DRIVERS = {
    "camera": ['Node(package="usb_cam", executable="usb_cam_node_exe", namespace="camera",',
               '     parameters=[{"video_device": "/dev/camera", "frame_id": "camera_link"}], condition=real_sensor),'],
    "gps": ['Node(package="mad_bringup", executable="nmea_reader", parameters=[{"port": "/dev/gps"}], condition=real_sensor),',
            'Node(package="nmea_navsat_driver", executable="nmea_topic_driver", condition=real_sensor,',
            '     remappings=[("nmea_sentence", "/gps/nmea_sentence"), ("fix", "/gps/fix"), ("vel", "/gps/vel")]),'],
    "lidar": ["ouster_ros 의 driver.launch.py 를 IncludeLaunchDescription 으로 추가 (condition=real_sensor)"],
    "control": ["보드 연결은 control_driver 가 맡으므로 추가할 것이 없다"],
}

# 틀 그대로면 잘못된 결과를 내는 입력을 거른다. 거르는 조건을 바꾸면 BAD_INPUTS(시험)도 함께 바꾼다
SKIP_INPUT = {
    "camera": """        # 크기가 0 이거나 data 가 모자란 영상 (영상 형식별 step 은 지원할 형식을 정한 뒤 더 엄격히 본다)
        if msg.width == 0 or msg.height == 0 or msg.step < msg.width or len(msg.data) < msg.step * msg.height:
            self.skip_reason = "마지막으로 버린 영상: 크기나 data 길이가 맞지 않음"
            self.get_logger().warn(self.skip_reason, throttle_duration_sec=5.0)
            return None
""",
    "lidar": """        # 점을 먼저 읽어 쓸 수 있는 것만 xyz (N×3) 에 담는다. 좌표 변환은 이 아래에서 하므로 다시 읽어 덮어쓰지 않는다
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
""",
    "gps": """        # 수신기는 GGA 말고도 여러 문장을 보낸다. 값은 mad_bringup.hwcheck.parse_gga 로 읽을 수 있다
        # (체크섬이 틀리면 None. package.xml 의 mad_bringup 의존성은 틀에 이미 있다)
        if not msg.sentence.split(",")[0].endswith("GGA"):
            return None
        gga = parse_gga(msg.sentence)  # (Fix 상태, 위성 수, HDOP). 체크섬이 틀리거나 잘렸으면 None
        if gga is None or not 0 <= gga[1] <= 255:  # 위성 수가 uint8 필드를 넘으면 노드가 죽는다
            self.skip_reason = "마지막으로 버린 문장: 깨진 GGA"
            self.get_logger().warn(self.skip_reason, throttle_duration_sec=5.0)
            return None
""",
    "control": """        # NaN·inf 는 크기 비교를 모두 통과해 조향·속도 계산에 섞인다
        values = (msg.position.x, msg.position.y, msg.heading, msg.speed, msg.yaw_rate)
        if not all(math.isfinite(v) for v in values):
            self.skip_reason = "마지막으로 버린 상태: 숫자가 아닌 값(NaN·inf)"
            self.get_logger().warn(self.skip_reason, throttle_duration_sec=5.0)
            return None
""",
}
FAKE_INPUT = {
    "camera": """        msg.encoding, msg.width, msg.height, msg.step = "mono8", 4, 2, 4  # 가장 작은 4x2 검은 영상
        msg.data = bytes(msg.step * msg.height)
""",
    "lidar": """        msg.header.frame_id = self.frame_id  # 가짜 점은 처음부터 결과 좌표계 값으로 만든다
        msg = point_cloud2.create_cloud_xyz32(msg.header, [(5.0, 0.0, 0.5)])  # 앞 5 m 의 점 하나
""",
    "gps": """        # 6번째 칸(4)이 Fix 상태(4=RTK Fixed). 값을 바꾸면 * 뒤 체크섬도 바꿔야 한다 (5=Float 이면 *43)
        msg.sentence = "$GPGGA,123519,4807.038,N,01131.000,E,4,08,0.9,545.4,M,46.9,M,,*42"
""",
}
# 입력을 받고도 버리면 상태 문구("입력 없음")에 이유를 붙인다
STATUS_NOTE = """        if not ok and getattr(self, "skip_reason", None):
            text = f"{text} ({self.skip_reason})"
"""

# 쓸 수 있는 입력이 오면 옛 이유를 지운다 (나중에 입력이 끊겼을 때 관계없는 이유가 붙지 않게)
CLEAR_SKIP_REASON = "        self.skip_reason = None\n"

# 위 방어 코드와 FAKE_INPUT 이 쓰는 import 와 package.xml 의존성
NODE_IMPORTS = {
    "gps": ["from mad_bringup.hwcheck import parse_gga"],
    "lidar": ["import numpy as np", "from sensor_msgs_py import point_cloud2"],
    "control": ["import math"],
}
NODE_DEPENDS = {"lidar": ["python3-numpy", "sensor_msgs_py"]}  # mad_bringup 은 package.xml 틀에 이미 있다

# test_bad_input.py 의 팀별 사례: 정상 가짜 입력에서 바꿀 필드와 값
BAD_INPUTS = {
    "camera": """    "빈 영상": {"width": 0, "height": 0, "step": 0, "data": b""},
    "폭 0": {"width": 0},
    "높이 0": {"height": 0},
    "step 0": {"step": 0},
    "data 가 잘림": {"data": b"\\0"},
""",
    "gps": """    "빈 문장": {"sentence": ""},
    "이름만 있는 GGA": {"sentence": "$GPGGA"},
    "체크섬이 틀림": {"sentence": "$GPGGA,123519,4807.038,N,01131.000,E,4,08,0.9,545.4,M,46.9,M,,*00"},
    "위성 수 999": {"sentence": "$GPGGA,123519,4807.038,N,01131.000,E,4,999,0.9,545.4,M,46.9,M,,*73"},
""",
    "lidar": """    "점 0개": {"width": 0, "row_step": 0, "data": b""},
    "data 가 잘림": {"data": b"\\0"},
    "x, y, z 필드 없음": {"fields": []},
    "모든 점이 NaN": {"data": struct.pack("<fff", math.nan, math.nan, math.nan)},
    "모든 점이 inf": {"data": struct.pack("<fff", math.inf, 0.0, 0.0)},
    "모든 점이 (0,0,0)": {"data": bytes(12)},
    "줄 끝에 여백": {"height": 2, "row_step": 16, "data": struct.pack("<fff4x", 5.0, 0.0, 0.5) * 2},
    "다른 좌표계": {"header": Header(frame_id="os_lidar")},
""",
    "control": """    "위치 x 가 inf": {"position": Point(x=math.inf)},
    "위치 y 가 NaN": {"position": Point(y=math.nan)},
    "헤딩이 NaN": {"heading": math.nan},
    "속도가 NaN": {"speed": math.nan},
    "속도가 -inf": {"speed": -math.inf},
    "요레이트가 NaN": {"yaw_rate": math.nan},
""",
}
BAD_STDLIB = {"lidar": "import struct\n"}
BAD_IMPORTS = {
    "lidar": "from std_msgs.msg import Header\n",
    "control": "from geometry_msgs.msg import Point\n",
}
# 거꾸로, 버리면 안 되는 입력
GOOD_INPUT_TEST = {
    "gps": '''

def test_no_fix_sentence_is_still_published(node):
    """Fix 를 못 잡은 것은 깨진 문장이 아니다. 버리지 말고 "Fix 없음" 을 알려야 한다."""
    msg = node.make_fake_input()
    msg.sentence = "$GPGGA,123519,,,,,0,00,,,M,,M,,*6B"
    assert node.process(msg) is not None
''',
    "lidar": '''

def test_cloud_with_some_nan_points_is_published(node):
    """반사가 없는 점은 NaN 으로 올 수 있다. 쓸 점이 하나라도 있으면 점군을 버리지 않는다."""
    msg = node.make_fake_input()
    msg.width, msg.row_step = 2, 2 * msg.point_step
    msg.data = struct.pack("<ffffff", math.nan, math.nan, math.nan, 5.0, 0.0, 0.5)
    assert node.process(msg) is not None
''',
}

# test_node.py 에 팀별로 덧붙이는 테스트
EXTRA_TEST = {
    "lidar": """def test_other_frame_is_not_published(node):
    msg = node.make_fake_input()
    msg.header.frame_id = "os_lidar"  # 변환(TF)을 모르는 센서 좌표
    assert node.process(msg) is None


""",
}

# 제어·판단 노드의 필수 파라미터 (docs/DATA_RULES.md). 디버그 메시지에 실어야 녹화 파일에 버전이 남는다.
# 값은 시작할 때만 읽으므로 set 을 거부한다 (성공하면 녹화의 버전과 실제 동작이 어긋난다)
PARAM_VERSION = {
    "control": {
        "PV_IMPORT": "\nfrom rcl_interfaces.msg import SetParametersResult",
        "PV_DEPEND": "\n  <depend>rcl_interfaces</depend>",
        "PV_DECLARE": '        self.param_version = self.declare_parameter("param_version", "v1").value\n'
                      "        self.add_on_set_parameters_callback(self.on_set_parameters)\n",
        "PV_METHOD": '''    def on_set_parameters(self, params) -> SetParametersResult:
        """ros2 param set 을 거부한다. 선언할 때(has_parameter 가 False)와 rclpy 의 use_sim_time 은 받는다."""
        if any(p.name != "use_sim_time" and self.has_parameter(p.name) for p in params):
            return SetParametersResult(successful=False, reason="실행 중에는 바꿀 수 없습니다. 설정 파일을 고쳐 다시 띄우세요")
        return SetParametersResult(successful=True)

''',
        "PV_FILL": "        out.param_version = self.param_version\n",
        "PV_CONFIG": '\n    param_version: "v1"          # 값을 바꿔 커밋할 때마다 올린다 (docs/DATA_RULES.md)',
        "PV_TEST": '''

def test_param_version_is_published_and_set_is_rejected(node):
    assert "param_version:" in (PKG / "config" / "control.yaml").read_text(encoding="utf-8")
    other = type(node)(parameter_overrides=[Parameter("param_version", value="v7-test")])
    try:
        for name in ("param_version", "frame_id"):
            assert not other.set_parameters([Parameter(name, value="changed")])[0].successful
        assert other.set_parameters([Parameter("use_sim_time", value=False)])[0].successful
        assert other.process(other.make_fake_input()).param_version == "v7-test"
    finally:
        other.destroy_node()
''',
    },
}


def check_name(team: str, package: str) -> str | None:
    """이름이 규칙에 맞지 않으면 이유를, 맞으면 None."""
    if team not in TEAMS:
        return f"모르는 팀: {team} (쓸 수 있는 값: {', '.join(TEAMS)})"
    if not re.fullmatch(r"[a-z][a-z0-9]*(_[a-z0-9]+)*", package):
        return f"패키지 이름은 영어 소문자·숫자·_ 만 씁니다: {package}"
    if not package.startswith(team + "_"):
        return f"패키지 이름은 팀 이름으로 시작합니다. 예: {team}_{package.removeprefix(team)}"
    return None


def values(team: str, package: str) -> dict[str, str]:
    spec = TEAMS[team]
    imports = sorted({
        *NODE_IMPORTS.get(team, []),
        f"from {spec['IN_PKG']}.msg import {spec['IN_TYPE']}",
        f"from mad_interfaces.msg import {spec['OUT_TYPE']}, NodeStatus",
    })
    if spec["IN_PKG"] == "mad_interfaces":
        imports = [*NODE_IMPORTS.get(team, []), f"from mad_interfaces.msg import {', '.join(sorted({spec['IN_TYPE'], spec['OUT_TYPE'], 'NodeStatus'}))}"]
    depend = "" if spec["IN_PKG"] == "mad_interfaces" else f"\n  <depend>{spec['IN_PKG']}</depend>"
    depend += "".join(f"\n  <exec_depend>{name}</exec_depend>" for name in NODE_DEPENDS.get(team, []))
    return {
        **spec, "TEAM": team, "PACKAGE": package, "IMPORTS": "\n".join(imports), "IN_DEPEND": depend,
        "CLASS": "".join(w.capitalize() for w in package.split("_")) + "Node",
        "DRIVER": "\n".join(f"            #   {line}" for line in DRIVERS[team]),
        "SKIP_INPUT": SKIP_INPUT.get(team, "") + CLEAR_SKIP_REASON, "FAKE_INPUT": FAKE_INPUT.get(team, ""),
        **PARAM_VERSION.get(team, dict.fromkeys(PARAM_VERSION["control"], "")),
        "EXTRA_TEST": EXTRA_TEST.get(team, ""),
        "STATUS_NOTE": STATUS_NOTE,
        "BAD_INPUTS": BAD_INPUTS[team], "BAD_STDLIB": BAD_STDLIB.get(team, ""), "BAD_IMPORTS": BAD_IMPORTS.get(team, ""),
        "GOOD_INPUT_TEST": GOOD_INPUT_TEST.get(team, ""),
    }


def render(text: str, table: dict[str, str]) -> str:
    return re.sub(r"@([A-Z_]+)@", lambda m: table[m.group(1)], text)


def topic_users(root: Path, topic: str) -> list[str]:
    """이미 이 출력 토픽을 쓰는 팀 패키지 이름 (같은 토픽을 둘이 발행하는 실수 방지)."""
    files = root.glob("src/*/*/config/*.yaml")
    return sorted({f.parent.parent.name for f in files if f'output_topic: "{topic}"' in f.read_text(encoding="utf-8")})


def create(root: Path, team: str, package: str) -> Path:
    dest = root / "src" / team / package
    table = values(team, package)
    for src in sorted(TEMPLATE.rglob("*.tmpl")):
        out = dest / render(str(src.relative_to(TEMPLATE)), table).removesuffix(".tmpl")
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(render(src.read_text(encoding="utf-8"), table), encoding="utf-8")
    for empty in (dest / package / "__init__.py", dest / "resource" / package):
        empty.parent.mkdir(parents=True, exist_ok=True)
        empty.touch()
    return dest


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="./mad new", description="새 팀 패키지 만들기")
    parser.add_argument("team", help=f"팀: {', '.join(TEAMS)}")
    parser.add_argument("package", help="패키지 이름: 팀_기능 (예: camera_lane)")
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) < 2 and not {"-h", "--help"} & set(argv):
        print(
            "❌ 팀과 패키지 이름을 모두 적어야 합니다.\n"
            "사용법: ./mad new <팀> <패키지>\n"
            f"  팀: {', '.join(TEAMS)}\n"
            "  패키지: 팀_기능\n"
            "  예) ./mad new camera camera_lane",
            file=sys.stderr,
        )
        return 2
    args = parser.parse_args(argv)
    team, package = args.team, args.package
    if error := check_name(team, package):
        print(f"❌ {error}", file=sys.stderr)
        return 1
    if taken := [p for p in REPO.glob(f"src/**/{package}/package.xml")]:
        print(f"❌ 이미 있는 패키지입니다: {taken[0].parent.relative_to(REPO)}", file=sys.stderr)
        return 1
    topic = TEAMS[team]["OUT_TOPIC"]
    users = topic_users(REPO, topic)
    rel = create(REPO, team, package).relative_to(REPO)

    print(f"✅ {rel} 를 만들었습니다. 컨테이너 터미널(/ws)에서 그대로 실행해 볼 수 있습니다.\n")
    if users:
        print(f"⚠️  {topic} 은 {', '.join(users)} 가 이미 발행합니다. 그대로 실행하면 두 노드가 같은 토픽을 발행합니다.")
        print(f"   {rel}/config/{team}.yaml 의 output_topic 과 노드의 메시지 타입을 이 패키지에 맞게 바꾸세요 (docs/INTERFACES.md).\n")
    print(f"  ./mad test {package}")
    print("  source /ws/install/setup.bash        # 새 패키지를 처음 빌드한 터미널에서 한 번")
    print(f"  ros2 launch {package} {team}.launch.py fake:=true   # 센서 없이 가짜 입력으로")
    print(f"  ros2 topic echo {topic}   # 다른 터미널에서\n")
    print("고칠 곳:")
    print(f"  {rel}/{package}/logic.py          계산 (ROS 없이 테스트)")
    print(f"  {rel}/{package}/{package}_node.py   process() 의 TODO. 완성하면 PROCESS_DONE = True")
    print("  노드를 더 만들면 setup.py 의 entry_points 에도 한 줄 추가 (README 3장)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
