# Installation and setup

This guide covers a fresh robot installation. For sensor and motor usage after
building, see [robot operation](robot-operation.md).

## Supported platform

The installer targets Ubuntu Server 24.04 LTS (Noble) on `arm64` (Raspberry Pi
4) or `amd64`, with ROS 2 Jazzy. It installs ROS 2, base and sensor
dependencies, the YDLIDAR SDK, device rules, and Ethernet DHCP configuration
when Netplan is available. It also installs `teleop_twist_keyboard` for
interactive, operator-started control. The upstream ROS driver is pinned
separately in `config/ros.repos` and imported with `vcstool`.
Camera dependencies include V4L2 utilities and Python image-processing
packages for still capture and streaming. It also installs SLAM Toolbox,
the robot description tools, and Nav2's map saver for the `aras` package.

The normal install runs `apt-get upgrade`. Review that behavior before using it
on an existing system. The installer does not install a graphical desktop on
the robot; RViz is intended to run on the command_center.

## Prepare and install

1. Flash Ubuntu Server 24.04 LTS (64-bit) to the Raspberry Pi 4 SD card. In
   Raspberry Pi Imager, configure Wi-Fi and SSH for headless access.
2. Boot the Pi and connect to it over SSH.
3. Clone the project and run the installer:

   ```bash
   git clone https://gitlab.com/Lucas_van_der_Horst/aras_myagv.git
   cd aras_myagv
   ./install.sh
   vcs import src < config/ros.repos
   ```

   The installer installs `vcstool`; the import command checks out the
   YDLIDAR ROS driver at the exact revision recorded in the manifest.

4. Build and source the ROS 2 workspace in a fresh shell that has not sourced
   this workspace's `install/setup.bash`:

   ```bash
   source /opt/ros/jazzy/setup.bash
   colcon build --base-paths src
   source install/setup.bash
   ```

The installer adds ROS 2 setup to the user's `.bashrc`, but each current shell
still needs the `source` commands above. Re-source `install/setup.bash` after
rebuilding if using a new shell.

## USB device permissions

The motor board and lidar use separate serial-number-matched udev rules:

| Device | USB serial | Stable path | Rule source |
| --- | --- | --- | --- |
| AIBOT motor board | `AIBOT_V34` | `/dev/linobase` | `src/aibot_motor_board/config/99-aibot-motor-board.rules` |
| Lidar adapter | `0001` | `/dev/ydlidar` | `config/99-aibot-lidar.rules` |

Both adapters can report the same USB vendor/product ID, so the rules match
their serial strings. Do not select a device by `/dev/ttyUSB0` or another
numbered path; numbering can change and the two adapters can be confused.
Rules grant access to the `dialout` group. If needed, add your account and
then log out and back in:

```bash
sudo usermod -aG dialout "$USER"
```

If a device was not connected during installation, udev should create its
symlink when it is plugged in. Reinstall/apply only one rule without running
the full installer:

```bash
./install.sh --motor-udev-only
./install.sh --lidar-udev-only
```

Verify the links and identity:

```bash
ls -l /dev/linobase /dev/ydlidar
udevadm info --query=property --name=/dev/linobase
udevadm info --query=property --name=/dev/ydlidar
```

Only run the command for a device that is connected. See
[troubleshooting](troubleshooting.md#device-path-is-missing) for diagnostics.

## Installer options

```text
./install.sh                  Full installation and setup
./install.sh --motor-udev-only
./install.sh --lidar-udev-only
./install.sh --uninstall
./install.sh --help
```

`--uninstall` removes the ROS 2 Jazzy packages and installer-managed YDLIDAR
SDK files and rules, and may run `apt autoremove`. It also removes the
installer-managed Ethernet Netplan file and ROS source line. It does not
remove the upstream driver checkout or workspace build files. Review
`install.sh` before using this option on a machine that has other ROS 2
software.

## command_center setup

The command_center does not need the robot workspace built. Install Docker Engine,
Docker Compose, and an X11/XWayland session, then follow
[command_center monitoring](command-center-monitoring.md).
