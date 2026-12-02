# Development

This is a ROS 2 Jazzy `colcon` workspace. For end-user setup, see
[installation](installation.md); for device behavior, see
[robot operation](robot-operation.md).

## Workspace layout

```text
robot/                     Everything installed on or used to build the robot
  src/
    aibot_motor_board/     Motor protocol, driver, odometry, IMU, and udev rule
    aibot_camera/          OV5647 still capture, image stream, and launch
    aibot_lidar/           Lidar launch and lidar udev rule
    aibot_description/     Robot Xacro, mesh, and state-publisher launch
    aibot_bringup/         Combined motor-board, lidar, and camera launch
    ydlidar_ros2_driver/   Pinned upstream checkout from ros.repos
  ros.repos               Pinned upstream ROS source manifest
  install.sh              Robot OS, dependency, udev, and workspace setup
  build-workspace.sh      Pinned source import and clean workspace build
  pi-image/               Raspberry Pi image builder and Wi-Fi helper
command_center/            Docker and RViz configuration for another computer
docs/                      User and developer guides
```

Run the robot-side scripts from `robot/`; the ROS workspace is built in that
directory. `command_center/` is separate and contains only the workstation
monitoring setup.

`aibot_motor_board` owns the AIBOT board protocol, motor driver, odometry, and
IMU publishing. `aibot_camera` owns camera capture and streaming.
`aibot_lidar` contains the robot-specific launch configuration for the
upstream YDLIDAR ROS driver. `aibot_description` owns the robot model and
publishes its description and fixed-link transforms. `aibot_bringup` composes
the module launches without duplicating their node configuration.

The upstream YDLIDAR ROS driver URL and exact commit are tracked in
`robot/ros.repos`. The installer imports this source and builds the workspace.
To repeat that build after source changes, run from the repository root:

```bash
cd robot
./build-workspace.sh
```

The helper imports the pinned source if needed and builds against only the
ROS underlay, avoiding stale workspace overlays in the build environment. The
source checkout is gitignored. The YDLIDAR SDK is separate from the ROS driver
and is installed by `install.sh` from its own pinned revision.

## Build and test

The installer performs the initial build. For later builds, use
`robot/build-workspace.sh`; it prepares a clean ROS underlay environment
itself. New terminals load the workspace overlay from the user's `.bashrc`.

```bash
cd robot
./build-workspace.sh
```

Run the local package tests with colcon:

```bash
cd robot
colcon test --base-paths src --packages-select aibot_motor_board aibot_camera
colcon test-result --verbose
```

Or run the Python tests directly:

```bash
cd robot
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
- `aibot_lidar` owns its robot-specific launch and udev rule; the upstream
  driver remains a separate dependency pinned by `robot/ros.repos`.
- `aibot_bringup` should compose module launches rather than duplicate node
  configuration.
- Keep camera implementation in `aibot_camera`.
- Track OS and ROS dependencies in `package.xml` and in `robot/install.sh`
  where the installer installs system dependencies.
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
