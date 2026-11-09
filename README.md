# MyAGV project for Applied Robotics and Autonomous Systems ACIT4820

This project is based on MyAGV from Elepehant Robotics. Note that it's not the 2023 version of the robot, but the older one.

## Install
1. Flash Ubuntu Server 24.04 LTS (64-bit) onto the SD card.
The robot uses raspberry pi 4.
Raspberry Imager is recommended, it contains the image under "Other general-purpose OS" -> "Ubuntu" -> "Ubuntu Server 24.04 LTS (64-bit)".
Configure your wifi and enable ssh in the Raspberry Imager before flashing the SD card, for the easiest headless setup.
2. Insert the SD card into the Raspberry Pi 4 and power it on.
3. Connect to the Raspberry Pi via SSH using the configured wifi network.
4. Clone this repository:
```bash
git clone https://gitlab.com/Lucas_van_der_Horst/aras_myagv.git
cd aras_myagv
```
5. Run the installation script:
```bash
./install.sh
```
6. Build and source the ROS 2 workspace:
```bash
source /opt/ros/jazzy/setup.bash
colcon build --base-paths src
source install/setup.bash
```

## Base driver (motors, odometry, IMU)

The `aibot_base` package bridges the AIBOT V34 board's rosserial
protocol to ROS 2. `install.sh` installs `python3-serial`, the ROS message/TF
dependencies, and a udev rule that creates `/dev/linobase` for the board's
`AIBOT*` USB serial device. The default rule grants access to the `dialout`
group; add your login to it if necessary, then log out and back in:

```bash
sudo usermod -aG dialout "$USER"
```

Launch the driver after building:
```bash
source /opt/ros/jazzy/setup.bash
source install/setup.bash
ros2 launch aibot_base base.launch.py
```

The node subscribes to standard `geometry_msgs/msg/Twist` on `/cmd_vel`, sends
the command to the board at 20 Hz, and publishes integrated board velocity as
`nav_msgs/msg/Odometry` on `/odom` (with `odom` → `base_link` TF by default).
The board reports body velocity rather than wheel positions, so `/odom` is
dead-reckoned and will drift. The velocity units and yaw-rate calibration have
not yet been fully confirmed.

The same node now also publishes `sensor_msgs/msg/Imu` on `/imu/data_raw`
from board topic `raw_imu` (acceleration and angular velocity). Orientation is
left unknown (`orientation_covariance[0] = -1`) and magnetometer values are
not published in this package. IMU axes and gyro units are not fully verified
yet, so treat this IMU stream as preliminary and validate signs/units before
fusing it into localization.

The default command limits are 0.25 m/s (combined planar speed) and 1.0 rad/s.
Commands time out after 0.25 seconds and are replaced with zero; shutdown sends
repeated zero commands. These values can be overridden with ROS parameters.
Before enabling the motors, secure the robot with its wheels clear of the
ground and verify the board's power/GPIO connections. Basic motor control has
been tested on the robot; velocity units, directions, and odometry still need
verification.

### Keyboard demo

After building and sourcing the workspace, run the demo from an interactive
terminal (including an SSH terminal):
```bash
ros2 launch aibot_base base_demo.launch.py
```

The demo starts the motor driver and a keyboard teleop node. Tap **W/S** to
move forward/back, **A/D** to strafe left/right, **J/L** to rotate, **Space**
to stop immediately, and **Q** to exit. Each motion key sends a short 0.3-second
pulse at a conservative speed; tap again to continue moving. The demo uses
lower driver limits than the normal launch. Exiting with Q shuts down both
nodes; Ctrl+C also stops the launch. Keep the wheels clear of the ground while
first testing. Keyboard input requires a real terminal and will not work when
launched as a background service.

If the driver reports that `/dev/linobase` does not exist, first check whether
the motor board is visible to USB and whether Linux created its serial device:
```bash
lsusb -d 10c4:ea60
ls -l /dev/linobase /dev/ttyUSB*
```

If a `/dev/ttyUSB*` device exists but `/dev/linobase` does not, check the board
identity and rule (repeat for each device):
```bash
udevadm info --query=property --name=/dev/ttyUSB0 \
  | grep -E 'ID_VENDOR_ID|ID_MODEL_ID|ID_SERIAL_SHORT'
cat /etc/udev/rules.d/99-aibot-base.rules
```

