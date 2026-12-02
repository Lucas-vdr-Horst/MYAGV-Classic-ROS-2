# Installation

No prebuilt image is currently published in
[GitHub Releases](https://github.com/Lucas-vdr-Horst/MYAGV-Classic-ROS-2/releases).
For now, use this guide to install on a Raspberry Pi 4 or another compatible
Ubuntu system. To build a flashable image yourself, see the
[Raspberry Pi image guide](raspberry-pi-image.md).

## Supported platform

The installer targets Ubuntu Server 24.04 LTS (Noble), 64-bit (`arm64` on
Raspberry Pi 4 or `amd64`), with ROS 2 Jazzy. It installs ROS 2, the motor and
sensor dependencies, the YDLIDAR SDK, and device rules. It also imports the
pinned upstream YDLIDAR ROS driver and builds the workspace. Network
configuration is left to the Ubuntu installation; the official Raspberry Pi
image already uses cloud-init to enable DHCP on its Ethernet interface.

The normal install runs `apt-get upgrade`. Review that behavior before using
the installer on an existing system. It does not install a graphical desktop;
RViz is intended to run on the command-center computer.

## Manual installation

1. Install Ubuntu Server 24.04 LTS (64-bit) and connect to the system.
2. Clone the repository and run the installer:

   ```bash
   git clone https://github.com/Lucas-vdr-Horst/MYAGV-Classic-ROS-2.git
   cd MYAGV-Classic-ROS-2/robot
   ./install.sh
   ```

   The installer configures the user's `.bashrc` to load ROS and the workspace
   overlay in new terminals. Open a new terminal when installation finishes.
   If you need the environment in the current terminal, run
   `source install/setup.bash`.

To rebuild after changing source files, run `./build-workspace.sh` from the
`robot/` directory. It imports the pinned YDLIDAR driver if needed and builds
against the ROS underlay without inheriting a previously sourced workspace.

## USB device permissions

The motor board and lidar use separate serial-number-matched udev rules:

| Device | USB serial | Stable path | Rule source |
| --- | --- | --- | --- |
| AIBOT motor board | `AIBOT_V34` | `/dev/linobase` | `robot/src/aibot_motor_board/config/99-aibot-motor-board.rules` |
| Lidar adapter | `0001` | `/dev/ydlidar` | `robot/src/aibot_lidar/config/99-aibot-lidar.rules` |

Both adapters can report the same USB vendor/product ID, so the rules match
their serial strings. Do not select a device by `/dev/ttyUSB0` or another
numbered path; numbering can change and the adapters can be confused.
The rules grant access to the `dialout` group. If needed, add your account and
then log out and back in:

```bash
sudo usermod -aG dialout "$USER"
```

If a device was not connected during installation, udev should create its link
when it is plugged in. To reapply the rules without rerunning the installer:

```bash
sudo udevadm control --reload-rules
sudo udevadm trigger --action=add --subsystem-match=tty \
  --property-match='ID_SERIAL_SHORT=AIBOT*'
sudo udevadm trigger --action=add --subsystem-match=tty \
  --property-match='ID_SERIAL_SHORT=0001'
```

Verify the links and identity:

```bash
ls -l /dev/linobase /dev/ydlidar
udevadm info --query=property --name=/dev/linobase
udevadm info --query=property --name=/dev/ydlidar
```

Only run the command for a device that is connected. See
[troubleshooting](troubleshooting.md#device-path-is-missing) for diagnostics.

The installer has one normal mode. The image builder uses its internal
`--image-build` option to skip reloading udev rules on the build host while
installing the rules into the image's root filesystem.

## Command-center setup

The command-center computer does not need the robot workspace built. Install
Docker Engine, Docker Compose, and an X11/XWayland session, then follow
[command-center monitoring](command-center-monitoring.md).
