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

# 틀 그대로면 GGA 가 아닌 문장에도 결과를 내므로 GPS 만 걸러 준다
SKIP_INPUT = {
    "gps": """        # 수신기는 GGA 말고도 여러 문장을 보낸다. 값은 mad_bringup.hwcheck.parse_gga 로 읽을 수 있다
        # (체크섬이 틀리면 None. 쓰려면 package.xml 에 <exec_depend>mad_bringup</exec_depend> 추가)
        if not msg.sentence.split(",")[0].endswith("GGA"):
            return None
""",
}
FAKE_INPUT = {
    "gps": """        # 6번째 칸(4)이 Fix 상태(4=RTK Fixed). 값을 바꾸면 * 뒤 체크섬도 바꿔야 한다 (5=Float 이면 *43)
        msg.sentence = "$GPGGA,123519,4807.038,N,01131.000,E,4,08,0.9,545.4,M,46.9,M,,*42"
""",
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
        f"from {spec['IN_PKG']}.msg import {spec['IN_TYPE']}",
        f"from mad_interfaces.msg import {spec['OUT_TYPE']}, NodeStatus",
    })
    if spec["IN_PKG"] == "mad_interfaces":
        imports = [f"from mad_interfaces.msg import {', '.join(sorted({spec['IN_TYPE'], spec['OUT_TYPE'], 'NodeStatus'}))}"]
    depend = "" if spec["IN_PKG"] == "mad_interfaces" else f"\n  <depend>{spec['IN_PKG']}</depend>"
    return {
        **spec, "TEAM": team, "PACKAGE": package, "IMPORTS": "\n".join(imports), "IN_DEPEND": depend,
        "CLASS": "".join(w.capitalize() for w in package.split("_")) + "Node",
        "DRIVER": "\n".join(f"            #   {line}" for line in DRIVERS[team]),
        "SKIP_INPUT": SKIP_INPUT.get(team, ""), "FAKE_INPUT": FAKE_INPUT.get(team, ""),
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
    print(f"  ./mad test {package}")
    print("  source /ws/install/setup.bash        # 새 패키지를 처음 빌드한 터미널에서 한 번")
    print(f"  ros2 launch {package} {team}.launch.py fake:=true   # 센서 없이 가짜 입력으로")
    print(f"  ros2 topic echo {topic}   # 다른 터미널에서\n")
    print("고칠 곳:")
    print(f"  {rel}/{package}/logic.py          계산 (ROS 없이 테스트)")
    print(f"  {rel}/{package}/{package}_node.py   process() 의 TODO. 완성하면 PROCESS_DONE = True")
    print("  노드를 더 만들면 setup.py 의 entry_points 에도 한 줄 추가 (README 3장)")
    if users:
        print(f"\n⚠️  {topic} 은 {', '.join(users)} 가 이미 발행합니다. {rel}/config/{team}.yaml 의 output_topic 과")
        print("   노드의 메시지 타입을 이 패키지에 맞게 바꾸세요 (docs/INTERFACES.md).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