The expected board is `10c4:ea60` with serial `AIBOT_V34`. To install or
repair just the motor udev rule and apply it to a connected board, without
reinstalling ROS or running an apt upgrade:
```bash
./install.sh --motor-udev-only
ls -l /dev/linobase
```

The normal `./install.sh` also installs and applies this rule. If the board is
not connected during installation, udev will apply the rule when it appears.
If neither `lsusb` nor `/dev/ttyUSB*` shows the board, check the motor board's
USB connection and power. Do not substitute an arbitrary `/dev/ttyUSB*` path:
the lidar may also use one. The demo now shuts down its keyboard node if the
motor driver exits.

## Lidar and camera demos

The `aibot_demos` package contains only launch demos; it uses the standard
`camera_ros` and upstream `ydlidar_ros2_driver` packages rather than
reimplementing either device driver. `install.sh` installs the Jazzy
`camera_ros` binary package and builds the YDLIDAR SDK and ROS 2 driver from
pinned upstream revisions. The YDLIDAR driver is not available as a Jazzy
binary package. Its source checkout in `src/ydlidar_ros2_driver/` is ignored
by Git.

The lidar demo is available with:
```bash
ros2 launch aibot_demos lidar.launch.py
```

The camera and combined demos are experimental and do not yet provide a
working camera stream on this robot:
```bash
ros2 launch aibot_demos camera.launch.py
ros2 launch aibot_demos sensors.launch.py
```

The lidar publishes `/scan` (`sensor_msgs/msg/LaserScan`) in frame `laser`.
Its USB adapter is identified by serial `0001` and exposed as `/dev/ydlidar`;
the installer adds a matching udev rule in `config/99-aibot-lidar.rules`. The
launch file carries over the verified 115200 baud, single-channel mode, and
0.1–12 m range from the old driver setup. The exact lidar model is not yet
identified, so its model type, sample rate, scan direction, and frequency
still need confirmation on the robot before relying on the scan.

On the current robot `support_motor_dtr: true` selects the motor-control
polarity that keeps the lidar spinning during scans. With this setting the
driver published valid 360-degree scans at about 11.6 Hz in a hardware test,
compared with about 2 Hz when it was false. Fixed resolution is disabled:
the SDK fixes the scan size before the motor has settled and otherwise drops
points and repeatedly warns when subsequent scans contain more points.
The `frequency: 8.0` setting is a request, not proof of the actual speed.
Check the lidar's model, motor wiring and power before changing motor-control
settings; a loose GPIO power connection previously caused a Pi reboot.

The scan's left-right direction was checked against physical objects with
`inverted:=true`, which is the launch default. The YDLIDAR setting reverses
scan angles at the source and affects every subscriber, including SLAM. RViz
displays those angles; rotating the view changes only the presentation. To
compare the previous setting, stop the existing lidar launch and run:
```bash
ros2 launch aibot_demos lidar.launch.py inverted:=false
```
The robot's front was observed opposite the `laser` frame's +X axis (red in
RViz), consistent with an approximately 180-degree yaw offset. This observation
is preliminary, not a published transform: the mounting position, orientation
and axes still need measurement before adding `base_link` to `laser` TF or
using the scan for mapping and navigation.

The upstream SDK may log `Fail to get baseplate device information!` during
single-channel startup because device information is not available at that
point. Scans can still work, but the model remains unconfirmed. In this mode
the SDK reports a default "health status good" rather than reading a hardware
health response, so that message is not a hardware diagnostic.

The driver publishes `/scan` with best-effort QoS. A subscriber requesting
reliable QoS cannot receive it and triggers an incompatible QoS warning in the
driver. Check active endpoints with `ros2 topic info -v /scan`; use best effort
in RViz or with the `ros2 topic echo --qos-reliability best_effort` command
below. A transient warning may have come from a subscriber that has since
disconnected or changed its QoS.

The camera node publishes `/image_raw` and `/camera_info`. By default it
requests 640×480 from the first detected camera; select a device or another
resolution with launch arguments, for example:
```bash
ros2 launch aibot_demos camera.launch.py camera:=0 width:=640 height:=480
```

