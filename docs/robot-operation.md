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
`robot.launch.py` convenience launch starts the base and lidar;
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
service. SSH terminals do not report key release: holding a key relies on
operating-system repeat and stopping may be delayed by the pulse duration and
network or terminal buffering. Space requests an immediate stop, but is not a
physical emergency stop. Keep the wheels raised during first tests, and do not
rely on key release alone to stop safely.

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
subscriber; rotating the RViz view only changes the display. This lidar launch
alone does not publish a `base_link` -> `laser` transform. The experimental
SLAM launch below publishes the supplied model's unverified transform.

## Experimental SLAM

The `aras` package combines the base and lidar with the supplied robot model
and Cartographer 2D:

```bash
ros2 launch aras cartographer.launch.py
```

This opens both serial devices and accepts `/cmd_vel`, but does not command
motion. Do not start it alongside another base or lidar driver. If those
drivers are already running, use `start_robot:=false` instead. Do not run
another robot-state publisher or SLAM node for the same frames.

The base publishes `odom` -> `base_link`; the model supplies fixed links
including `base_link` -> `base_footprint` -> `laser`; Cartographer uses
odometry and the original `/scan` and publishes `map` -> `odom` and `/map`.
It does not use the unverified IMU. The model's lidar
offset and rotation are **unverified**; verify the mount, scan direction and
odometry before trusting a map or using it for navigation. The supplied model
places the laser at `(0.0493, 0, 0.115)` metres and `(0, 0, 3.14)` radians
relative to `base_footprint`. Override these values with measured values:

```bash
ros2 launch aras cartographer.launch.py laser_xyz:="0.0493 0 0.115" laser_rpy:="0 0 3.14"
```

Use the [command_center SLAM view](command-center-monitoring.md#view-a-slam-map)
to display `/map` and `/scan`. After checking movement and stopping behavior as
described above, move slowly around the area and observe the map. In another
sourced terminal, save it:

```bash
ros2 run nav2_map_server map_saver_cli -f ~/myagv_map
```

This writes occupancy-map files, not a Cartographer state for resuming mapping.

The original SLAM Toolbox launch remains available as
`ros2 launch aras slam.launch.py`, but it rejects scans when their number of
readings changes, as observed with this lidar. Use only one SLAM launch at a
time. It uses upstream asynchronous mapping parameters by default; supply
`slam_params_file:=/absolute/path/to/params.yaml` to tune them.

## Camera

After building and sourcing the workspace, start the OV5647 camera stream:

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

The default media device `/dev/media4` and entity `ov5647 10-0036` match the
tested robot but can differ after a reboot or on another system. Use
`v4l2-ctl --list-devices` to find the `unicam` media device and
`media-ctl -d /dev/mediaN -p` to find the OV5647 entity, then pass `--media`
and `--sensor` as needed for still capture, or `media:=...` and `sensor:=...`
for the launch. The capture account needs access to the media, sensor and
video devices (normally via the `video` group). This is specific to the
OV5647/Unicam path.

## Combined launches

`robot.launch.py` includes the base driver and lidar demo:

```bash
ros2 launch aibot_demos robot.launch.py
```

The combined launch does not issue movement commands, but includes the motor
driver. Camera streaming is started separately. For initial bring-up, launch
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
- The `aras` robot model publishes sensor transforms, but their mounting
  geometry has not been measured or validated for this robot.
- The camera stream uses experimental manual exposure and basic software
  image processing; its colour and timing are not calibrated.

More background and explicit verification status are in the
[hardware reference](hardware-reference.md).
