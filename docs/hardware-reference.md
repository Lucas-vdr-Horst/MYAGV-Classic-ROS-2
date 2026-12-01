# Hardware reference

This page consolidates the hardware observations and reverse-engineering notes
for the older MyAGV-style robot. **Verified** means observed, captured, or
measured during the cited project tests; **unverified** means inferred or not
yet adequately tested. Results from the old Ubuntu/ROS 1 image are historical
context, not instructions for the current ROS 2 setup.

“MyAGV Classic” is the project's descriptive name for the older robot used at
OsloMet; it is not a confirmed official Elephant Robotics model name.

## Robot and board

![The older MyAGV robot opened for inspection, with its installed lidar and interior visible.](images/myagv-open-chassis.jpg)

*The robot opened during hardware inspection. Source: project report, Figure 2.*

| Component | Observation | Status |
| --- | --- | --- |
| Main board | PCB marking `AIBOT`, `Y34 2021.7.31`; STM32F103, two L298P dual H-bridges, MP1584 converter, IMU chip | Identified from board/photos |
| Drive | Four brushed DC motors with encoders; body velocity is reported by the board | Tested at the interface; individual wheel positions not found |
| Host | Raspberry Pi 4, powered through the board GPIO header | Observed |
| Motor USB bridge | CP210x; USB ID `10c4:ea60`, serial `AIBOT_V34` | Verified |
| Lidar USB bridge | CP210x; USB ID `10c4:ea60`, serial `0001` | Verified |
| Power | 12 V input measured about 11.7 V; 5 V output about 4.9 V | One measurement |

The GPIO power connection has been loose and caused one Pi reboot. Check
power integrity before long tests or when the Pi reboots as the lidar motor
starts. Shut down the Pi before hot-unplugging USB devices to reduce the risk
of SD-card corruption.

Both serial adapters can report the same vendor/product ID. The current udev
rules distinguish them by serial string and expose `/dev/linobase` and
`/dev/ydlidar`; never rely on numbered `/dev/ttyUSB*` names.

## Motor observations

The motor board uses rosserial at 57600 baud, 8N1. The host must send the
request-topics handshake before the board announces its topics:

```text
FF FE 00 00 FF 00 00 FF
```

Captured frame layout:

```text
FF FE | len_lo len_hi | len_chk | topic_lo topic_hi | data (len bytes) | data_chk
```

The observed checksums are:

- `len_chk = 255 - ((len_lo + len_hi) % 256)`
- `data_chk = 255 - ((topic_lo + topic_hi + sum(data)) % 256)`

All multibyte values in the captured payloads are little-endian. The host
driver implements this protocol; ordinary users should use the ROS topics and
launches documented in [robot operation](robot-operation.md), not construct
serial packets directly.

The driver responds to rosserial time-sync requests on topic ID 10 using the
ROS clock. One test session lost odometry and IMU data about 11 seconds after
the initial handshake, consistent with the standard rosserial synchronization
timeout. After the fix, a stationary hardware test observed both streams at
about 15 Hz for over 30 seconds, with the odometry-to-lidar TF available.
This does not validate odometry while moving.

Topics announced by board firmware `VERSION: 1.4.13`:

| ID | Name | Type | Direction / evidence |
| ---: | --- | --- | --- |
| 100 | `pid` | `aibot_msgs/PID` | Pi -> board; inferred |
| 101 | `cmd_vel` | `geometry_msgs/Twist` | Pi -> board; verified to drive wheels |
| 102 | `led_ctrl` | `aibot_msgs/LedCtrl` | Pi -> board; inferred |
| 103 | `motor_ctrl` | `aibot_msgs/MotorCtrl` | Pi -> board; inferred |
| 104 | `servo_ctrl` | `aibot_msgs/ServoCtrl` | Pi -> board; inferred |
| 105 | `oled` | `aibot_msgs/Oled` | Pi -> board; inferred |
| 106 | `platform` | `aibot_msgs/Platform` | Pi -> board; inferred |
| 107 | `pin_mode` | `aibot_msgs/PinMode` | Pi -> board; inferred |
| 125 | `raw_vel` | `aibot_msgs/Velocities` | Board -> Pi; verified |
| 126 | `raw_imu` | `aibot_msgs/Imu` | Board -> Pi; verified |
| 127 | `pin_value` | `aibot_msgs/PinValue` | Board -> Pi; not examined |

Message layouts found in the vendor message definitions:

```text
Velocities: float32 linear_x, linear_y, angular_z                  (12 bytes)
Imu:        Vector3 linear_acceleration, angular_velocity,
            magnetic_field                                         (9 x float64)
Twist:      6 x float64: linear x/y/z, angular x/y/z                (48 bytes)
MotorCtrl:  int32 id, int32 mode, int32 pos, float32 speed
LedCtrl:    int32 color, int32 count, int32 period
Oled:       uint8 row, uint8 column, uint8 length, char[16] data
Platform:   uint8 base, uint16 max_speed, uint32 counts_per_rev,
            float32 wheel_diameter, float32 fr_wheels_distance,
            float32 lr_wheels_distance
PinMode:    uint8 pin, uint8 mode
PID:        float32 p, float32 d, float32 i
```

