# Raspberry Pi image

This image is based on 64-bit Ubuntu Server 24.04 for Raspberry Pi and includes
ROS 2 Jazzy and the project dependencies.

## Quick start

### 1. Get the image

When a pre-built image is published, download its `.img.xz` file from the
project's Releases page. A release download link will be added here when one is
available. Until then, use the [build it yourself](#build-it-yourself) steps
below.

### 2. Flash the SD card

Use an SD-card imager that supports `.img.xz`. If yours does not, decompress
the image first:

```bash
xz -dk aras-myagv-ubuntu-24.04-arm64.img.xz
```

Then flash the resulting `.img` file.

### 3. Optional: configure Wi-Fi before first boot

This step is only needed if you want to connect over Wi-Fi. If you will connect
the Pi to a network with Ethernet, skip to the next step.

After flashing, mount the SD card's `system-boot` partition on your computer.
A desktop file manager will usually mount it automatically; find its mount
path with:

```bash
findmnt -t vfat -o LABEL,TARGET
```

From a checkout of this repository, run the [Wi-Fi helper](./configure-wifi.sh)
and pass the `system-boot` mount path:

```bash
cd image
sudo ./configure-wifi.sh /path/to/mounted/system-boot
```

The helper prompts for the Wi-Fi network name and WPA/WPA2 personal password.
It writes a cloud-init `network-config` file to the SD card, so no image rebuild
is needed. The Wi-Fi password is stored in plain text on the boot partition;
keep the SD card secure. Configure Wi-Fi before the first boot.

### 4. Boot and connect

Insert the SD card and power on the Pi. Ethernet is configured for DHCP, so
connect it to a network with a DHCP server if you skipped Wi-Fi setup. Find the
Pi's address in the router's DHCP leases, or check your Linux computer's
neighbor table with `ip neigh`.

SSH is enabled. Connect using the Pi's current IP address:

```bash
ssh ubuntu@PI_IP_ADDRESS
```

The initial password is `MyAGV`; it expires at first login and must be changed.
This shared password is public, so change it promptly and use the image only on
a trusted network until then.

### 5. Build the ROS workspace

After logging in:

```bash
cd ~/aras_myagv
source /opt/ros/jazzy/setup.bash
colcon build --base-paths src
source install/setup.bash
```

## More setup options

- **Already booted and connected by Ethernet?** Configure Wi-Fi on the Pi with
  Netplan; the boot-partition helper is for setup before first boot.
- **Need `ifconfig` or `netstat`?** New images include `net-tools`. On an older
  image, install it with `sudo apt update && sudo apt install -y net-tools`.
  The modern `ip` command is already available.
- **Update the project code?** The image includes a shallow Git clone. In the
  workspace, run `git pull --ff-only`, then rebuild with `colcon` as above.
- **Want a hotspot?** The image does not currently configure Wi-Fi access-point
  mode. Use Ethernet or connect to an existing Wi-Fi network.
- **Security:** All images use the same initial `MyAGV` password. Change it at
  first login and do not expose SSH to an untrusted network with that password.

## Build it yourself

The Packer build starts from the official Ubuntu Server 24.04 Raspberry Pi
image, expands its root partition, and runs the repository installer in the
ARM64 root filesystem using QEMU user-mode emulation. The result is a
compressed, flashable SD-card image.

Use a Linux x86_64 host with Packer, QEMU user emulation with the `qemu-aarch64`
binfmt handler enabled, and these tools: `curl`, `xz`, `parted`, `e2fsprogs`,
`util-linux`, `git`, and `systemctl` (included with systemd on Ubuntu). The
build needs network access and sudo privileges. Install the host tools using
your distribution's package manager. On Ubuntu:

```bash
sudo apt update
sudo apt install qemu-user qemu-user-binfmt curl xz-utils parted e2fsprogs util-linux git
sudo systemctl restart systemd-binfmt
```

On older Ubuntu releases that package the static emulator separately, install
`qemu-user-static` instead of `qemu-user`. Verify that
`/proc/sys/fs/binfmt_misc/qemu-aarch64` exists and contains `enabled` before
building. The registered host handler runs ARM64 programs inside the chroot;
the build does not copy a host emulator into the image.

From the `image/` directory, run:

```bash
packer build myagv.pkr.hcl
```

The build script continues streaming its output to the terminal and also saves
it to `output/logs/build-<UTC timestamp>-<pid>.log`. This includes the package
and compiler output from the image build. The log directory is private to the
build user and is ignored by Git.

The default output is
`output/aras-myagv-ubuntu-24.04-arm64.img.xz`. You can override the Ubuntu
image URL, its `SHA256SUMS` URL, image size, or output path with Packer
variables. By default, the builder shallow-clones the published `main` branch
from the project Git repository directly into the image. Only committed files
are cloned, so untracked and gitignored files from the build host are excluded.
The shallow Git checkout is kept in the user's workspace for later `git pull`
updates. Commit and push changes before building if you want them included; to
build another branch or tag, set `project_repository_ref`, for example:

```bash
packer build -var="project_repository_ref=v1.0.0" myagv.pkr.hcl
```

The build keeps the configured output path and also creates a sibling filename
with the cloned commit's 12-character hash, for example
`aras-myagv-ubuntu-24.04-arm64-00ea97a8525e.img.xz`. The two names are hard
links to the same image, not duplicate copies.

The build verifies the downloaded Ubuntu image against its checksum file,
enables the `noble-updates` pocket when needed, enables SSH, and installs the
project dependencies, including `net-tools`. It imports the pinned upstream
YDLIDAR ROS driver using the repository's `config/ros.repos` manifest.

The build intentionally does not apply Netplan or reload udev inside the
offline root filesystem. Those rules and configuration become active on the
Pi at boot.
