from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue


def generate_launch_description() -> LaunchDescription:
    camera = LaunchConfiguration("camera")
    width = LaunchConfiguration("width")
    height = LaunchConfiguration("height")

    return LaunchDescription(
        [
            DeclareLaunchArgument("camera", default_value="0", description="Camera index or name"),
            DeclareLaunchArgument("width", default_value="640", description="Image width"),
            DeclareLaunchArgument("height", default_value="480", description="Image height"),
            Node(
                package="camera_ros",
                executable="camera_node",
                name="camera",
                output="screen",
                parameters=[
                    {
                        "camera": ParameterValue(camera, value_type=int),
                        "width": ParameterValue(width, value_type=int),
                        "height": ParameterValue(height, value_type=int),
                        "frame_id": "camera_optical_frame",
                    }
                ],
                remappings=[
                    ("~/image_raw", "/image_raw"),
                    ("~/camera_info", "/camera_info"),
                ],
            ),
        ]
    )
