"""전체 시스템 통합 런치.

각 팀은 자기 패키지에 `<패키지>/launch/<이름>.launch.py` 를 만들고,
통합할 준비가 되면 아래 TEAM_LAUNCHES 에 한 줄 추가하는 PR 을 올린다.
설치되지 않은 패키지는 건너뛰므로 일부 팀만 있어도 실행된다.

  ros2 launch mad_bringup system.launch.py                     # 실제 센서, 1/5 스케일카
  ros2 launch mad_bringup system.launch.py vehicle:=xe26       # 금색차 (config/static_tf/xe26.yaml)
  ros2 launch mad_bringup system.launch.py only:=gps           # GPS 팀 런치만 (+ 상태 감시, static TF)
  ros2 launch mad_bringup system.launch.py only:=gps,lidar,fusion
  ros2 launch mad_bringup system.launch.py use_sim_time:=true  # rosbag 재생 (재생 명령은 docs/INTEGRATION.md 3단계)
  ros2 launch mad_bringup system.launch.py viewer:=true        # + 뷰어 연결(foxglove_bridge, 포트 8765)과 차량 모델
  ros2 launch mad_bringup system.launch.py source:=sim         # 센서·차량 거동 모두 시뮬레이터 (mad_sim)
  ros2 launch mad_bringup system.launch.py source:=hil         # 센서는 시뮬레이터, 액추에이터는 실물 (41번 계획서 7장)
  ros2 launch mad_bringup system.launch.py fake:=true          # 센서 없이 가짜 입력 (노트북에서 연결 확인)

use_sim_time, vehicle, source, fake 는 이 런치의 노드와 포함하는 모든 팀 런치에 전달된다.
팀 런치는 source 가 real 이 아니면 자기 센서 드라이버를 띄우지 않는다 (mad_sim 이 같은 토픽으로 발행).
rosbag 재생(use_sim_time:=true)·source:=sim·fake:=true 때는 차를 실제로 움직이는 런치(HARDWARE_TEAMS)를 띄우지 않는다.
꼭 필요하면 only:=control 처럼 이름으로 고른다.
"""

import os

from ament_index_python.packages import (
    PackageNotFoundError,
    get_package_share_directory,
)
from launch import LaunchDescription
from launch.actions import (
    DeclareLaunchArgument,
    IncludeLaunchDescription,
    LogInfo,
    OpaqueFunction,
)
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
from mad_bringup.description import vehicle_urdf
from mad_bringup.static_tf import load_static_transforms
from mad_bringup.topic_watch import load_watched
from mad_bringup.vehicle import load_vehicle

# (팀, 패키지 이름, launch 파일 이름). only:= 에는 팀 이름이나 패키지 이름을 쓴다.
TEAM_LAUNCHES = [
    ("fusion", "mad_fusion", "fusion.launch.py"),  # 센서 융합 (4팀 공동)
    # 아래는 예시. 주석을 풀고 가운데를 내 패키지 이름으로 바꾼다
    # ("camera", "camera_lane", "camera.launch.py"),
    # ("gps", "gps_localization", "gps.launch.py"),
    # ("lidar", "lidar_obstacle", "lidar.launch.py"),
    ("control", "control_driver", "control.launch.py"),  # 1/5 스케일카 제어 (설정 없는 차량은 스스로 건너뜀)
]

# 차를 실제로 움직이는 팀. rosbag 재생·source:=sim·fake:=true 때는 only:= 로 직접 고르지 않으면 띄우지 않는다.
HARDWARE_TEAMS = {"control"}

# 오류·경고 문구에 넣는 등록 위치
THIS_FILE = "src/bringup/mad_bringup/launch/system.launch.py"

# 센서 입력 출처: real(실차 센서) / sim(시뮬레이터, 차량 거동도 시뮬레이션) / hil(시뮬레이터 센서 + 실물 액추에이터)
SOURCES = ("real", "sim", "hil")


def parse_only(text: str) -> set[str]:
    """only:= 값 'gps, lidar' → {'gps', 'lidar'}. 비어 있으면 전체."""
    return {x.strip() for x in text.split(",") if x.strip()}


