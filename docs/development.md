# Development

This is a ROS 2 Jazzy `colcon` workspace. For end-user setup, see
[installation](installation.md); for device behavior, see
[robot operation](robot-operation.md).

## Workspace layout

```text
src/
  aibot_motor_board/           Motor-board protocol, driver, odometry, IMU
  aibot_camera/                OV5647 still capture, image stream, camera launch
  aibot_lidar/                 Robot-specific YDLIDAR launch configuration
  aibot_bringup/               Combined launch for motor-board, lidar, and camera modules
  aras/                        Project-specific robot model and SLAM launch
  ydlidar_ros2_driver/         Pinned upstream checkout from config/ros.repos
command_center/                Command-center Docker/RViz configuration
aibot_backup/                  Historical ROS 1 files, ignored by colcon
config/                        Installer-level configuration and ROS source manifest
install.sh                     Platform, dependency, and udev setup
```

`aibot_motor_board` owns the AIBOT board protocol, motor driver, odometry and
IMU publishing. `aibot_camera` owns camera capture/streaming.
`aibot_lidar` contains the robot-specific launch configuration for the
upstream YDLIDAR ROS driver. `aibot_bringup` composes the motor-board, lidar,
and camera module launches without duplicating their node configuration.
`teleop_twist_keyboard` provides interactive keyboard control separately from
robot bringup. `aras` retains the project robot model and SLAM launch.

The upstream YDLIDAR ROS driver URL and exact commit are tracked in
`config/ros.repos`. After running `install.sh` (which installs `vcstool`),
import it into the workspace:

```bash
vcs import src < config/ros.repos
```

The source checkout is gitignored. The YDLIDAR SDK is separate from the ROS
driver and remains installed by `install.sh` from its own pinned revision.

## Build and test

Build from the repository root in a fresh shell that has not sourced this
workspace's `install/setup.bash`. Source the workspace only after the build;
otherwise colcon can warn that packages override themselves.

```bash
source /opt/ros/jazzy/setup.bash
vcs import src < config/ros.repos
colcon build --base-paths src
source install/setup.bash
```

Run the local package tests with colcon:

```bash
colcon test --base-paths src --packages-select aibot_motor_board aibot_camera aras
colcon test-result --verbose
```

Or run the Python tests directly:

```bash
source /opt/ros/jazzy/setup.bash
PYTHONPATH="src/aibot_motor_board:$PYTHONPATH" \
  python3 -m pytest src/aibot_motor_board/test
PYTHONPATH="src/aibot_camera:$PYTHONPATH" \
  python3 -m pytest src/aibot_camera/test
```

These tests cover the motor-board protocol/driver, camera processing and
stream handling, and robot description configuration. They do not replace
hardware tests for motor direction, stop behavior, odometry, sensor
calibration, mapping, or camera capture.

### Synthetic SLAM smoke test

After building and sourcing the workspace, the optional
`src/aras/test/slam_smoke.py` script launches SLAM with `start_robot:=false`,
publishes synthetic `/scan` and odometry TF, checks `/map` and TF, and saves a
test map. It does not open the robot's serial devices or publish `/cmd_vel`.
Run it on a ROS domain that no other process is using, restricted to localhost:

```bash
ROS_DOMAIN_ID=211 ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST \
  python3 src/aras/test/slam_smoke.py
```

Change `211` if that domain is in use. The script writes
`slam-integration.log`, `synthetic_map.yaml`, and `synthetic_map.pgm` in
`src/aras/test/`; these are test output, not a real map. ROS also writes its
normal launch logs under `~/.ros/log`.

## Package conventions

- Keep hardware-specific code and launches in the corresponding package under
  `src/`.
- `aibot_motor_board` is an `ament_python` package and provides a local pattern
  for package metadata, launch installation, udev rules, entry points, and
  tests.
- `aibot_lidar` owns robot-specific lidar launch/configuration; the upstream
  driver remains a separate dependency pinned by `config/ros.repos`.
- `aibot_bringup` should compose module launches rather than duplicate node
  configuration.
- Keep camera implementation in `aibot_camera`.
- Track OS and ROS dependencies in `package.xml` and in `install.sh` where the
  installer installs system dependencies.
- Keep launch parameters and user-facing behavior documented in
  [robot operation](robot-operation.md), and record hardware evidence and
  unresolved assumptions in the [hardware reference](hardware-reference.md).
- The `aras` model publishes the supplied, unverified sensor transforms for
  experimental mapping. Measure and validate them before relying on them.

## Hardware validation

Hardware validation can move the robot and can stress the Raspberry Pi power
connection. Before driving tests, raise the wheels, use conservative
velocities, and verify an explicit stop. Do not claim units, directions, or
sensor calibration from software tests alone.

See [hardware reference](hardware-reference.md) for what has and has not been
confirmed. See [troubleshooting](troubleshooting.md) for common bench and
network failures.
