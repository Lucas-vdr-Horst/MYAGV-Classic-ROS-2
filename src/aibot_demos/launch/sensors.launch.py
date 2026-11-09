from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource


def generate_launch_description() -> LaunchDescription:
    package_share = get_package_share_directory("aibot_demos")
    return LaunchDescription(
        [
            IncludeLaunchDescription(
                PythonLaunchDescriptionSource(f"{package_share}/launch/lidar.launch.py")
            ),
            IncludeLaunchDescription(
                PythonLaunchDescriptionSource(f"{package_share}/launch/camera.launch.py")
            ),
        ]
    )
