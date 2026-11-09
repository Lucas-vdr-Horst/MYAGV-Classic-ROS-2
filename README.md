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

Protocol unit tests can be run with:
```bash
source /opt/ros/jazzy/setup.bash
PYTHONPATH="src/aibot_base:$PYTHONPATH" \
  python3 -m pytest src/aibot_base/test
```
