"""제어 런치 (통합 런치 mad_bringup/system.launch.py 의 TEAM_LAUNCHES 에서 포함될 수 있다).

  ros2 launch control_driver control.launch.py                  # 1/5 스케일카 (config/scale5.yaml)
  ros2 launch control_driver control.launch.py vehicle:=scale5 port:=/dev/ttyACM0
"""

import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, LogInfo, OpaqueFunction
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue


def _setup(context, *args, **kwargs):
    share = get_package_share_directory("control_driver")
    vehicle = LaunchConfiguration("vehicle").perform(context)
    config = os.path.join(share, "config", f"{vehicle}.yaml")
    if not os.path.isfile(config):
        # 통합 런치에서 다른 차량(xe26 등)을 고르면 제어만 빼고 나머지는 뜨게 한다
        choices = sorted(f[: -len(".yaml")] for f in os.listdir(os.path.dirname(config)) if f.endswith(".yaml"))
        return [LogInfo(msg=f"[control] vehicle:={vehicle} 제어 설정 없음 - 제어 건너뜀 (있는 설정: {', '.join(choices)})")]
    params = [config, {"use_sim_time": ParameterValue(LaunchConfiguration("use_sim_time"), value_type=bool)}]
    port = LaunchConfiguration("port").perform(context)
    if port:
        params.append({"port": port})
    return [Node(package="control_driver", executable="control_node", parameters=params, output="screen")]


def generate_launch_description() -> LaunchDescription:
    return LaunchDescription(
        [
            DeclareLaunchArgument("use_sim_time", default_value="false", description="true 면 /clock 사용"),
            DeclareLaunchArgument("vehicle", default_value="scale5", description="제어 설정: config/<vehicle>.yaml"),
            DeclareLaunchArgument("port", default_value="", description="비우면 설정 파일의 port (기본 auto)"),
            OpaqueFunction(function=_setup),
        ]
    )
