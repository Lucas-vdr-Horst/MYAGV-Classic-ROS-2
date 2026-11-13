# Project documentation

These guides are maintained with the code. Their links are relative Markdown
links, so they work in the repository browser and in local Markdown viewers.

## Start here

- Setting up a new robot? Start with [installation](installation.md), then
  follow [robot operation](robot-operation.md).
- Monitoring a robot? See [command_center monitoring](command-center-monitoring.md).
- Something is not working? Check [troubleshooting](troubleshooting.md).
- Developing a package? See [development](development.md).
- Looking for hardware measurements or protocol details? See
  [hardware reference](hardware-reference.md).

## Guides

| Guide | Contents |
| --- | --- |
| [Installation and setup](installation.md) | Supported platform, dependencies, install/build, USB rules |
| [Robot operation](robot-operation.md) | Safety, motor driver, lidar, camera capture and topics |
| [command_center monitoring](command-center-monitoring.md) | Docker-based RViz and ROS 2 networking |
| [Troubleshooting](troubleshooting.md) | USB, QoS, camera, lidar, and discovery diagnostics |
| [Hardware reference](hardware-reference.md) | Verified observations, protocol details, historic image notes, open questions |
| [Development](development.md) | Packages, tests, dependency and upstream-source workflow |

## Scope and status

This is a hardware integration project, not a complete navigation stack. The
camera provides experimental still capture and streaming. SLAM uses the
supplied model's unverified sensor transforms. Odometry and IMU calibration
are preliminary. See [robot operation](robot-operation.md#known-limitations) and the
[hardware reference](hardware-reference.md#open-questions) for details.