def select_launches(only: set[str], sim_time: bool = False) -> list[tuple[str, str, str]]:
    if not only:
        return [item for item in TEAM_LAUNCHES if not (sim_time and item[0] in HARDWARE_TEAMS)]
    known = {name for team, package, _ in TEAM_LAUNCHES for name in (team, package)}
    teams = {"camera", "gps", "lidar", "control", "fusion"} | {team for team, _, _ in TEAM_LAUNCHES}
    unknown = only - known - teams
    if unknown:
        raise ValueError(
            f"only:= 에 모르는 이름: {', '.join(sorted(unknown))}\n"
            f"  쓸 수 있는 팀 이름: {', '.join(sorted(teams))}\n"
            f"  쓸 수 있는 패키지 이름: {', '.join(sorted(package for _, package, _ in TEAM_LAUNCHES))}\n"
            f"  새 패키지라면 {THIS_FILE} 의 TEAM_LAUNCHES 에 먼저 한 줄 추가합니다."
        )
    return [item for item in TEAM_LAUNCHES if item[0] in only or item[1] in only]


def unregistered(only: set[str]) -> set[str]:
    """only:= 로 골랐지만 TEAM_LAUNCHES 에 아직 없는 팀."""
    return only - {name for team, package, _ in TEAM_LAUNCHES for name in (team, package)}


def _flag(context, name: str) -> bool:
    """true/false 인자. 오타(fake:=ture)를 false 로 보면 실제 모드로 떠서 차를 움직이는 노드까지 켜지므로 멈춘다."""
    text = LaunchConfiguration(name).perform(context).strip().lower()
    if text not in ("true", "1", "yes", "false", "0", "no"):
        raise ValueError(f"{name}:={text} 는 쓸 수 없습니다. 쓸 수 있는 값: true, false")
    value = text in ("true", "1", "yes")
    context.launch_configurations[name] = str(value).lower()  # 노드 파라미터에도 같은 값이 가게
    return value


def _reject_unknown(context) -> None:
    """ros2 launch 는 모르는 인자(fak:=true)를 말없이 버린다."""
    known = [arg.name for arg in generate_launch_description().entities if isinstance(arg, DeclareLaunchArgument)]
    if unknown := set(context.launch_configurations) - set(known):
        raise ValueError(f"모르는 인자: {', '.join(sorted(unknown))}. 쓸 수 있는 인자: {', '.join(known)}")


