# Development

This is a ROS 2 Jazzy `colcon` workspace. For end-user setup, see
[installation](installation.md); for device behavior, see
[robot operation](robot-operation.md).

## Workspace layout

```text
src/
  aibot_base/                 Motor-board protocol, ROS driver, keyboard demo
  aibot_demos/                Lidar, camera, and combined launch files
  ydlidar_ros2_driver/        Pinned upstream checkout, installed by install.sh
command_center/               Laptop-side Docker/RViz configuration
config/                       Installer-level device/network configuration
install.sh                    Platform, dependency, source, and udev setup
```

The upstream YDLIDAR driver is checked out at a pinned commit by
`install.sh`. It may be ignored by Git and need not be present in a fresh clone
until the installer runs.

## Build and test

Build from the repository root:

```bash
source /opt/ros/jazzy/setup.bash
colcon build --base-paths src
source install/setup.bash
```

Run the `aibot_base` package tests with colcon:

```bash
colcon test --base-paths src --packages-select aibot_base
colcon test-result --verbose
```

Or run the Python tests directly:

```bash
source /opt/ros/jazzy/setup.bash
PYTHONPATH="src/aibot_base:$PYTHONPATH" \
  python3 -m pytest src/aibot_base/test
```

These tests cover protocol handling and driver/teleop logic. They do not
replace hardware tests for motor direction, stop behavior, odometry, sensor
calibration, or camera capture.

## Package conventions

- Keep hardware-specific code in the appropriate ROS package under `src/`.
- `aibot_base` is an `ament_python` package and is a useful local pattern for
  package metadata, launch installation, udev rules, entry points, and tests.
- `aibot_demos` should remain a launch/demo package; it uses standard camera
  and upstream YDLIDAR nodes rather than reimplementing device drivers.
- Track OS and ROS dependencies in `package.xml` and in `install.sh` where the
  installer installs system dependencies.
- Keep launch parameters and user-facing behavior documented in
  [robot operation](robot-operation.md), and record hardware evidence and
  unresolved assumptions in the [hardware reference](hardware-reference.md).
- Do not add a TF based on an estimated sensor mount. Measure the mount and
  document frame conventions before publishing it.

## Hardware validation

Hardware validation can move the robot and can stress the Raspberry Pi power
connection. Before driving tests, raise the wheels, use conservative
velocities, and verify an explicit stop. Do not claim units, directions, or
sensor calibration from software tests alone.

See [hardware reference](hardware-reference.md) for what has and has not been
confirmed. See [troubleshooting](troubleshooting.md) for common bench and
network failures.
