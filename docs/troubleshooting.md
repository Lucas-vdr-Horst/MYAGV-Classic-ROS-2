# Troubleshooting

For normal launch instructions, see [robot operation](robot-operation.md).
For USB setup, see [installation](installation.md).

## Device path is missing

Check whether the device appears on USB and whether Linux created a serial
device:

```bash
lsusb -d 10c4:ea60
ls -l /dev/linobase /dev/ydlidar /dev/ttyUSB*
```

Both adapters can have the same USB vendor/product ID. Identify the serial
number of each detected port instead of guessing from its `/dev/ttyUSB*`
number:

```bash
udevadm info --query=property --name=/dev/ttyUSB0 \
  | grep -E 'ID_VENDOR_ID|ID_MODEL_ID|ID_SERIAL_SHORT'
```

Expected serials are `AIBOT_V34` for the motor board and `0001` for the lidar
adapter. Reapply the relevant rule:

```bash
sudo udevadm control --reload-rules
sudo udevadm trigger --action=add --subsystem-match=tty \
  --property-match='ID_SERIAL_SHORT=AIBOT*'
sudo udevadm trigger --action=add --subsystem-match=tty \
  --property-match='ID_SERIAL_SHORT=0001'
```

Then check the rule file and stable symlink:

```bash
cat /etc/udev/rules.d/99-aibot-motor-board.rules
cat /etc/udev/rules.d/99-aibot-lidar.rules
ls -l /dev/linobase /dev/ydlidar
```

If a device is absent from both `lsusb` and `/dev/ttyUSB*`, check its USB
connection and power. Do not substitute an arbitrary serial path: the other
adapter may be connected there.

## Permission denied opening a serial device

Check the device group and the current user's group membership:

```bash
ls -l /dev/linobase /dev/ydlidar
groups
```

The rules use the `dialout` group. Add the user if needed and start a new login
session:

```bash
sudo usermod -aG dialout "$USER"
```

## No lidar scan or `/scan` QoS warning

Confirm `/dev/ydlidar` exists, the adapter serial is `0001`, and no other
process is using it. Check the node logs and topic endpoints:

```bash
ros2 topic info -v /scan
ros2 topic echo --once --qos-reliability best_effort /scan
```

The driver publishes `/scan` with best-effort QoS. A reliable-only subscriber
cannot receive it; configure RViz or the subscriber for best effort. A warning
can also refer to a subscriber that has since disconnected.

If scans publish but appear mirrored or backwards, the `inverted` launch
argument changes the published scan angles for all consumers:

```bash
ros2 launch aibot_lidar lidar.launch.py inverted:=false
```

Stop the existing launch before comparing settings. Do not try to correct
sensor mounting with only an RViz view rotation. The physical mount and TF are
not yet measured; see [robot operation](robot-operation.md#lidar).

If the Pi reboots when the lidar starts spinning, check the board's GPIO power
connection and supply before changing driver settings. A loose GPIO power
connection has caused a reboot.

## Motor driver will not connect or commands do not move

Confirm the motor udev link, permissions, and serial identity. Only the base
driver should open `/dev/linobase`. The board expects rosserial at 57600 baud
and stays silent until the host handshake; the base driver handles this.

For first motion tests, use
[keyboard teleoperation](robot-operation.md#keyboard-teleoperation) with
wheels clear of the ground. The driver stops sending nonzero commands after
its configured command timeout and sends zero commands on shutdown. Direction,
speed units, and calibration are not fully verified; consult the
[hardware reference](hardware-reference.md#motor-observations).

## Camera capture fails or the picture is too dark

Check the Unicam media device and OV5647 entity with the commands in
[camera operation](robot-operation.md#camera), and confirm the account has
permission to access their media, sensor and video devices. Stop other camera
processes before capturing or streaming. `--exposure` and `--gain` for stills
or `exposure:=...` and `gain:=...` for the camera launch control brightness;
the simple raw processing does not provide automatic exposure or white balance.
The previous `camera_ros` stream crashed in its libcamera worker and direct
`v4l2_camera` frames were all zero; the current capture and stream do not use
either path. For a subscriber that receives no images, check that it uses
best-effort sensor-data QoS.

## command_center cannot discover robot topics

Check all of the following:

- The robot's lidar launch is running.
- Both hosts are on the same reachable network.
- `ROS_DOMAIN_ID` matches on both hosts.
- The robot is not limited to localhost (`ROS_LOCALHOST_ONLY=1`).
- `ROS_AUTOMATIC_DISCOVERY_RANGE` permits subnet discovery, and the middleware
  matches.
- Wi-Fi isolation, multicast filtering, VPN, and firewall rules are not
  blocking discovery or DDS traffic.

Restart `ros2 daemon` after changing local ROS environment settings:

```bash
ros2 daemon stop
```

See [command-center monitoring](command-center-monitoring.md#ros-2-network-settings) and the
[ROS 2 discovery guide](https://docs.ros.org/en/jazzy/Tutorials/Advanced/Improved-Dynamic-Discovery.html).
