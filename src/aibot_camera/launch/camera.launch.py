from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue


def generate_launch_description() -> LaunchDescription:
    return LaunchDescription(
        [
            DeclareLaunchArgument("media", default_value="/dev/media4"),
            DeclareLaunchArgument("sensor", default_value="ov5647 10-0036"),
            DeclareLaunchArgument("exposure", default_value="800"),
            DeclareLaunchArgument("gain", default_value="64"),
            DeclareLaunchArgument("frame_id", default_value="camera_optical_frame"),
            DeclareLaunchArgument("jpeg_quality", default_value="80"),
            Node(
                package="aibot_camera",
                executable="camera_stream",
                output="screen",
                parameters=[
                    {
                        "media": LaunchConfiguration("media"),
                        "sensor": LaunchConfiguration("sensor"),
                        "exposure": ParameterValue(LaunchConfiguration("exposure"), value_type=int),
                        "gain": ParameterValue(LaunchConfiguration("gain"), value_type=int),
                        "frame_id": LaunchConfiguration("frame_id"),
                        "jpeg_quality": ParameterValue(
                            LaunchConfiguration("jpeg_quality"), value_type=int
                        ),
                    }
                ],
            ),
        ]
    )
