from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue


def generate_launch_description() -> LaunchDescription:
    return LaunchDescription(
        [
            DeclareLaunchArgument(
                "inverted",
                default_value="true",
                description="Reverse scan angle direction",
            ),
            Node(
                package="ydlidar_ros2_driver",
                executable="ydlidar_ros2_driver_node",
                name="ydlidar_ros2_driver_node",
                output="screen",
                parameters=[
                    {
                        "port": "/dev/ydlidar",
                        "frame_id": "laser",
                        "ignore_array": "",
                        "baudrate": 115200,
                        "lidar_type": 1,
                        "device_type": 0,
                        "isSingleChannel": True,
                        "intensity": False,
                        "intensity_bit": 0,
                        "sample_rate": 3,
                        "abnormal_check_count": 4,
                        "fixed_resolution": False,
                        "reversion": False,
                        "inverted": ParameterValue(
                            LaunchConfiguration("inverted"), value_type=bool
                        ),
                        "auto_reconnect": True,
                        "support_motor_dtr": True,
                        "angle_max": 180.0,
                        "angle_min": -180.0,
                        "range_max": 12.0,
                        "range_min": 0.1,
                        "frequency": 8.0,
                        "debug": False,
                    }
                ],
            )
        ]
    )
