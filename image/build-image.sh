#!/usr/bin/env bash
set -Eeuo pipefail

fail() {
    printf 'ERROR: %s\n' "$*" >&2
    exit 1
}

IMAGE_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
command -v tee >/dev/null || fail "Missing host dependency: tee"
command -v date >/dev/null || fail "Missing host dependency: date"

LOG_DIR="$IMAGE_DIR/output/logs"
mkdir -p "$LOG_DIR"
chmod 700 "$LOG_DIR"
LOG_FILE="$LOG_DIR/build-$(date -u +%Y%m%dT%H%M%SZ)-$$.log"
: > "$LOG_FILE"
chmod 600 "$LOG_FILE"
if [[ -n "${SUDO_UID:-}" && -n "${SUDO_GID:-}" ]]; then
    chown "$SUDO_UID:$SUDO_GID" "$LOG_DIR" "$LOG_FILE"
fi
exec > >(tee -a "$LOG_FILE") 2>&1
printf 'Builder output is also being saved to %s\n' "$LOG_FILE"

[[ "$(uname -m)" == "x86_64" ]] || fail "Build this image on a Linux x86_64 host."
[[ $EUID -eq 0 ]] || fail "Run through Packer with sudo access."

for command in curl xz sha256sum losetup mount mountpoint umount chroot parted e2fsck resize2fs systemctl git; do
    command -v "$command" >/dev/null || fail "Missing host dependency: $command"
done

ARM64_BINFMT_HANDLER="/proc/sys/fs/binfmt_misc/qemu-aarch64"
[[ -r "$ARM64_BINFMT_HANDLER" ]] \
    || fail "ARM64 binfmt handler is unavailable. Install qemu-user and qemu-user-binfmt, then restart systemd-binfmt."
grep -q '^enabled' "$ARM64_BINFMT_HANDLER" \
    || fail "ARM64 binfmt handler is disabled. Restart systemd-binfmt and verify $ARM64_BINFMT_HANDLER."

