# Robot operation

This guide describes the current ROS 2 launches and their known limits. If the
workspace is not installed yet, begin with [installation](installation.md).
For symptom-based diagnostics, see [troubleshooting](troubleshooting.md).

## Safety first

The motor node accepts commands on `/cmd_vel`. Any ROS node on the same
unsecured ROS network may be able to publish commands. Keep the robot on a
trusted network.

Before first motor tests, secure the robot with its wheels clear of the ground,
check the board's USB and GPIO/power connections, and keep speeds low. Verify
the command direction and stop behavior before putting the robot on the
floor. The board and robot have moved during hardware tests. A loose GPIO
power connection has caused a Raspberry Pi reboot.

## Build and environment

From the repository root:

```bash
source /opt/ros/jazzy/setup.bash
colcon build --base-paths src
source install/setup.bash
```

Use the motor and sensor launches in separate terminals as needed. The
`robot.launch.py` convenience launch starts the base and both sensor demos;
it does not itself command motion.

## Base driver

Start the motor board driver:

```bash
ros2 launch aibot_base base.launch.py
```

The driver is the only process that should own the motor board serial device.
It uses `/dev/linobase` at 57600 baud, exchanges the board's rosserial
protocol, and publishes:

| Name | ROS type | Description |
| --- | --- | --- |
| `/cmd_vel` | `geometry_msgs/msg/Twist` | Body velocity command input |
| `/odom` | `nav_msgs/msg/Odometry` | Integrated board velocity estimate |
| `/imu/data_raw` | `sensor_msgs/msg/Imu` | Board acceleration and angular velocity |
| `odom` -> `base_link` | TF | Published by default by the base driver |

Default driver parameters:

| Parameter | Default | Meaning |
| --- | ---: | --- |
| `device` | `/dev/linobase` | Motor serial device |
| `baud_rate` | `57600` | Serial baud rate |
| `publish_rate` | `20.0` | Command/driver update rate in Hz |
| `command_timeout` | `0.25` | Seconds without a command before output is zeroed |
| `max_linear_speed` | `0.25` | Maximum combined planar speed |
| `max_angular_speed` | `1.0` | Maximum angular speed |
| `odom_frame` | `odom` | Odometry frame |
| `base_frame` | `base_link` | Robot base frame |
| `publish_tf` | `true` | Publish `odom` -> `base_link` |
| `publish_imu` | `true` | Publish raw IMU topic |
| `imu_frame` | `imu_link` | Frame identifier on the IMU message |

The driver sends zero commands on shutdown. Do not treat the timeout or
shutdown behavior as a substitute for a physical emergency stop.

### Keyboard motor demo

Run this in an interactive terminal:

```bash
ros2 launch aibot_base base_demo.launch.py
```

Tap **W/S** to move forward/back, **A/D** to strafe, and **J/L** to rotate.
**Space** sends a stop; **Q** exits. Each motion key issues a short 0.3-second
pulse; tap again to continue. The demo uses lower speed limits than the normal
driver launch. It needs a real terminal and is not suitable for a background
service. Keep the wheels raised during first tests.

## Lidar

Start the lidar:

```bash
ros2 launch aibot_demos lidar.launch.py
```

It reads `/dev/ydlidar`, uses 115200 baud and publishes best-effort
`sensor_msgs/msg/LaserScan` on `/scan` in frame `laser`. The current launch
uses single-channel mode, a 0.1-12 m range, `support_motor_dtr: true`, and
`inverted:=true` by default. Change the scan-angle setting for a comparison
only after stopping the existing launch:

```bash
ros2 launch aibot_demos lidar.launch.py inverted:=false
```

Hardware testing showed plausible full-circle scans at about 11.6 Hz with the
current motor setting; this does not confirm the exact lidar model or requested
frequency. Fixed resolution is disabled because the SDK otherwise drops points
when the scan size changes during motor spin-up. Read the
[hardware reference](hardware-reference.md#lidar-observations) before relying
on scan geometry.

The scan direction setting changes the published data and affects every
subscriber; rotating the RViz view only changes the display. No `base_link` ->
`laser` transform is published. Measure the sensor mount before using `/scan`
for mapping or navigation.

## Camera

The camera launch accepts a camera index/name and requested dimensions:

```bash
ros2 launch aibot_demos camera.launch.py camera:=0 width:=640 height:=480
```

It uses `camera_ros` and exposes `/image_raw` and `/camera_info`. On the tested
robot, `camera_ros` detected the camera but its libcamera worker crashed before
publishing images; `v4l2_camera` published all-zero sampled images. Therefore
the camera demo is experimental and not currently usable. Camera intrinsics
and mounting transforms are not calibrated.

## Combined launches

`sensors.launch.py` starts the lidar and camera demos:

```bash
ros2 launch aibot_demos sensors.launch.py
```

`robot.launch.py` includes the base driver and both sensor demos:

```bash
ros2 launch aibot_demos robot.launch.py
```

The combined launch does not issue movement commands, but includes the motor
driver and the experimental camera node. For initial bring-up, launch
components individually so failures are easier to isolate.

## Known limitations

- `/odom` integrates reported body velocity rather than wheel positions and
  will drift. Velocity units and yaw-rate calibration are not fully confirmed.
- IMU orientation is unknown, magnetometer values are not published, and gyro
  units/axes have not been verified. Do not fuse this stream into localization
  without validation.
- The lidar model and mounting geometry are not confirmed. The observed
  approximately 180-degree relationship between the robot front and `laser`
  +X is preliminary, not a transform.
- No sensor-to-base static transforms or URDF are currently provided.
- The tested camera driver path does not produce a usable image stream.

More background and explicit verification status are in the
[hardware reference](hardware-reference.md).
