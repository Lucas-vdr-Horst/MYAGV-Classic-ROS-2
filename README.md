# ARAS MyAGV

ROS 2 Jazzy workspace for the older Elephant Robotics MyAGV robot. It
targets Ubuntu Server 24.04 on a Raspberry Pi 4 and includes a motor-board
driver, sensor launch demos, and a command_center RViz monitor.
The project-specific `aras` package provides experimental SLAM.

## Quick start

On the robot, install Ubuntu Server 24.04 (64-bit), clone this repository, and
run:

```bash
./install.sh
vcs import src < config/ros.repos
source /opt/ros/jazzy/setup.bash
colcon build --base-paths src
source install/setup.bash
```

For safe first-time motor bring-up, follow the [robot operation guide](docs/robot-operation.md)
before launching anything that can move the robot.

## Documentation

- [Documentation home](docs/index.md) - choose a guide by task.
- [Installation and setup](docs/installation.md) - prerequisites, install, build, and udev.
- [Robot operation](docs/robot-operation.md) - motors, sensors, topics, launch commands, and safety.
- [command_center monitoring](docs/command-center-monitoring.md) - Docker, RViz, ROS networking.
- [Troubleshooting](docs/troubleshooting.md) - common hardware and ROS issues.
- [Hardware reference](docs/hardware-reference.md) - board protocol, observations, and unknowns.
- [Development](docs/development.md) - workspace structure, tests, and package workflow.

## Project status

Motor control and experimental camera capture and streaming have been exercised
on the robot. Camera image quality and timing, odometry, IMU calibration,
sensor mounting transforms, and lidar model identification remain incomplete or
unverified. The supplied model's transforms must be checked before trusting
maps. Read the operation and hardware guides before using sensor data for autonomy.

## License

The project-maintained ROS 2 packages are licensed under the GNU General Public
License v3.0 or (at your option) any later version. See [LICENSE](LICENSE).
Third-party packages and vendored sources retain their own licenses; in
particular, the YDLIDAR ROS 2 driver is separately licensed under MIT.