PROJECT_REPOSITORY_URL="${PROJECT_REPOSITORY_URL:-https://github.com/Lucas-vdr-Horst/MYAGV-Classic-ROS-2.git}"
PROJECT_REPOSITORY_REF="${PROJECT_REPOSITORY_REF:-main}"
WORK_DIR="$IMAGE_DIR/work"
OUTPUT_IMAGE="${OUTPUT_IMAGE:-output/myagv-classic-ros-2-ubuntu-24.04-arm64.img.xz}"
if [[ "$OUTPUT_IMAGE" != /* ]]; then
    OUTPUT_IMAGE="$IMAGE_DIR/$OUTPUT_IMAGE"
fi
IMAGE_NAME="$(basename "$UBUNTU_IMAGE_URL")"
COMPRESSED_IMAGE="$WORK_DIR/$IMAGE_NAME"
RAW_IMAGE="$WORK_DIR/${IMAGE_NAME%.xz}"
ROOTFS="$WORK_DIR/rootfs"
LOOP_DEVICE=""
RESOLV_CONF_BACKUP="$WORK_DIR/resolv.conf.backup"
RESOLV_CONF_LINK=""
RESOLV_CONF_IS_LINK=false
RESOLV_CONF_CHANGED=false

[[ -n "$PROJECT_REPOSITORY_URL" ]] || fail "Project repository URL cannot be empty."
[[ -n "$PROJECT_REPOSITORY_REF" ]] || fail "Project repository ref cannot be empty."
mkdir -p "$WORK_DIR" "$(dirname "$OUTPUT_IMAGE")"
rm -f -- "$OUTPUT_IMAGE"

enable_ubuntu_updates() {
    local sources_file="$ROOTFS/etc/apt/sources.list.d/ubuntu.sources"
    local suites_pattern='(^|[[:space:]])noble-updates([[:space:]]|$)'

    [[ -f "$sources_file" ]] \
        || fail "Ubuntu deb822 sources file not found: $sources_file"
    if grep -Eq "^Suites:.*${suites_pattern}" "$sources_file"; then
        return
    fi
    grep -qx 'Suites: noble' "$sources_file" \
        || fail "Could not safely add noble-updates to $sources_file"
    sed -i 's/^Suites: noble$/Suites: noble noble-updates/' "$sources_file"
}

cleanup() {
    set +e
    restore_resolv_conf

    if [[ -n "$LOOP_DEVICE" ]]; then
        if mountpoint -q "$ROOTFS"; then
            umount --recursive "$ROOTFS" \
                || printf 'ERROR: Could not recursively unmount %s\n' "$ROOTFS" >&2
        fi
        losetup -d "$LOOP_DEVICE" \
            || printf 'ERROR: Could not detach loop device %s\n' "$LOOP_DEVICE" >&2
    fi
}

restore_resolv_conf() {
    [[ "$RESOLV_CONF_CHANGED" == true ]] || return 0
    [[ -d "$ROOTFS/etc" ]] || return 0

    rm -f "$ROOTFS/etc/resolv.conf"
    if [[ "$RESOLV_CONF_IS_LINK" == true ]]; then
        ln -s "$RESOLV_CONF_LINK" "$ROOTFS/etc/resolv.conf"
    elif [[ -f "$RESOLV_CONF_BACKUP" ]]; then
        cp "$RESOLV_CONF_BACKUP" "$ROOTFS/etc/resolv.conf"
    fi
    RESOLV_CONF_CHANGED=false
}
trap cleanup EXIT

printf 'Downloading Ubuntu image: %s\n' "$UBUNTU_IMAGE_URL"
curl --fail --location --retry 5 --retry-delay 3 --output "$COMPRESSED_IMAGE" "$UBUNTU_IMAGE_URL"
curl --fail --location --retry 5 --retry-delay 3 --output "$WORK_DIR/SHA256SUMS" "$UBUNTU_CHECKSUMS_URL"

expected_hash="$(awk -v name="$IMAGE_NAME" '$2 == name || $2 == "*" name { print $1; exit }' "$WORK_DIR/SHA256SUMS")"
[[ "$expected_hash" =~ ^[[:xdigit:]]{64}$ ]] \
    || fail "No SHA-256 entry for $IMAGE_NAME in $UBUNTU_CHECKSUMS_URL"
printf '%s  %s\n' "$expected_hash" "$COMPRESSED_IMAGE" | sha256sum --check --status \
    || fail "Checksum verification failed for $IMAGE_NAME"

printf 'Expanding image to %s GiB...\n' "$IMAGE_SIZE_GIB"
xz --decompress --keep --force "$COMPRESSED_IMAGE"
truncate -s "${IMAGE_SIZE_GIB}G" "$RAW_IMAGE"
parted --script "$RAW_IMAGE" resizepart 2 100%

LOOP_DEVICE="$(losetup --find --show --partscan "$RAW_IMAGE")"
ROOT_PARTITION="${LOOP_DEVICE}p2"
[[ -b "$ROOT_PARTITION" ]] || fail "Expected root filesystem partition at $ROOT_PARTITION."
e2fsck -fy "$ROOT_PARTITION" || [[ $? -eq 1 ]] || fail "Could not check the root filesystem."
resize2fs "$ROOT_PARTITION"

mkdir -p "$ROOTFS"
mount "$ROOT_PARTITION" "$ROOTFS"
mount --make-rprivate "$ROOTFS"
mkdir -p "$ROOTFS/dev/pts" "$ROOTFS/proc" "$ROOTFS/sys" "$ROOTFS/run"
mount --bind /dev "$ROOTFS/dev"
mount --bind /dev/pts "$ROOTFS/dev/pts"
mount -t proc proc "$ROOTFS/proc"
mount -t sysfs sysfs "$ROOTFS/sys"
mount --bind /run "$ROOTFS/run"

if [[ -L "$ROOTFS/etc/resolv.conf" ]]; then
    RESOLV_CONF_IS_LINK=true
    RESOLV_CONF_LINK="$(readlink "$ROOTFS/etc/resolv.conf")"
elif [[ -f "$ROOTFS/etc/resolv.conf" ]]; then
    cp "$ROOTFS/etc/resolv.conf" "$RESOLV_CONF_BACKUP"
fi
RESOLV_CONF_CHANGED=true
rm -f "$ROOTFS/etc/resolv.conf"
cp /etc/resolv.conf "$ROOTFS/etc/resolv.conf"

printf 'Cloning project repository (%s, %s)...\n' \
    "$PROJECT_REPOSITORY_URL" "$PROJECT_REPOSITORY_REF"
git clone --depth 1 --branch "$PROJECT_REPOSITORY_REF" \
    "$PROJECT_REPOSITORY_URL" "$ROOTFS/opt/myagv_classic_ros_2"
PROJECT_ROOT="$ROOTFS/opt/myagv_classic_ros_2"
[[ -f "$PROJECT_ROOT/src/aibot_motor_board/config/99-aibot-motor-board.rules" ]] \
    || fail "Cloned project is missing the motor-board udev rule."
grep -Fq 'src/aibot_motor_board/config/99-aibot-motor-board.rules' \
    "$PROJECT_ROOT/install.sh" \
    || fail "Cloned installer has the stale motor-board udev path; publish the installer fix before building."
[[ -f "$PROJECT_ROOT/config/ros.repos" ]] \
    || fail "Cloned project is missing config/ros.repos; publish the dependency manifest before building."
PROJECT_COMMIT="$(git -C "$ROOTFS/opt/myagv_classic_ros_2" rev-parse --short=12 HEAD)"
[[ "$PROJECT_COMMIT" =~ ^[[:xdigit:]]{12}$ ]] \
    || fail "Could not determine the cloned project commit."
printf 'Project commit: %s\n' "$PROJECT_COMMIT"
enable_ubuntu_updates

printf 'Installing ROS 2 Jazzy and project dependencies in the ARM64 root filesystem...\n'
chroot "$ROOTFS" /usr/bin/env DEBIAN_FRONTEND=noninteractive LC_ALL=C.UTF-8 LANG=C.UTF-8 LANGUAGE=C \
    /bin/bash -c 'cd /opt/myagv_classic_ros_2 && ./install.sh --image-build'

printf 'Importing pinned ROS source dependencies from ros.repos...\n'
chroot "$ROOTFS" /usr/bin/env vcs import \
    --input /opt/myagv_classic_ros_2/config/ros.repos \
    /opt/myagv_classic_ros_2/src

printf 'Configuring first-boot SSH and hostname...\n'
install -D -m 0644 "$IMAGE_DIR/99-myagv-cloud-init.cfg" \
    "$ROOTFS/etc/cloud/cloud.cfg.d/99-myagv.cfg"
install -D -m 0644 "$IMAGE_DIR/00-myagv-password-auth.conf" \
    "$ROOTFS/etc/ssh/sshd_config.d/00-myagv-password-auth.conf"
if ! chroot "$ROOTFS" /usr/sbin/sshd -T | grep -qx 'passwordauthentication yes'; then
    fail "Password authentication is not enabled in the image's effective SSH configuration"
fi
install -D -m 0755 "$IMAGE_DIR/set-myagv-hostname.sh" \
    "$ROOTFS/usr/local/sbin/set-myagv-hostname"
install -D -m 0644 "$IMAGE_DIR/myagv-set-hostname.service" \
    "$ROOTFS/etc/systemd/system/myagv-set-hostname.service"
systemctl --root="$ROOTFS" enable ssh.service myagv-set-hostname.service

printf 'Cleaning image-specific state...\n'
rm -rf "$ROOTFS/opt/myagv_classic_ros_2/build"
mkdir -p "$ROOTFS/etc/skel/myagv_classic_ros_2"
cp -a "$ROOTFS/opt/myagv_classic_ros_2/." "$ROOTFS/etc/skel/myagv_classic_ros_2/"
rm -rf "$ROOTFS/opt/myagv_classic_ros_2"
if ! grep -qxF 'source /opt/ros/jazzy/setup.bash' "$ROOTFS/etc/skel/.bashrc"; then
    printf '\nsource /opt/ros/jazzy/setup.bash\n' >> "$ROOTFS/etc/skel/.bashrc"
fi
rm -f "$ROOTFS"/etc/ssh/ssh_host_*
truncate -s 0 "$ROOTFS/etc/machine-id"
rm -f "$ROOTFS/var/lib/dbus/machine-id"
chroot "$ROOTFS" /usr/bin/env /bin/bash -c \
    'if command -v cloud-init >/dev/null; then cloud-init clean --logs; fi'
chroot "$ROOTFS" /usr/bin/env /bin/bash -c 'apt-get clean'
rm -rf "$ROOTFS/var/lib/apt/lists/"*

restore_resolv_conf
umount --recursive "$ROOTFS"
losetup -d "$LOOP_DEVICE"
LOOP_DEVICE=""

printf 'Compressing flashable raw image...\n'
xz --threads=0 --compress --keep --force "$RAW_IMAGE"
mv -- "$RAW_IMAGE.xz" "$OUTPUT_IMAGE"
if [[ -n "${SUDO_UID:-}" && -n "${SUDO_GID:-}" ]]; then
    chown "$SUDO_UID:$SUDO_GID" "$OUTPUT_IMAGE"
fi
if [[ "$OUTPUT_IMAGE" == *.img.xz ]]; then
    VERSIONED_OUTPUT_IMAGE="${OUTPUT_IMAGE%.img.xz}-${PROJECT_COMMIT}.img.xz"
else
    VERSIONED_OUTPUT_IMAGE="${OUTPUT_IMAGE}-${PROJECT_COMMIT}"
fi
ln -f -- "$OUTPUT_IMAGE" "$VERSIONED_OUTPUT_IMAGE"
printf 'Image ready: %s\n' "$OUTPUT_IMAGE"
printf 'Commit-stamped image: %s\n' "$VERSIONED_OUTPUT_IMAGE"
