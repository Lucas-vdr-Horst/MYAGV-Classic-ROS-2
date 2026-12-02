#!/usr/bin/env bash
set -Eeuo pipefail

fail() {
    printf 'ERROR: %s\n' "$*" >&2
    exit 1
}

# Keep the build's potentially sensitive diagnostics private and visible.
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
BUILD_START_MS="$(date +%s%3N)"
PHASE_NAMES=()
PHASE_MILLISECONDS=()
ACTIVE_PHASE=""
ACTIVE_PHASE_START_MS=0

# Report per-phase elapsed time and a total, including the phase active on failure.
format_duration() {
    local milliseconds="$1"
    local total_seconds=$((milliseconds / 1000))
    printf '%02d:%02d:%02d.%03d' \
        "$((total_seconds / 3600))" \
        "$(((total_seconds % 3600) / 60))" \
        "$((total_seconds % 60))" \
        "$((milliseconds % 1000))"
}

start_phase() {
    ACTIVE_PHASE="$1"
    ACTIVE_PHASE_START_MS="$(date +%s%3N)"
    printf '\n==> Phase: %s\n' "$ACTIVE_PHASE"
}

finish_phase() {
    [[ -n "$ACTIVE_PHASE" ]] || return 0
    local elapsed_ms=$(( $(date +%s%3N) - ACTIVE_PHASE_START_MS ))
    PHASE_NAMES+=("$ACTIVE_PHASE")
    PHASE_MILLISECONDS+=("$elapsed_ms")
    printf 'TIMING: %s: %s\n' "$ACTIVE_PHASE" "$(format_duration "$elapsed_ms")"
    ACTIVE_PHASE=""
}

print_timing_summary() {
    local i
    printf '\nBuild phase timing summary:\n'
    for i in "${!PHASE_NAMES[@]}"; do
        printf '  %-48s %s\n' \
            "${PHASE_NAMES[$i]}" "$(format_duration "${PHASE_MILLISECONDS[$i]}")"
    done
    printf '  %-48s %s\n' "Total elapsed" \
        "$(format_duration "$(( $(date +%s%3N) - BUILD_START_MS ))")"
}

# This builder edits a disk image and runs its ARM64 system through binfmt.
[[ "$(uname -m)" == "x86_64" ]] || fail "Build this image on a Linux x86_64 host."
[[ $EUID -eq 0 ]] || fail "Run with sudo: sudo ./build-image.sh [project-branch-or-tag]"

for command in curl xz sha256sum awk grep sed losetup mount mountpoint umount \
    chroot parted e2fsck resize2fs systemctl git cp rm mv truncate ln; do
    command -v "$command" >/dev/null || fail "Missing host dependency: $command"
done

ARM64_BINFMT_HANDLER="/proc/sys/fs/binfmt_misc/qemu-aarch64"
[[ -r "$ARM64_BINFMT_HANDLER" ]] \
    || fail "ARM64 binfmt handler is unavailable. Install qemu-user and qemu-user-binfmt, then restart systemd-binfmt."
grep -q '^enabled' "$ARM64_BINFMT_HANDLER" \
    || fail "ARM64 binfmt handler is disabled. Restart systemd-binfmt and verify $ARM64_BINFMT_HANDLER."