def _launch_setup(context, *args, **kwargs):
    _reject_unknown(context)
    share = get_package_share_directory("mad_bringup")
    config = os.path.join(share, "config", "system.yaml")
    use_sim_time = LaunchConfiguration("use_sim_time")
    sim_time = {"use_sim_time": use_sim_time}
    vehicle = LaunchConfiguration("vehicle").perform(context)
    only = parse_only(LaunchConfiguration("only").perform(context))
    sim = _flag(context, "use_sim_time")
    source = LaunchConfiguration("source").perform(context).strip()
    if source not in SOURCES:
        raise ValueError(f"source:={source} 는 쓸 수 없습니다. 쓸 수 있는 값: {', '.join(SOURCES)}")
    fake = _flag(context, "fake")
    no_hardware = sim or source == "sim" or fake

    actions = [Node(package="mad_bringup", executable="system_monitor", parameters=[config, sim_time], output="screen")]

    # 외부 드라이버 토픽 감시 (config/watched_topics.yaml 이 비어 있으면 띄우지 않는다)
    watch_file = os.path.join(share, "config", "watched_topics.yaml")
    if load_watched(watch_file):
        actions.append(
            Node(
                package="mad_bringup",
                executable="topic_monitor",
                parameters=[{"watch_file": watch_file}, sim_time],
                output="screen",
            )
        )

    # 센서 장착 위치 (config/static_tf/<vehicle>.yaml): base_link → camera_link 등
    tf_file = os.path.join(share, "config", "static_tf", f"{vehicle}.yaml")
    if not os.path.isfile(tf_file):
        choices = sorted(f[: -len(".yaml")] for f in os.listdir(os.path.dirname(tf_file)) if f.endswith(".yaml"))
        raise ValueError(f"vehicle:={vehicle} 의 장착 위치 파일이 없습니다. 쓸 수 있는 값: {', '.join(choices)}")
    actions.append(
        LogInfo(msg=f"[bringup] 차량 {vehicle}, 입력 {'가짜(fake)' if fake else source}, 팀 런치 {', '.join(sorted(only)) if only else '전체'}")
    )
    for tf in load_static_transforms(tf_file):
        actions.append(
            Node(
                package="tf2_ros",
                executable="static_transform_publisher",
                name=f"static_tf_{tf.child}",
                arguments=tf.args(),
                parameters=[sim_time],
            )
        )

    # 뷰어 (41번 계획서 4.6절 0단계, 9.2절 1단계): 차량 모델(차량 제원 → URDF)과 foxglove_bridge.
    # 노트북·태블릿의 Foxglove 계열 뷰어(Lichtblick 등)에서 ws://<이 PC 주소>:<viewer_port> 로 접속한다.
    if _flag(context, "viewer"):
        spec = load_vehicle(vehicle, os.path.join(share, "config", "vehicle"))
        actions.append(
            Node(
                package="robot_state_publisher",
                executable="robot_state_publisher",
                parameters=[{"robot_description": vehicle_urdf(spec)}, sim_time],
            )
        )
        port = int(LaunchConfiguration("viewer_port").perform(context))
        actions.append(
            Node(
                package="foxglove_bridge",
                executable="foxglove_bridge",
                parameters=[{"port": port}, sim_time],
            )
        )
        actions.append(LogInfo(msg=f"[bringup] 뷰어: ws://<이 PC 주소>:{port} 로 접속"))

    # 시뮬레이터 연결 (41번 계획서 5.3절, 7.1절)
    if source != "real":
        try:
            sim_share = get_package_share_directory("mad_sim")
        except PackageNotFoundError:
            raise ValueError(f"source:={source} 에는 mad_sim 패키지가 필요합니다 (./mad build mad_sim)") from None
        actions.append(
            IncludeLaunchDescription(
                PythonLaunchDescriptionSource(os.path.join(sim_share, "launch", "sim.launch.py")),
                launch_arguments={"mode": source, "use_sim_time": use_sim_time, "vehicle": vehicle}.items(),
            )
        )

    if no_hardware and not only:
        why = "use_sim_time" if sim else "source:=sim" if source == "sim" else "fake:=true"
        for team, package, _ in TEAM_LAUNCHES:
            if team in HARDWARE_TEAMS:
                actions.append(LogInfo(msg=f"[bringup] {why} 이라 {package} 건너뜀 (필요하면 only:={team})"))
    # 고른 팀의 런치가 아직 등록되지 않았으면 알린다 (조용히 빠지면 떠 있는 줄 안다)
    for team in sorted(unregistered(only)):
        actions.append(
            LogInfo(msg=f"[bringup] ⚠️ {team} 팀 런치가 TEAM_LAUNCHES 에 없어 띄우지 않음 (등록할 파일: {THIS_FILE}). 등록 전에는 ros2 launch <내패키지> {team}.launch.py")
        )
    for _team, package, launch_file in select_launches(only, no_hardware):
        try:
            team_share = get_package_share_directory(package)
        except PackageNotFoundError:
            actions.append(LogInfo(msg=f"[bringup] {package} 미설치 - 건너뜀"))
            continue
        path = os.path.join(team_share, "launch", launch_file)
        actions.append(
            IncludeLaunchDescription(
                PythonLaunchDescriptionSource(path),
                launch_arguments={"use_sim_time": use_sim_time, "vehicle": vehicle, "source": source, "fake": str(fake).lower()}.items(),
            )
        )
    return actions


def generate_launch_description() -> LaunchDescription:
    return LaunchDescription(
        [
            DeclareLaunchArgument("use_sim_time", default_value="false", description="rosbag 재생 시 true (--clock 필요)"),
            DeclareLaunchArgument(
                "vehicle", default_value="scale5", description="차량: scale5(1/5 스케일카) / xe26(금색차)"
            ),
            DeclareLaunchArgument(
                "only", default_value="", description="이 팀만 실행 (쉼표 구분, 예: gps,lidar). 비우면 전체"
            ),
            DeclareLaunchArgument(
                "source", default_value="real", description="센서 입력: real(실차) / sim(시뮬레이터) / hil(시뮬레이터 센서 + 실물 액추에이터)"
            ),
            DeclareLaunchArgument(
                "fake", default_value="false", description="true 면 센서 팀 노드가 가짜 입력으로 돈다 (센서 없는 노트북용)"
            ),
            DeclareLaunchArgument(
                "viewer", default_value="false", description="true 면 뷰어 연결(foxglove_bridge)과 차량 모델을 띄운다"
            ),
            DeclareLaunchArgument("viewer_port", default_value="8765", description="foxglove_bridge 포트"),
            OpaqueFunction(function=_launch_setup),
        ]
    )
