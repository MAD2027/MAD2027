"""전체 시스템 통합 런치.

이 파일에는 팀·패키지 목록이 없다. 각 패키지가 자기 package.xml 의 <export> 에 <mad_launch .../> 한 줄로 등록하고
(`./mad new` 가 넣어 준다), 준비가 되면 auto 를 true 로 바꾼다. 항목의 뜻은 mad_bringup/launch_registry.py.
빌드한 패키지만 찾으므로 일부 팀만 있어도 실행된다.

  ros2 launch mad_bringup system.launch.py                     # 실제 센서, 1/5 스케일카
  ros2 launch mad_bringup system.launch.py vehicle:=xe26       # 금색차 (config/static_tf/xe26.yaml)
  ros2 launch mad_bringup system.launch.py only:=gps           # gps 폴더의 런치만 (+ 상태 감시, static TF)
  ros2 launch mad_bringup system.launch.py only:=gps,lidar,fusion
  ros2 launch mad_bringup system.launch.py use_sim_time:=true  # rosbag 재생 (재생 명령은 docs/INTEGRATION.md 3단계)
  ros2 launch mad_bringup system.launch.py viewer:=true        # + 뷰어 연결(foxglove_bridge, 포트 8765)과 차량 모델
  ros2 launch mad_bringup system.launch.py source:=sim         # 센서·차량 거동 모두 시뮬레이터 (mad_sim)
  ros2 launch mad_bringup system.launch.py source:=hil         # 센서는 시뮬레이터, 액추에이터는 실물 (41번 계획서 7장)
  ros2 launch mad_bringup system.launch.py fake:=true          # 센서 없이 가짜 입력 (노트북에서 연결 확인)

use_sim_time, vehicle, source, fake 는 이 런치의 노드와 포함하는 모든 팀 런치에 전달된다.
팀 런치는 source 가 real 이 아니면 자기 센서 드라이버를 띄우지 않는다 (mad_sim 이 같은 토픽으로 발행).
rosbag 재생(use_sim_time:=true)·source:=sim·fake:=true 때는 차를 실제로 움직이는 런치(hardware="true")를 띄우지 않는다.
꼭 필요하면 only:=control_driver 처럼 패키지 이름으로 고른다 (폴더 이름으로는 띄우지 않는다).
"""

import os

