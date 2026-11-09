from launch import LaunchDescription
from launch_ros.actions import Node


def generate_launch_description() -> LaunchDescription:
    return LaunchDescription(
        [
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
                        "fixed_resolution": True,
                        "reversion": False,
                        "inverted": False,
                        "auto_reconnect": True,
                        "support_motor_dtr": False,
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