The installed Jazzy `camera_ros` detects the camera but its libcamera worker
crashed before publishing images in testing. `v4l2_camera` published frames,
but the sampled image data were all zero. The camera demo is not yet usable.
Camera intrinsics have not been calibrated.

No static transforms for `base_link` to `laser` or `camera_optical_frame` are
published: the sensor mounting positions and orientations have not been
measured. Measure those offsets before adding transforms or using the sensor
frames for navigation.

The base plus both sensors can be launched as a full robot demo with:
```bash
ros2 launch aibot_demos robot.launch.py
```
This starts the motor base driver but does not command motion. Keep the robot
secured and its wheels raised during initial bring-up.

To reapply only the lidar udev rule after connecting the adapter:
```bash
./install.sh --lidar-udev-only
ls -l /dev/ydlidar
```

## Monitor the robot from a Linux laptop

The laptop Docker workstation runs RViz and ROS command-line tools only. The
robot runs the lidar driver and will run SLAM and other autonomy in the future;
the workstation starts neither robot nodes nor steering controls.

On the robot, start the lidar demo:
```bash
cd ~/aras_myagv
source /opt/ros/jazzy/setup.bash
source install/setup.bash
ros2 launch aibot_demos lidar.launch.py
```

On a Linux laptop with Docker Engine, Docker Compose, an X11 session (or
XWayland), and `xhost` installed, clone this repository and run from its
`command_center` directory. That directory contains only laptop-side files;
the robot's drivers and launch files remain in `src/`.
The `osrf/ros:jazzy-desktop` image used here is available for `amd64` laptops;
an ARM laptop needs a compatible Jazzy desktop image. The X11 permission
commands below assume a standard rootful Docker installation.
```bash
git clone https://gitlab.com/Lucas_van_der_Horst/aras_myagv.git
cd aras_myagv/command_center
export ROS_DOMAIN_ID=0
xhost +si:localuser:root
docker compose up -d --build
docker compose exec ros_monitor bash -c \
  'source /opt/ros/jazzy/setup.bash && exec rviz2 -d /opt/aibot/lidar.rviz'
```

Run these commands from a terminal in the graphical laptop session, not an SSH
session on the robot. The RViz configuration displays `/scan` with best-effort
QoS in the `laser` frame. Software rendering is enabled so the container does
not require GPU device access. Close RViz to return to the terminal. To inspect
ROS topics or scan messages, run:
```bash
docker compose exec ros_monitor bash -c \
  'source /opt/ros/jazzy/setup.bash && ros2 topic list -t'
docker compose exec ros_monitor bash -c \
  'source /opt/ros/jazzy/setup.bash && ros2 topic echo --once --qos-reliability best_effort /scan'
```

The laptop and robot must be on the same reachable network and use the same
`ROS_DOMAIN_ID` (the default is `0`). If you change it, export it in the
robot terminal **before** launching the lidar, and in the laptop terminal
before `docker compose up`. For normal DDS discovery, leave
`ROS_AUTOMATIC_DISCOVERY_RANGE` as `SUBNET` on both hosts and ensure the robot
is not configured with `ROS_LOCALHOST_ONLY=1`. Use compatible ROS middleware
implementations on both hosts. Wi-Fi client isolation,
multicast filtering, VPNs and firewalls can prevent discovery or DDS traffic.
See the [ROS 2 discovery documentation](https://docs.ros.org/en/jazzy/Tutorials/Advanced/Improved-Dynamic-Discovery.html)
for static peers and discovery settings. Restart the ROS daemon with
`ros2 daemon stop` if a CLI topic listing was started with different ROS
settings.

After use, remove the container and revoke the X11 access grant:
```bash
docker compose down
xhost -si:localuser:root
```

The X11 grant allows local root processes to access your graphical session while
enabled; use it only on a trusted laptop. Host networking exposes the container
to the laptop network. ROS 2 without additional security is not an
authorization boundary: other nodes on the ROS network can publish commands,
even though this workstation does not start a steering tool. Use a trusted
network.

The installer’s `--uninstall` removes the SDK files it installed and the
lidar udev rule. It leaves the upstream driver checkout and workspace build
files in place.

Protocol unit tests can be run with:
```bash
source /opt/ros/jazzy/setup.bash
PYTHONPATH="src/aibot_base:$PYTHONPATH" \
  python3 -m pytest src/aibot_base/test
```
