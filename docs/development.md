# Development

This is a ROS 2 Jazzy `colcon` workspace. For end-user setup, see
[installation](installation.md); for device behavior, see
[robot operation](robot-operation.md).

## Workspace layout

```text
src/
  aibot_base/                 Motor-board protocol, ROS driver, keyboard demo
  aibot_camera/               OV5647 still capture, image stream, camera launch
  aibot_demos/                Lidar and combined launches
  aras/                       Project-specific robot model and SLAM launch
  ydlidar_ros2_driver/        Pinned upstream checkout, installed by install.sh
command_center/               Command-center Docker/RViz configuration
aibot_backup/                 Historical ROS 1 files, ignored by colcon
config/                       Installer-level device/network configuration
install.sh                    Platform, dependency, source, and udev setup
```

`aibot_base` owns the motor-board protocol, base driver, teleoperation and
base launch files. `aibot_camera` owns sensor configuration, raw image
processing, PNG capture, the ROS image publisher and camera launch.
`aibot_demos` composes the base and upstream YDLIDAR launches. Camera streaming
is started separately and is not included in the combined launches.
`aras` builds on these reusable packages and contains the supplied robot model
and SLAM launch.
`ydlidar_ros2_driver` is the upstream ROS driver for the lidar.

The upstream YDLIDAR driver is checked out at a pinned commit by
`install.sh`. It may be ignored by Git and need not be present in a fresh clone
until the installer runs.

## Build and test

Build from the repository root in a fresh shell that has not sourced this
workspace's `install/setup.bash`. Source the workspace only after the build;
otherwise colcon can warn that packages override themselves.

```bash
source /opt/ros/jazzy/setup.bash
colcon build --base-paths src
source install/setup.bash
```

Run the local package tests with colcon:

```bash
colcon test --base-paths src --packages-select aibot_base aibot_camera aras
colcon test-result --verbose
```

Or run the Python tests directly:

```bash
source /opt/ros/jazzy/setup.bash
PYTHONPATH="src/aibot_base:$PYTHONPATH" \
  python3 -m pytest src/aibot_base/test
PYTHONPATH="src/aibot_camera:$PYTHONPATH" \
  python3 -m pytest src/aibot_camera/test
```

These tests cover protocol handling, driver/teleop logic, camera processing
and stream handling, and robot description configuration. They do not replace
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

- Keep hardware-specific code in the appropriate ROS package under `src/`.
- `aibot_base` is an `ament_python` package and is a useful local pattern for
  package metadata, launch installation, udev rules, entry points, and tests.
- `aibot_camera` implements experimental raw-sensor still capture and
  streaming rather than an ISP-based camera driver.
- `aibot_demos` composes existing nodes; camera implementation belongs in
  `aibot_camera`.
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
