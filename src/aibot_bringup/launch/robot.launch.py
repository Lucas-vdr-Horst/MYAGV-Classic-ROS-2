from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource


def generate_launch_description() -> LaunchDescription:
    motor_board_share = get_package_share_directory("aibot_motor_board")
    lidar_share = get_package_share_directory("aibot_lidar")
    camera_share = get_package_share_directory("aibot_camera")
    description_share = get_package_share_directory("aibot_description")
    return LaunchDescription(
        [
            IncludeLaunchDescription(
                PythonLaunchDescriptionSource(
                    f"{description_share}/launch/description.launch.py"
                )
            ),
            IncludeLaunchDescription(
                PythonLaunchDescriptionSource(
                    f"{motor_board_share}/launch/motor_board.launch.py"
                )
            ),
            IncludeLaunchDescription(
                PythonLaunchDescriptionSource(f"{lidar_share}/launch/lidar.launch.py")
            ),
            IncludeLaunchDescription(
                PythonLaunchDescriptionSource(f"{camera_share}/launch/camera.launch.py")
            ),
        ]
    )
