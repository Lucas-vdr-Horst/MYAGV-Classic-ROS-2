from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource


def generate_launch_description() -> LaunchDescription:
    base_share = get_package_share_directory("aibot_base")
    sensors_share = get_package_share_directory("aibot_demos")
    return LaunchDescription(
        [
            IncludeLaunchDescription(
                PythonLaunchDescriptionSource(f"{base_share}/launch/base.launch.py")
            ),
            IncludeLaunchDescription(
                PythonLaunchDescriptionSource(f"{sensors_share}/launch/sensors.launch.py")
            ),
        ]
    )
