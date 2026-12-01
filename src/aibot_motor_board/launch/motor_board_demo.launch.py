from launch import LaunchDescription
from launch.actions import EmitEvent, RegisterEventHandler
from launch.event_handlers import OnProcessExit
from launch.events import Shutdown
from launch_ros.actions import Node


def generate_launch_description() -> LaunchDescription:
    driver = Node(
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
                "max_linear_speed": 0.10,
                "max_angular_speed": 0.4,
                "publish_imu": True,
                "imu_frame": "imu_link",
            }
        ],
    )
    teleop = Node(
        package="aibot_base",
        executable="keyboard_teleop",
        name="aibot_keyboard_teleop",
        output="screen",
        parameters=[
            {
                "linear_speed": 0.08,
                "angular_speed": 0.3,
                "pulse_duration": 0.3,
                "publish_rate": 20.0,
            }
        ],
    )

    return LaunchDescription(
        [
            driver,
            teleop,
            RegisterEventHandler(
                OnProcessExit(
                    target_action=teleop,
                    on_exit=[
                        EmitEvent(
                            event=Shutdown(reason="Motor keyboard demo finished")
                        )
                    ],
                )
            ),
            RegisterEventHandler(
                OnProcessExit(
                    target_action=driver,
                    on_exit=[
                        EmitEvent(
                            event=Shutdown(reason="Motor driver exited")
                        )
                    ],
                )
            ),
        ]
    )
