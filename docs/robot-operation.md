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

The installer imports the pinned ROS driver and builds the workspace. New
terminals automatically load the ROS and workspace environments. To rebuild
after changing source files, run this from the repository's `robot/` folder:

```bash
cd ~/myagv_classic_ros_2/robot
./build-workspace.sh
```

Use the motor and sensor launches in separate terminals as needed. The
`aibot_bringup` convenience launch also starts `robot_state_publisher`, which
publishes `/robot_description` and the model's fixed-link transforms for RViz.
It does not itself command motion.

## Base driver

Start the motor board driver:

```bash
ros2 launch aibot_motor_board motor_board.launch.py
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

### Keyboard teleoperation

Install `teleop_twist_keyboard` with `install.sh`, then run it in an
interactive terminal after the robot driver is running:

```bash
ros2 run teleop_twist_keyboard teleop_twist_keyboard
```

The node prints its key map and controls when it starts. It requires an
interactive terminal and must not be launched as a background service. The
motor driver clamps commanded speed and zeros output after 0.25 seconds
without a command, but this is not a physical emergency stop. Keep the wheels
raised for first tests, use conservative speeds, and verify stopping behavior.

### Quick odometry experiment

Start the base driver and teleoperation in separate terminals, then start the
recorder in a third:

```bash
ros2 run aibot_motor_board measure_odometry
```

Choose forward, backward, left/right strafe, or clockwise/counter-clockwise
rotation. The recorder snapshots `/odom` before and after each manually driven
trial; stop the robot before confirming each snapshot, then enter the tape-
measured distance in metres or turn angle in degrees. Translation trials report
along-axis error and cross-axis drift; rotation trials report angle error and
translation drift. Results are printed and saved after each trial to a
timestamped CSV in the current directory. For a quick check, try a measured
1 m forward move, a 1 m sideways move, and a slow full rotation from a marked
heading. Repeat each if time permits.

Use a flat, clear area, secure the robot against unintended movement between
trials, and keep the speed low. This tool only records odometry; it does not
command the robot. The rotation estimate unwraps successive yaw samples, so
turn slowly enough that the robot does not rotate by half a turn between
odometry messages. This is a practical check, not a calibration procedure.

## Lidar

Start the lidar:

```bash
ros2 launch aibot_lidar lidar.launch.py
```

It reads `/dev/ydlidar`, uses 115200 baud and publishes best-effort
`sensor_msgs/msg/LaserScan` on `/scan` in frame `laser`. The current launch
uses single-channel mode, a 0.1-12 m range, `support_motor_dtr: true`, and
`inverted:=true` by default. Change the scan-angle setting for a comparison
only after stopping the existing launch:

```bash
ros2 launch aibot_lidar lidar.launch.py inverted:=false
```

Hardware testing showed plausible full-circle scans at about 11.6 Hz with the
current motor setting; this does not confirm the exact lidar model or requested
frequency. Fixed resolution is disabled because the SDK otherwise drops points
when the scan size changes during motor spin-up. Read the
[hardware reference](hardware-reference.md#lidar-observations) before relying
on scan geometry.

The scan direction setting changes the published data and affects every
subscriber; rotating the RViz view only changes the display. This lidar launch
alone does not publish a `base_link` -> `laser` transform. Validate the sensor
mounting and TF setup before using scan geometry in downstream applications.

## Camera

With the workspace installed, start the OV5647 camera stream independently
when needed:

```bash
ros2 launch aibot_camera camera.launch.py
```

It publishes 640x480 `rgb8` images on `/camera/image_raw` as
`sensor_msgs/msg/Image` with sensor-data QoS (best effort, volatile).
It also publishes JPEG images to `/camera/image_raw/compressed` as
`sensor_msgs/msg/CompressedImage` for compatible image transport subscribers.
JPEG encoding runs only while that topic has subscribers. Adjust compression
with the `jpeg_quality` launch argument (1–100, default 80). The raw topic
remains available to subscribers that need uncompressed images.
The frame ID defaults to `camera_optical_frame`. The timestamp is the ROS
clock time when a complete raw frame has been read, not the sensor exposure
time. There is no `/camera/camera_info` or calibrated transform for the
`camera_optical_frame`; intrinsics and mounting transforms are not calibrated.

Check the stream in another sourced shell:

```bash
ros2 topic info /camera/image_raw
ros2 topic hz /camera/image_raw
```

The stream rate depends on capture and processing load; it is not fixed.
Consumers must use a compatible best-effort QoS profile. The stream and still
capture require exclusive camera access, so stop the stream before taking a
still. To capture one PNG:

```bash
ros2 run aibot_camera capture_photo photo.png
```

The output must not already exist. The command captures raw Bayer data directly
from the sensor, applies simple brightness scaling and demosaicing, and saves
the image as PNG. It does not use automatic exposure, white balance, or the
Raspberry Pi ISP, so colours and low-light quality may be imperfect. Adjust
the sensor controls with, for example, `--exposure 800 --gain 64`; use
`--help` for all options. Exposure and gain values are sensor controls, not
physical units. The driver may clamp requested values to its current limits.
Check the actual settings with `v4l2-ctl -d /dev/v4l-subdevN --list-ctrls`
after capture configuration. For streaming, set launch arguments, for example
`ros2 launch aibot_camera camera.launch.py exposure:=400 gain:=64`.

By default, the capture command and stream search `/dev/media*` for the media
graph containing the configured OV5647 sensor and `unicam-image` entity. This
avoids relying on media device numbering, which can differ between boots and
systems. To override discovery, pass `--media /dev/mediaN` for still capture
or `media:=/dev/mediaN` for the launch; use `--sensor` or `sensor:=...` if the
sensor entity name differs from `ov5647 10-0036`. Use
`v4l2-ctl --list-devices` and `media-ctl -d /dev/mediaN -p` to inspect the
camera graph. The capture account needs access to the media, sensor and video
devices (normally via the `video` group). This is specific to the
OV5647/Unicam path.

## Combined launches

`aibot_bringup` includes the robot-description, motor-board, lidar, and camera
module launches:

```bash
ros2 launch aibot_bringup robot.launch.py
```

The combined launch does not issue movement commands, but includes the motor
driver and camera stream. Run keyboard teleoperation separately in an
interactive terminal. For initial bring-up, launch components individually so
failures are easier to isolate.

## Known limitations

- `/odom` integrates reported body velocity rather than wheel positions and
  will drift. Velocity units and yaw-rate calibration are not fully confirmed.
- IMU orientation is unknown, magnetometer values are not published, and gyro
  units/axes have not been verified. Do not fuse this stream into localization
  without validation.
- The lidar model and mounting geometry are not confirmed. The observed
  approximately 180-degree relationship between the robot front and `laser`
  +X is preliminary, not a transform.
- The camera stream uses experimental manual exposure and basic software
  image processing; its colour and timing are not calibrated.

More background and explicit verification status are in the
[hardware reference](hardware-reference.md).
