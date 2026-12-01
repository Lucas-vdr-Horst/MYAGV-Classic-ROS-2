# MYAGV Classic ROS 2 documentation

The project [README on GitHub](https://github.com/Lucas-vdr-Horst/MYAGV-Classic-ROS-2#readme)
describes the short image-based happy path. These guides cover the details
and alternatives.

## Choose a guide

| If you want to... | Read... |
| --- | --- |
| Set up the Raspberry Pi with the prebuilt image | [Raspberry Pi image](raspberry-pi-image.md) |
| Install on an existing Ubuntu system | [Installation](installation.md) |
| Start the robot's drivers and test hardware | [Robot operation](robot-operation.md) |
| View robot topics in RViz from another computer | [Command-center monitoring](command-center-monitoring.md) |
| Diagnose a problem | [Troubleshooting](troubleshooting.md) |
| Understand the hardware and known unknowns | [Hardware reference](hardware-reference.md) |
| Build, test, or change the ROS packages | [Development](development.md) |

## Project status

The project provides ROS 2 support for motor control and experimental camera
capture/streaming, together with a robot-specific lidar configuration.
Odometry, IMU calibration, camera image quality, and sensor mounting details
remain incomplete or unverified. Read the
[safety notes](robot-operation.md#safety-first) before operating the robot and
the [hardware reference](hardware-reference.md) before relying on sensor data.
