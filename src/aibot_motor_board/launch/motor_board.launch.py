from launch import LaunchDescription
from launch_ros.actions import Node


def generate_launch_description() -> LaunchDescription:
    return LaunchDescription(
        [
            Node(
                package="aibot_base",
                executable="base_driver",
                name="aibot_base",
                output="screen",
                parameters=[
                    {
                        "device": "/dev/linobase",
                        "baud_rate": 57600,
                        "publish_rate": 20.0,
                        "command_timeout": 0.25,
                        "max_linear_speed": 0.25,
                        "max_angular_speed": 1.0,
                        "publish_imu": True,
                        "imu_frame": "imu_link",
                    }
                ],
            )
        ]
    )