The meanings of `LedCtrl.color` and `MotorCtrl.mode` were not found. Do not
experiment with undocumented board-control topics without a verified mapping.

### Motor test results

- Request-topics handshake returned 11 topic announcements.
- `raw_vel` responded when the wheels were turned by hand.
- A forward `cmd_vel` with `linear.x = 0.1` turned all wheels forward with the
  wheels lifted.
- A sideways command produced a `linear_y` response near 0.11 while
  `linear_x` and `angular_z` stayed near zero, consistent with mecanum-style
  strafing.
- Board output stopped within roughly 0.5 seconds after commands ceased; this
  is an estimate, not a precise timeout measurement.
- At rest, accelerometer z was about 9.6 m/s^2.
- Gyro axes/units and magnetic-field validity are not confirmed. The magnetic
  field read zero in the captured tests.
- No individual wheel positions or encoder counts have been observed.

Commanded speed units are probably m/s, and positive `linear.y` is probably
left, but neither has been fully confirmed. The driver uses conservative
limits and a 0.25-second command timeout. Commands must be refreshed
periodically; always treat stopping behavior as something to validate on the
real robot.

## Lidar observations

The lidar is a single-channel YDLIDAR-style unit; its exact model is unknown.
The adapter serial is `0001`. The current launch uses 115200 baud, single
channel mode, `laser` frame, 0.1-12 m range, and requests 8 Hz. A hardware test
observed valid scans near 11.6 Hz; the request is not a measurement of actual
speed. The tested scan direction used `inverted:=true`.

With `support_motor_dtr: true`, the lidar motor kept spinning and measured scan
rate was substantially better than with it false (about 11.6 Hz versus about
2 Hz during the comparison). This setting is hardware-specific. Fixed
resolution is disabled because the SDK fixes scan size before the motor has
settled, dropping points and warning as later scans contain more points.

The exact model, scan angular reference, mounting position, orientation, and
frequency still need confirmation. The robot front appeared opposite the
`laser` frame's +X axis, suggesting an approximate 180-degree yaw, but this is
preliminary and is not a measured transform. The SDK may log
`Fail to get baseplate device information!` in single-channel mode; scans can
still work, and the reported default "health status good" is not a hardware
health response in this mode.

## Camera observations

On the previous Ubuntu 18.04 / ROS Melodic image, the legacy camera path
captured 640x480 I420 at 30 fps through `/dev/video0`. That behavior does not
establish that the same stack will work on Ubuntu 24.04.

On the current Ubuntu 24.04 / ROS 2 Jazzy setup, the detected sensor is an
OV5647 on the Unicam media device. `camera_ros` detected the camera but its
libcamera worker crashed before publishing frames; `v4l2_camera` published
frames whose sampled pixels were all zero. The Ubuntu libcamera 0.2 `cam`
utility also crashed in `prepareIsp()` during a capture test.

Direct 640x480 unpacked 10-bit Bayer capture from Unicam produced images on
the tested robot, including a ROS image stream measured at approximately
29 frames per second in one local test. The still and stream use manual
exposure and basic software processing instead of the ISP; image colour and
timestamps are not calibrated. Camera intrinsics and mounting
orientation/position are unknown.

## Historical software context

The old image ran Ubuntu 18.04, ROS Melodic, and Python 3.5. It used the
vendor's ROS 1 workspace for the motor board, a ROS 1 YDLIDAR driver, and the
legacy Raspberry Pi camera stack. These are historical references only. The
current workspace targets Ubuntu 24.04 and ROS 2 Jazzy; the old image's
`/dev/ttyUSB0` paths and broad CP210x lidar udev rule should not be reused.

The old image also contained a different `myAGV.cpp` implementation using a
`FE FE` packet protocol and `/dev/ttyACM0`; that code is for different
hardware and is not the protocol used by this board.

## Open questions

- Confirm motor command units, axes/directions, and yaw-rate calibration under
  controlled and safe conditions.
- Characterize odometry accuracy; it integrates reported body velocity and is
  expected to drift.
- Verify IMU axes and gyro units. Orientation is not supplied and magnetometer
  readings have not proved useful.
- Identify the exact lidar model and measure its mount and scan orientation.
- Resolve ISP capture on the current OS and calibrate the camera intrinsics.
- Measure sensor mounting offsets and orientations; validate and correct the
  supplied robot model's experimental static transforms against the hardware.
- If `robot_localization` is introduced, decide how TF ownership changes; the
  current base driver publishes   `odom` -> `base_link` by default.
