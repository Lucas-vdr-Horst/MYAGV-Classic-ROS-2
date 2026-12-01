# MYAGV Classic ROS 2 documentation

The project [README on GitHub](https://github.com/Lucas-vdr-Horst/MYAGV-Classic-ROS-2#readme)
gives a short getting-started path. These guides cover the details and
alternatives.

## Choose a guide

| If you want to... | Read... |
| --- | --- |
| Install Ubuntu and set up the robot now | [Installation](installation.md) |
| Build a flashable Raspberry Pi image or configure one when available | [Raspberry Pi image](raspberry-pi-image.md) |
| Start the robot's drivers and test hardware | [Robot operation](robot-operation.md) |
| View robot topics in RViz from another computer | [Command-center monitoring](command-center-monitoring.md) |
| Diagnose a problem | [Troubleshooting](troubleshooting.md) |
| Understand the hardware and known unknowns | [Hardware reference](hardware-reference.md) |
| Build, test, or change the ROS packages | [Development](development.md) |

## Project status

The current workspace provides motor-board control and feedback, a
robot-specific lidar configuration, and experimental camera capture and
streaming. Basic forward and sideways movement and turning have been
demonstrated.

Mapping and autonomous navigation are future work; this project does not yet
provide a verified navigation stack. Odometry, IMU calibration, camera image
quality, and sensor mounting details also remain incomplete or unverified.
Seeing data in ROS or RViz does not mean the sensors are calibrated. Read the
[safety notes](robot-operation.md#safety-first) before operating the robot and
the [hardware reference](hardware-reference.md) before relying on sensor data.
