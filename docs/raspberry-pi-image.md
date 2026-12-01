# Raspberry Pi image

The image builder in this repository starts from 64-bit Ubuntu Server 24.04
for Raspberry Pi and installs ROS 2 Jazzy and project dependencies. There is
currently no prebuilt image in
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

Insert the card and power on the Pi. Ethernet is configured for DHCP. Find its
address in your router's DHCP leases, then connect:

```bash
ssh ubuntu@PI_IP_ADDRESS
```

SSH is enabled. The initial password is `MyAGV`; it expires at first login and
must be changed. This shared password is public, so change it promptly and use
the image only on a trusted network until then.

## Configure Wi-Fi before first boot

This is optional if you will connect the Pi over Ethernet. After flashing,
mount the SD card's `system-boot` partition on your computer. A desktop file
manager usually mounts it automatically; find its mount path with:

```bash
findmnt -t vfat -o LABEL,TARGET
```

From a checkout of this repository, run the Wi-Fi helper and pass the mounted
`system-boot` path:

```bash
cd image
sudo ./configure-wifi.sh /path/to/mounted/system-boot
```

The helper prompts for the Wi-Fi network name and WPA/WPA2 personal password.
It writes a cloud-init `network-config` file to the SD card, so no image
rebuild is needed. The Wi-Fi password is stored in plain text on the boot
partition; keep the card secure. Configure Wi-Fi before the first boot.

## Build the workspace

The image includes a shallow repository checkout and the YDLIDAR driver
source. After logging in:

```bash
cd ~/myagv_classic_ros_2
source /opt/ros/jazzy/setup.bash
colcon build --base-paths src
source install/setup.bash
```

To update the project checkout later, run `git pull --ff-only` from the
repository directory and rebuild with `colcon` as above. Changes not committed
to the source branch are not included in the published image.

## Other image notes

- The image does not configure Wi-Fi access-point mode. Use Ethernet or
  connect to an existing Wi-Fi network.
- The current image build installs `net-tools`. On an older image, install it
  with `sudo apt update && sudo apt install -y net-tools`; the modern `ip`
  command is also available.
- The image uses the same initial password on every installation. Change it at
  first login and do not expose SSH to an untrusted network with that password.

## Build the image yourself

The Packer build starts from the official Ubuntu Server 24.04 Raspberry Pi
image, expands its root partition, and runs the repository installer in the
ARM64 root filesystem using QEMU user-mode emulation. The result is a
compressed, flashable SD-card image.

Use a Linux `x86_64` host with Packer, QEMU user emulation with the
`qemu-aarch64` binfmt handler enabled, and these tools: `curl`, `xz`, `parted`,
`e2fsprogs`, `util-linux`, `git`, and `systemctl` (included with systemd on
Ubuntu). The build needs network access and sudo privileges. On Ubuntu:

```bash
sudo apt update
sudo apt install qemu-user qemu-user-binfmt curl xz-utils parted e2fsprogs util-linux git
sudo systemctl restart systemd-binfmt
```

On older Ubuntu releases that package the static emulator separately, install
`qemu-user-static` instead of `qemu-user`. Verify that
`/proc/sys/fs/binfmt_misc/qemu-aarch64` exists and contains `enabled` before
building.

From the `image/` directory, run:

```bash
packer build myagv.pkr.hcl
```

The build streams its output to the terminal and saves it to
`output/logs/build-<UTC timestamp>-<pid>.log`. The log directory is private to
the build user and ignored by Git.

The default output is
`output/myagv-classic-ros-2-ubuntu-24.04-arm64.img.xz`. Packer variables can
override the Ubuntu image URL, checksum URL, image size, output path, project
repository URL, and branch or tag. For example:

```bash
packer build -var="project_repository_ref=v1.0.0" myagv.pkr.hcl
```

The build keeps the configured output path and creates a sibling filename
containing the cloned commit's short hash; both names refer to the same image.
Only committed files are cloned, so untracked and gitignored files on the
build host are excluded. Commit and push changes before building if you want
them included.

The build verifies the downloaded Ubuntu image against its checksum file,
enables the `noble-updates` pocket when needed, enables SSH, and installs the
project dependencies, including `net-tools`. It imports the pinned upstream
YDLIDAR ROS driver using `config/ros.repos`. Netplan and udev are not applied
inside the offline root filesystem; their rules and configuration become
active on the Pi at boot.