# Keep the supported base image and output fixed; an optional ref selects project source.
[[ $# -le 1 ]] || fail "Usage: sudo ./build-image.sh [project-branch-or-tag]"
UBUNTU_IMAGE_URL="https://cdimage.ubuntu.com/releases/24.04/release/ubuntu-24.04.4-preinstalled-server-arm64+raspi.img.xz"
UBUNTU_CHECKSUMS_URL="https://cdimage.ubuntu.com/releases/24.04/release/SHA256SUMS"
IMAGE_SIZE_GIB=16
PROJECT_REPOSITORY_URL="https://github.com/Lucas-vdr-Horst/MYAGV-Classic-ROS-2.git"
PROJECT_REPOSITORY_REF="${1:-main}"
WORK_DIR="$IMAGE_DIR/work"
OUTPUT_IMAGE="$IMAGE_DIR/output/myagv-classic-ros-2-ubuntu-24.04-arm64.img.xz"

IMAGE_NAME="$(basename "$UBUNTU_IMAGE_URL")"
COMPRESSED_IMAGE="$WORK_DIR/$IMAGE_NAME"
RAW_IMAGE="$WORK_DIR/${IMAGE_NAME%.xz}"
ROOTFS="$WORK_DIR/rootfs"
LOOP_DEVICE=""
RESOLV_CONF_BACKUP="$WORK_DIR/resolv.conf.backup"
RESOLV_CONF_LINK=""
RESOLV_CONF_IS_LINK=false
RESOLV_CONF_CHANGED=false

mkdir -p "$WORK_DIR" "$(dirname "$OUTPUT_IMAGE")"
rm -f -- "$OUTPUT_IMAGE"

# The upstream image omits noble-updates; enable it before installing packages.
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

# Restore host-like resolver state and release mounts even when a build step fails.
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

finish_build() {
    local status=$?
    trap - EXIT
    finish_phase
    cleanup
    print_timing_summary
    exit "$status"
}
trap finish_build EXIT

# Download the official image and verify it before any disk modifications.
start_phase "Download and verify Ubuntu image"
printf 'Downloading Ubuntu image: %s\n' "$UBUNTU_IMAGE_URL"
curl --fail --location --retry 5 --retry-delay 3 --output "$COMPRESSED_IMAGE" "$UBUNTU_IMAGE_URL"
curl --fail --location --retry 5 --retry-delay 3 --output "$WORK_DIR/SHA256SUMS" "$UBUNTU_CHECKSUMS_URL"

expected_hash="$(awk -v name="$IMAGE_NAME" '$2 == name || $2 == "*" name { print $1; exit }' "$WORK_DIR/SHA256SUMS")"
[[ "$expected_hash" =~ ^[[:xdigit:]]{64}$ ]] \
    || fail "No SHA-256 entry for $IMAGE_NAME in $UBUNTU_CHECKSUMS_URL"
printf '%s  %s\n' "$expected_hash" "$COMPRESSED_IMAGE" | sha256sum --check --status \
    || fail "Checksum verification failed for $IMAGE_NAME"
finish_phase

# Expand the root partition to the target size before installing ROS.
start_phase "Expand and resize root filesystem"
printf 'Expanding image to %s GiB...\n' "$IMAGE_SIZE_GIB"
xz --decompress --keep --force "$COMPRESSED_IMAGE"
truncate -s "${IMAGE_SIZE_GIB}G" "$RAW_IMAGE"
parted --script "$RAW_IMAGE" resizepart 2 100%

LOOP_DEVICE="$(losetup --find --show --partscan "$RAW_IMAGE")"
ROOT_PARTITION="${LOOP_DEVICE}p2"
[[ -b "$ROOT_PARTITION" ]] || fail "Expected root filesystem partition at $ROOT_PARTITION."
e2fsck -fy "$ROOT_PARTITION" || [[ $? -eq 1 ]] || fail "Could not check the root filesystem."
resize2fs "$ROOT_PARTITION"
finish_phase

# Mount the ARM64 root filesystem and provide the host's devices and network resolver.
start_phase "Mount root filesystem and configure chroot network"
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
finish_phase

# Check out one committed project revision, then install and build it in the target OS.
start_phase "Clone project and prepare Ubuntu package sources"
printf 'Cloning project repository (%s, %s)...\n' \
    "$PROJECT_REPOSITORY_URL" "$PROJECT_REPOSITORY_REF"
git clone --depth 1 --branch "$PROJECT_REPOSITORY_REF" \
    "$PROJECT_REPOSITORY_URL" "$ROOTFS/opt/myagv_classic_ros_2"
PROJECT_ROOT="$ROOTFS/opt/myagv_classic_ros_2"
[[ -f "$PROJECT_ROOT/robot/src/aibot_motor_board/config/99-aibot-motor-board.rules" ]] \
    || fail "Cloned project is missing the motor-board udev rule."
[[ -f "$PROJECT_ROOT/robot/src/aibot_lidar/config/99-aibot-lidar.rules" ]] \
    || fail "Cloned project is missing the lidar udev rule."
[[ -f "$PROJECT_ROOT/robot/ros.repos" ]] \
    || fail "Cloned project is missing ros.repos."
PROJECT_COMMIT="$(git -C "$PROJECT_ROOT" rev-parse --short=12 HEAD)"
[[ "$PROJECT_COMMIT" =~ ^[[:xdigit:]]{12}$ ]] \
    || fail "Could not determine the cloned project commit."
printf 'Project commit: %s\n' "$PROJECT_COMMIT"
enable_ubuntu_updates
finish_phase

start_phase "Install system dependencies and build ROS workspace"
printf 'Installing system dependencies in the ARM64 root filesystem...\n'
chroot "$ROOTFS" /usr/bin/env DEBIAN_FRONTEND=noninteractive LC_ALL=C.UTF-8 LANG=C.UTF-8 LANGUAGE=C \
    /bin/bash -c 'cd /opt/myagv_classic_ros_2/robot && ./install.sh --image-build'

[[ -f "$PROJECT_ROOT/robot/install/setup.bash" ]] \
    || fail "The installer did not produce a built ROS workspace."
finish_phase

# Configure SSH and the MAC-derived hostname to run on the Pi at first boot.
start_phase "Configure SSH and first-boot hostname"
printf 'Configuring first-boot SSH and hostname...\n'
install -D -m 0644 "$IMAGE_DIR/99-myagv-cloud-init.cfg" \
    "$ROOTFS/etc/cloud/cloud.cfg.d/99-myagv.cfg"
install -D -m 0644 "$IMAGE_DIR/00-myagv-password-auth.conf" \
    "$ROOTFS/etc/ssh/sshd_config.d/00-myagv-password-auth.conf"
# A fresh cloud image has no host keys until first boot, but sshd -T requires one.
(
    ssh_check_dir="$(mktemp -d "$ROOTFS/tmp/myagv-ssh-check.XXXXXX")" \
        || fail "Could not create a temporary SSH validation directory"
    trap 'rm -f -- "$ssh_check_dir/hostkey" "$ssh_check_dir/hostkey.pub"; rmdir -- "$ssh_check_dir"' EXIT
    ssh_check_key="/tmp/${ssh_check_dir##*/}/hostkey"
    if ! chroot "$ROOTFS" /usr/bin/ssh-keygen -q -t ed25519 -N "" -f "$ssh_check_key"; then
        fail "Could not create a temporary host key to validate SSH configuration"
    fi
    if ! effective_ssh_config="$(chroot "$ROOTFS" /usr/sbin/sshd -T -o "HostKey=$ssh_check_key")"; then
        fail "Could not evaluate the image's effective SSH configuration"
    fi
    if ! grep -qx 'passwordauthentication yes' <<< "$effective_ssh_config"; then
        fail "Password authentication is not enabled in the image's effective SSH configuration"
    fi
)
install -D -m 0755 "$IMAGE_DIR/set-myagv-hostname.sh" \
    "$ROOTFS/usr/local/sbin/set-myagv-hostname"
install -D -m 0644 "$IMAGE_DIR/myagv-set-hostname.service" \
    "$ROOTFS/etc/systemd/system/myagv-set-hostname.service"
systemctl --root="$ROOTFS" enable ssh.service myagv-set-hostname.service
finish_phase

# Keep runtime files in the new user's home, but discard transient build products.
start_phase "Prepare first-login workspace and clean image state"
printf 'Preparing the prebuilt workspace and first-login environment...\n'
rm -rf "$PROJECT_ROOT/robot/build" "$PROJECT_ROOT/robot/log"
mkdir -p "$ROOTFS/etc/skel/myagv_classic_ros_2"
cp -a "$PROJECT_ROOT/." "$ROOTFS/etc/skel/myagv_classic_ros_2/"
if ! grep -qxF 'source /opt/ros/jazzy/setup.bash' "$ROOTFS/etc/skel/.bashrc"; then
    printf '\nsource /opt/ros/jazzy/setup.bash\n' >> "$ROOTFS/etc/skel/.bashrc"
fi
if ! grep -Fq 'myagv_classic_ros_2/robot/install/setup.bash' "$ROOTFS/etc/skel/.bashrc"; then
    cat >> "$ROOTFS/etc/skel/.bashrc" <<'EOF'

if [[ -f "$HOME/myagv_classic_ros_2/robot/install/setup.bash" ]]; then
    source "$HOME/myagv_classic_ros_2/robot/install/setup.bash"
fi
EOF
fi

# Clear per-host data and package caches so each flashed card initializes cleanly.
rm -f "$ROOTFS"/etc/ssh/ssh_host_*
truncate -s 0 "$ROOTFS/etc/machine-id"
rm -f "$ROOTFS/var/lib/dbus/machine-id"
chroot "$ROOTFS" /usr/bin/env /bin/bash -c \
    'if command -v cloud-init >/dev/null; then cloud-init clean --logs; fi'
chroot "$ROOTFS" /usr/bin/env /bin/bash -c 'apt-get clean'
rm -rf "$ROOTFS/var/lib/apt/lists/"*
finish_phase

# Unmount cleanly, then compress a single flashable image at the documented path.
start_phase "Unmount and compress flashable image"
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
printf 'Image ready: %s\n' "$OUTPUT_IMAGE"
finish_phase
