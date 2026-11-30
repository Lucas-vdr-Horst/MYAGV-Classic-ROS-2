# Raspberry Pi image

This Packer build starts from the official 64-bit Ubuntu Server 24.04
Raspberry Pi image, expands its root partition, and runs this repository's
installer in the ARM64 root filesystem using QEMU user-mode emulation. The
result is a compressed raw SD-card image with ROS 2 Jazzy and the project
dependencies installed.

## Build host

Use a Linux x86_64 host with Packer, QEMU user emulation with the `qemu-aarch64`
binfmt handler enabled, and these tools: `curl`, `xz`, `parted`, `e2fsprogs`,
and `util-linux`. The build needs network access and sudo privileges. Install
the host tools using your distribution's package manager. On Ubuntu, install
the image-build dependencies with:

```bash
sudo apt update
sudo apt install qemu-user qemu-user-binfmt curl xz-utils parted e2fsprogs util-linux
sudo systemctl restart systemd-binfmt
```

This uses Ubuntu's current QEMU package names; on older Ubuntu releases that
still package the static emulator separately, install `qemu-user-static`
instead of `qemu-user`. Verify that
`/proc/sys/fs/binfmt_misc/qemu-aarch64` exists and contains `enabled` before
building. The registered host handler runs ARM64 programs inside the chroot;
the build does not copy a host emulator into the image.

From this directory:

```bash
packer build myagv.pkr.hcl
```

The default output is
`output/aras-myagv-ubuntu-24.04-arm64.img.xz`. Override the Ubuntu image URL,
its `SHA256SUMS` URL, image size, or output path with Packer variables when
needed. The build verifies the downloaded image against Ubuntu's checksum
file. Before installing ROS, it enables the Ubuntu `noble-updates` pocket when
the downloaded image does not already include it; this keeps development
package versions aligned with security-updated runtime libraries.

## First boot

The image contains no project-specific Wi-Fi settings, SSH keys, or passwords.
Use Raspberry Pi Imager's customization settings or the Ubuntu first-boot
setup to configure a user and network. The ROS packages and project
dependencies are already installed; the workspace still needs its normal
`colcon build` after boot:

```bash
cd ~/aras_myagv
source /opt/ros/jazzy/setup.bash
colcon build --base-paths src
source install/setup.bash
```

The build intentionally does not apply Netplan or reload udev inside the
offline root filesystem. Those rules and configuration are installed and
become active on the Pi at boot.