from ament_index_python.packages import (
    PackageNotFoundError,
    get_package_share_directory,
    get_packages_with_prefixes,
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
from mad_bringup.launch_registry import TeamLaunch, discover, select
from mad_bringup.static_tf import load_static_transforms
from mad_bringup.topic_watch import load_watched
from mad_bringup.vehicle import load_vehicle

# 센서 입력 출처: real(실차 센서) / sim(시뮬레이터, 차량 거동도 시뮬레이션) / hil(시뮬레이터 센서 + 실물 액추에이터)
SOURCES = ("real", "sim", "hil")


def parse_only(text: str) -> set[str]:
    """only:= 값 'gps, lidar' → {'gps', 'lidar'}. 비어 있으면 전체."""
    return {x.strip() for x in text.split(",") if x.strip()}


ARGUMENTS = [
    DeclareLaunchArgument("use_sim_time", default_value="false", description="rosbag 재생 시 true (--clock 필요)"),
    DeclareLaunchArgument(
        "vehicle", default_value="scale5", description="차량: scale5(1/5 스케일카) / xe26(금색차)"
    ),
    DeclareLaunchArgument(
        "only", default_value="", description="이 폴더나 패키지만 실행 (쉼표 구분, 예: gps,lidar). 비우면 auto=true 인 것 전체"
    ),
    DeclareLaunchArgument(
        "source", default_value="real", description="센서 입력: real(실차) / sim(시뮬레이터) / hil(시뮬레이터 센서 + 실물 액추에이터)"
    ),
    DeclareLaunchArgument(
        "fake", default_value="false", description="true 면 노드가 가짜 입력으로 돈다 (센서 없는 노트북용). 폴더·패키지 이름을 적으면 그것만 (예: fake:=parking)"
    ),
    DeclareLaunchArgument(
        "viewer", default_value="false", description="true 면 뷰어 연결(foxglove_bridge)과 차량 모델을 띄운다"
    ),
    DeclareLaunchArgument("viewer_port", default_value="8765", description="foxglove_bridge 포트"),
]


def installed_launches() -> tuple[list[TeamLaunch], dict[str, str]]:
    """빌드·설치된 패키지 가운데 <mad_launch> 로 등록한 것."""
    return discover([os.path.join(prefix, "share", name) for name, prefix in get_packages_with_prefixes().items()])


FLAGS = {"true": True, "1": True, "yes": True, "false": False, "0": False, "no": False}


def _flag(context, name: str) -> bool:
    """true/false 인자. 오타(fake:=ture)를 false 로 보면 실제 모드로 떠서 차를 움직이는 노드까지 켜지므로 멈춘다."""
    text = LaunchConfiguration(name).perform(context).strip().lower()
    if text not in FLAGS:
        raise ValueError(f"{name}:={text} 는 쓸 수 없습니다. 쓸 수 있는 값: true, false")
    value = FLAGS[text]
    context.launch_configurations[name] = str(value).lower()  # 노드 파라미터에도 같은 값이 가게
    return value


def _reject_unknown(context) -> None:
    """ros2 launch 는 모르는 인자(fak:=true)를 말없이 버린다."""
    if unknown := set(context.launch_configurations) - {arg.name for arg in ARGUMENTS}:
        raise ValueError(f"모르는 인자: {', '.join(sorted(unknown))}. 쓸 수 있는 인자: {', '.join(arg.name for arg in ARGUMENTS)}")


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
    # fake 는 true/false 말고 가짜 입력을 쓸 폴더·패키지 이름도 받는다 (앞 단계만 가짜로 돌려 폴더 사이의 연결을 볼 때)
    fake_names = parse_only(LaunchConfiguration("fake").perform(context))
    if not fake_names or len(fake_names) == 1 and next(iter(fake_names)).lower() in FLAGS:
        fake, fake_names = _flag(context, "fake"), set()
    else:
        fake = True
    no_hardware = sim or source == "sim" or fake
    installed, broken = installed_launches()
    if named := only & set(broken):
        raise ValueError("\n".join(broken[name] for name in sorted(named)))
    try:
        launches, skipped = select(installed, only, no_hardware)
    except ValueError as error:
        raise ValueError("\n  ".join([str(error), *broken.values()])) from None

    if unknown := fake_names - {name for item in launches for name in (item.area, item.package)}:
        raise ValueError(f"fake:={','.join(sorted(unknown))} 는 쓸 수 없습니다. 쓸 수 있는 값: true, false, 또는 이번에 띄우는 폴더·패키지 이름")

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
    shown = f"{source} ({', '.join(sorted(fake_names))} 만 가짜)" if fake_names else "가짜(fake)" if fake else source
    actions.append(
        LogInfo(msg=f"[bringup] 차량 {vehicle}, 입력 {shown}, 실행할 패키지: {', '.join(item.package for item in launches) or '없음'}")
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

    # 조용히 빠지면 떠 있는 줄 안다
    for why in broken.values():
        actions.append(LogInfo(msg=f"[bringup] ⚠️ 띄우지 않음: {why}"))
    for item, why in skipped:
        actions.append(LogInfo(msg=f"[bringup] {item.package} 건너뜀: {why}"))
    for item in launches:
        path = os.path.join(get_package_share_directory(item.package), "launch", item.file)
        actions.append(
            IncludeLaunchDescription(
                PythonLaunchDescriptionSource(path),
                launch_arguments={"use_sim_time": use_sim_time, "vehicle": vehicle, "source": source, "fake": str(fake and (not fake_names or bool(fake_names & {item.area, item.package}))).lower()}.items(),
            )
        )
    return actions


def generate_launch_description() -> LaunchDescription:
    return LaunchDescription([*ARGUMENTS, OpaqueFunction(function=_launch_setup)])
