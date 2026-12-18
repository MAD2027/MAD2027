"""시뮬레이터 연결 런치. system.launch.py 가 source:=sim / source:=hil 일 때 포함한다.

  ros2 launch mad_sim sim.launch.py mode:=sim stage:=1
"""

from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue


def generate_launch_description() -> LaunchDescription:
    return LaunchDescription(
        [
            DeclareLaunchArgument("mode", default_value="sim", description="sim / hil"),
            DeclareLaunchArgument("stage", default_value="1", description="연동 단계 1~3 (41번 계획서 5.3절)"),
            DeclareLaunchArgument("use_sim_time", default_value="false"),
            DeclareLaunchArgument("vehicle", default_value="xe26"),
            Node(
                package="mad_sim",
                executable="sim_bridge",
                parameters=[
                    {
                        "mode": LaunchConfiguration("mode"),
                        "stage": ParameterValue(LaunchConfiguration("stage"), value_type=int),
                        "use_sim_time": ParameterValue(LaunchConfiguration("use_sim_time"), value_type=bool),
                    }
                ],
                output="screen",
            ),
        ]
    )
