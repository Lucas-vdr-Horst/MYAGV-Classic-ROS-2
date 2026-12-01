# Installation

No prebuilt image is currently published in
[GitHub Releases](https://github.com/Lucas-vdr-Horst/MYAGV-Classic-ROS-2/releases).
For now, use this guide to install on a Raspberry Pi 4 or another compatible
Ubuntu system. To build a flashable image yourself, see the
[Raspberry Pi image guide](raspberry-pi-image.md).

## Supported platform

The installer targets Ubuntu Server 24.04 LTS (Noble), 64-bit (`arm64` on
Raspberry Pi 4 or `amd64`), with ROS 2 Jazzy. It installs ROS 2, the motor and
sensor dependencies, the YDLIDAR SDK, device rules, and Ethernet DHCP
configuration when Netplan is available. The upstream YDLIDAR ROS driver is
pinned separately in `config/ros.repos`.

The normal install runs `apt-get upgrade`. Review that behavior before using
the installer on an existing system. It does not install a graphical desktop;
RViz is intended to run on the command-center computer.

## Manual installation

1. Install Ubuntu Server 24.04 LTS (64-bit) and connect to the system.
2. Clone the repository and run the installer:

   ```bash
   git clone https://github.com/Lucas-vdr-Horst/MYAGV-Classic-ROS-2.git
   cd MYAGV-Classic-ROS-2
   ./install.sh
   vcs import src < config/ros.repos
   ```

   The installer installs `vcstool`; the import checks out the YDLIDAR ROS
   driver at the revision recorded in the manifest.
3. Build and source the workspace in a fresh shell:

   ```bash
   source /opt/ros/jazzy/setup.bash
   colcon build --base-paths src
   source install/setup.bash
   ```

The installer adds ROS 2 setup to the user's `.bashrc`, but the current shell
still needs the `source` commands above. Re-source `install/setup.bash` in a
new shell after rebuilding.

## USB device permissions

The motor board and lidar use separate serial-number-matched udev rules:

| Device | USB serial | Stable path | Rule source |
| --- | --- | --- | --- |
| AIBOT motor board | `AIBOT_V34` | `/dev/linobase` | `src/aibot_motor_board/config/99-aibot-motor-board.rules` |
| Lidar adapter | `0001` | `/dev/ydlidar` | `config/99-aibot-lidar.rules` |

Both adapters can report the same USB vendor/product ID, so the rules match
their serial strings. Do not select a device by `/dev/ttyUSB0` or another
numbered path; numbering can change and the adapters can be confused.
The rules grant access to the `dialout` group. If needed, add your account and
then log out and back in:

```bash
sudo usermod -aG dialout "$USER"
```

If a device was not connected during installation, udev should create its link
when it is plugged in. Reapply just one rule without running the full
installer:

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

`--uninstall` removes ROS 2 Jazzy packages, installer-managed YDLIDAR SDK
files and rules, and may run `apt autoremove`. It also removes the
installer-managed Ethernet Netplan file and ROS source line. It does not
remove the upstream driver checkout or workspace build files. Review
`install.sh` before using this option on a machine with other ROS 2 software.

## Command-center setup

The command-center computer does not need the robot workspace built. Install
Docker Engine, Docker Compose, and an X11/XWayland session, then follow
[command-center monitoring](command-center-monitoring.md).
