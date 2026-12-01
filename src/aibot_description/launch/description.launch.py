from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import Command, LaunchConfiguration, PathJoinSubstitution
from launch_ros.actions import Node
from launch_ros.substitutions import FindPackageShare


def generate_launch_description() -> LaunchDescription:
    xacro_file = PathJoinSubstitution(
        [
            FindPackageShare("aibot_description"),
            "urdf",
            "myagv.urdf.xacro",
        ]
    )
    robot_description = Command(
        [
            "xacro ",
            xacro_file,
            " use_mesh:=",
            LaunchConfiguration("use_mesh"),
        ]
    )

    return LaunchDescription(
        [
            DeclareLaunchArgument("use_mesh", default_value="true"),
            Node(
                package="robot_state_publisher",
                executable="robot_state_publisher",
                name="robot_state_publisher",
                output="screen",
                parameters=[{"robot_description": robot_description}],
            ),
        ]
    )
