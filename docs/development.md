# Development

This is a ROS 2 Jazzy `colcon` workspace. For end-user setup, see
[installation](installation.md); for device behavior, see
[robot operation](robot-operation.md).

## Workspace layout

```text
src/
  aibot_motor_board/       Motor-board protocol, driver, odometry, and IMU
  aibot_camera/            OV5647 still capture, image stream, and launch
  aibot_lidar/             Robot-specific YDLIDAR launch configuration
  aibot_description/       Robot Xacro, mesh, and robot_state_publisher launch
  aibot_bringup/           Combined motor-board, lidar, and camera launch
  ydlidar_ros2_driver/     Pinned upstream checkout from config/ros.repos
command_center/            Docker and RViz configuration
aibot_backup/              Historical ROS 1 files, ignored by colcon
config/                    Installer configuration and ROS source manifest
pi-image/                   Raspberry Pi image build and Wi-Fi helper
install.sh                 Platform, dependency, udev, and workspace setup
build-workspace.sh         Pinned source import and clean workspace build
```

`aibot_motor_board` owns the AIBOT board protocol, motor driver, odometry, and
IMU publishing. `aibot_camera` owns camera capture and streaming.
`aibot_lidar` contains the robot-specific launch configuration for the
upstream YDLIDAR ROS driver. `aibot_description` owns the robot model and
publishes its description and fixed-link transforms. `aibot_bringup` composes
the module launches without duplicating their node configuration.

The upstream YDLIDAR ROS driver URL and exact commit are tracked in
`config/ros.repos`. The installer imports this source and builds the workspace.
To repeat that build after source changes, run:

```bash
./build-workspace.sh
```

The helper imports the pinned source if needed and builds against only the
ROS underlay, avoiding stale workspace overlays in the build environment. The
source checkout is gitignored. The YDLIDAR SDK is separate from the ROS driver
and is installed by `install.sh` from its own pinned revision.

## Build and test

The installer performs the initial build. For later builds, use
`./build-workspace.sh`; it prepares a clean ROS underlay environment itself.
New terminals load the workspace overlay from the user's `.bashrc`.

```bash
./build-workspace.sh
```

Run the local package tests with colcon:

```bash
colcon test --base-paths src --packages-select aibot_motor_board aibot_camera
colcon test-result --verbose
```

Or run the Python tests directly:

```bash
PYTHONPATH="src/aibot_motor_board:$PYTHONPATH" \
  python3 -m pytest src/aibot_motor_board/test
PYTHONPATH="src/aibot_camera:$PYTHONPATH" \
  python3 -m pytest src/aibot_camera/test
```

These tests cover the motor-board protocol and driver, and camera processing
and stream handling. They do not replace hardware tests for motor direction,
stop behavior, odometry, sensor calibration, or camera capture.

## Package conventions

- Keep hardware-specific code and launches in the corresponding package
  under `src/`.
- `aibot_motor_board` is an `ament_python` package and provides a local
  pattern for package metadata, launch installation, udev rules, entry points,
  and tests.
- `aibot_lidar` owns robot-specific lidar launch/configuration; the upstream
  driver remains a separate dependency pinned by `config/ros.repos`.
- `aibot_bringup` should compose module launches rather than duplicate node
  configuration.
- Keep camera implementation in `aibot_camera`.
- Track OS and ROS dependencies in `package.xml` and in `install.sh` where
  the installer installs system dependencies.
- Keep launch parameters and user-facing behavior documented in
  [robot operation](robot-operation.md), and record hardware evidence and
  unresolved assumptions in the [hardware reference](hardware-reference.md).

## Hardware validation

Hardware validation can move the robot and can stress the Raspberry Pi power
connection. Before driving tests, raise the wheels, use conservative
velocities, and verify an explicit stop. Do not claim units, directions, or
sensor calibration from software tests alone.

See [hardware reference](hardware-reference.md) for what has and has not been
confirmed. See [troubleshooting](troubleshooting.md) for common bench and
network failures.
