# Raspberry Pi image

The image builder in this repository starts from 64-bit Ubuntu Server 24.04
for Raspberry Pi, installs ROS 2 Jazzy and project dependencies, imports the
pinned YDLIDAR ROS driver, and builds the workspace before first boot. There
is currently no prebuilt image in
[GitHub Releases](https://github.com/Lucas-vdr-Horst/MYAGV-Classic-ROS-2/releases);
use [manual installation](installation.md) to set up the robot now.

The previously prepared SD-card image was not rebuilt after the latest
software changes. Treat image files as experimental until you have built from
current source and verified a clean first boot.

## Flash and boot an image

No prebuilt image is published at present. Obtain an `.img.xz` file by building
one with the [instructions below](#build-the-image-yourself), or download one
from GitHub Releases if an asset is published later.

Flash the `.img.xz` file to an SD card with an imager that supports compressed
`.img.xz` files.
If yours does not, decompress the file first:

```bash
xz -dk myagv-classic-ros-2-ubuntu-24.04-arm64.img.xz
```

Insert the card and power on the Pi. The official Ubuntu image's cloud-init
`network-config` enables DHCP on `eth0`. Find the Pi's address in your router's
DHCP leases, then connect:

```bash
ssh ubuntu@PI_IP_ADDRESS
```

SSH is enabled. The initial password is `MyAGV`; it expires at first login and
must be changed. This shared password is public, so change it promptly and use
the image only on a trusted network until then.

## Configure Wi-Fi before first boot

This is optional if you will connect the Pi over Ethernet. After flashing,
mount the SD card's `system-boot` partition on your computer. A desktop file
manager usually mounts it automatically. From a checkout of this repository,
run the Wi-Fi helper; it detects the mounted partition by its `system-boot`
label:

```bash
sudo ./robot/pi-image/configure-wifi.sh
```

If multiple `system-boot` partitions are mounted, pass the desired mountpoint
as an argument.

The helper prompts for the Wi-Fi network name and WPA/WPA2 personal password.
It writes a cloud-init `network-config` containing both Ethernet DHCP and the
Wi-Fi settings, so adding Wi-Fi does not disable wired networking and no image
rebuild is needed. The Wi-Fi password is stored in plain text on the boot
partition; keep the card secure. Configure Wi-Fi before the first boot.

## Ready on first login

The image builder runs `install.sh`, imports `ros.repos`, and builds the
workspace in the ARM64 image. The source checkout and compiled workspace are
copied into the new user's home. On first login, the shell automatically loads
both the ROS installation and the project workspace. You do not need to run
the installer, build the workspace, or source setup files after booting.

To update the source on the robot and rebuild:

```bash
cd ~/myagv_classic_ros_2
git pull --ff-only
cd robot
./build-workspace.sh
```

The helper builds in a clean ROS underlay environment. Open a new terminal
after it finishes to use the rebuilt packages, or run
`source install/setup.bash` in the current terminal.

## Other image notes

- The image does not configure Wi-Fi access-point mode. Use Ethernet or
  connect to an existing Wi-Fi network.
- The image uses the same initial password on every installation. Change it at
  first login and do not expose SSH to an untrusted network with that password.

## Build the image yourself

The image builder starts from the official Ubuntu Server 24.04 Raspberry Pi
image, expands its root partition, and runs the installer and workspace build
inside the ARM64 root filesystem using QEMU user-mode emulation. The result is
a compressed, flashable SD-card image.

Use a Linux `x86_64` host with QEMU user emulation and the `qemu-aarch64`
binfmt handler enabled. The build also needs `curl`, `xz`, `parted`,
`e2fsprogs`, `util-linux`, `git`, and `systemctl` (included with systemd on
Ubuntu), plus network access and sudo privileges. On Ubuntu:

```bash
sudo apt update
sudo apt install qemu-user qemu-user-binfmt curl xz-utils parted e2fsprogs util-linux git
sudo systemctl restart systemd-binfmt
```

On older Ubuntu releases that package the static emulator separately, install
`qemu-user-static` instead of `qemu-user`. Verify that
`/proc/sys/fs/binfmt_misc/qemu-aarch64` exists and contains `enabled` before
building.

From the repository root, run:

```bash
cd robot/pi-image
sudo ./build-image.sh
```

To build from a tag or branch instead of `main`, pass it as the optional
argument:

```bash
cd robot/pi-image
sudo ./build-image.sh v1.0.0
```

The output is
`robot/pi-image/output/myagv-classic-ros-2-ubuntu-24.04-arm64.img.xz`. Builder
output is streamed to the terminal and saved to
`robot/pi-image/output/logs/build-<UTC timestamp>-<pid>.log`; the log directory
is private to the build user and ignored by Git. The log and terminal output
include elapsed times for each major image phase, plus separate timings for
dependency installation, the YDLIDAR SDK, source import, and the workspace
build.

The builder verifies the downloaded Ubuntu image against its checksum file,
enables the `noble-updates` pocket when needed, enables SSH, installs project
dependencies, imports the pinned upstream YDLIDAR ROS driver, and builds the
workspace. The base image's cloud-init network seed already enables Ethernet
DHCP, and the builder preserves it. Udev rules are installed into the image's
root filesystem and become active when the Pi boots. The builder clones
committed files from the selected branch or tag, so uncommitted changes on the
build host are not included.
