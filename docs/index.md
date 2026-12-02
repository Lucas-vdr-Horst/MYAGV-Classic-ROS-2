# MYAGV Classic ROS 2 documentation

The project [README on GitHub](https://github.com/Lucas-vdr-Horst/MYAGV-Classic-ROS-2#readme)
introduces the project and links to the quick start. These guides are grouped
by what you are setting up: the robot, its command-center workstation, or the
software itself.

## Set up and use the robot

| If you want to... | Read... |
| --- | --- |
| Install on an existing Ubuntu system | [Install on the robot](installation.md) |
| Build or flash a Raspberry Pi image, or configure Wi-Fi | [Raspberry Pi image](raspberry-pi-image.md) |
| Start drivers and test hardware | [Operate the robot](robot-operation.md) |
| Diagnose a robot-side problem | [Troubleshooting](troubleshooting.md) |

Robot software, source packages, and image-building tools are grouped under
the repository's `robot/` folder.

## Set up the command center

The command-center computer runs RViz and ROS tools separately from the robot.
Follow [command-center monitoring](command-center-monitoring.md) to install
and run its Docker-based setup.

## Develop or understand the project

| If you want to... | Read... |
| --- | --- |
| Build, test, or change the ROS packages | [Development](development.md) |
| Understand hardware observations and unknowns | [Hardware reference](hardware-reference.md) |

## Project status

The robot workspace provides motor-board control and feedback, a
robot-specific lidar configuration, and experimental camera capture and
streaming. Basic forward and sideways movement and turning have been
demonstrated.

Mapping and autonomous navigation are future work; this project does not yet
provide a verified navigation stack. Odometry, IMU calibration, camera image
quality, and sensor mounting details also remain incomplete or unverified.
Seeing data in ROS or RViz does not mean the sensors are calibrated. Read the
[safety notes](robot-operation.md#safety-first) before operating the robot and
the [hardware reference](hardware-reference.md) before relying on sensor data.
