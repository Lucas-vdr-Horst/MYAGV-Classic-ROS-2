#!/usr/bin/env bash
# Installer for the ARAS MyAGV setup.
# Target: Ubuntu Server 24.04 LTS (Noble), 64-bit (arm64, Raspberry Pi 4).
set -euo pipefail

ROS_DISTRO_NAME="jazzy"
ROS_PACKAGE="ros-${ROS_DISTRO_NAME}-ros-base" # no GUI tools on a headless server
UBUNTU_REQUIRED="noble"
REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
YDLIDAR_SDK_COMMIT="e008f32ed7477c6351b49e2215f8fc5a797b8959"
IMAGE_BUILD=false

log() { printf '\n\033[1;34m==> %s\033[0m\n' "$*"; }
die() { printf '\033[1;31mERROR: %s\033[0m\n' "$*" >&2; exit 1; }

timed_step() {
    local name="$1"
    shift
    local start_ms status elapsed_ms
    start_ms="$(date +%s%3N)"
    log "$name"
    if "$@"; then
        status=0
    else
        status=$?
    fi
    elapsed_ms=$(( $(date +%s%3N) - start_ms ))
    printf 'TIMING: %s: %d.%03d seconds\n' \
        "$name" "$((elapsed_ms / 1000))" "$((elapsed_ms % 1000))"
    return "$status"
}

if [[ $EUID -eq 0 ]]; then
    SUDO=""
else
    command -v sudo >/dev/null || die "sudo is required"
    SUDO="sudo"
fi

check_platform() {
    . /etc/os-release
    local codename="${UBUNTU_CODENAME:-${VERSION_CODENAME:-}}"
    [[ "${ID:-}" == "ubuntu" && "$codename" == "$UBUNTU_REQUIRED" ]] \
        || die "ROS 2 ${ROS_DISTRO_NAME} requires Ubuntu 24.04 (noble); found ${PRETTY_NAME:-unknown}"
    case "$(dpkg --print-architecture)" in
        arm64|amd64) ;;
        *) die "Unsupported architecture: $(dpkg --print-architecture)" ;;
    esac
}

ros_installed() {
    dpkg -s "$ROS_PACKAGE" 2>/dev/null | grep -q '^Status: install ok installed' \
        && [[ -f "/opt/ros/${ROS_DISTRO_NAME}/setup.bash" ]]
}

set_locale() {
    log "Setting UTF-8 locale"
    $SUDO apt-get update
    $SUDO apt-get install -y locales
    $SUDO locale-gen en_US en_US.UTF-8
    $SUDO update-locale LC_ALL=en_US.UTF-8 LANG=en_US.UTF-8
    export LANG=en_US.UTF-8
}

enable_repositories() {
    log "Enabling Ubuntu universe and the ROS 2 apt source"
    $SUDO apt-get install -y software-properties-common curl
    $SUDO add-apt-repository -y universe

    local version codename deb
    version="$(curl -fsSL --retry 5 --retry-delay 3 https://api.github.com/repos/ros-infrastructure/ros-apt-source/releases/latest \
        | grep -F '"tag_name"' | awk -F'"' '{print $4}')"
    [[ -n "$version" ]] || die "Could not determine latest ros-apt-source version"
    codename="$(. /etc/os-release && echo "${UBUNTU_CODENAME:-${VERSION_CODENAME}}")"
    deb="$(mktemp --suffix=.deb)"
    curl -fL --retry 5 --retry-delay 3 -o "$deb" \
        "https://github.com/ros-infrastructure/ros-apt-source/releases/download/${version}/ros2-apt-source_${version}.${codename}_all.deb"
    $SUDO dpkg -i "$deb"
    rm -f "$deb"
}

install_ros() {
    log "Installing ${ROS_PACKAGE}"
    $SUDO apt-get update
    $SUDO apt-get upgrade -y
    $SUDO apt-get install -y "$ROS_PACKAGE"
}

setup_environment() {
    local line="source /opt/ros/${ROS_DISTRO_NAME}/setup.bash"
    local bashrc
    bashrc="$(bashrc_path)"
    if ! grep -qxF "$line" "$bashrc" 2>/dev/null; then
        log "Adding ROS 2 environment to ${bashrc}"
        echo "$line" >> "$bashrc"
    fi
    local workspace_setup="${REPO_ROOT}/install/setup.bash"
    if ! grep -Fq "$workspace_setup" "$bashrc" 2>/dev/null; then
        log "Adding the workspace overlay to ${bashrc}"
        printf '\nif [[ -f %q ]]; then\n    source %q\nfi\n' \
            "$workspace_setup" "$workspace_setup" >> "$bashrc"
    fi
}

bashrc_path() {
    if [[ -n "${SUDO_USER:-}" && "$SUDO_USER" != "root" ]]; then
        local user_home
        user_home="$(getent passwd "$SUDO_USER" | cut -d: -f6)"
        if [[ -n "$user_home" ]]; then
            echo "${user_home}/.bashrc"
            return
        fi
    fi
    echo "${HOME}/.bashrc"
}

reload_motor_udev_rule() {
    [[ "$IMAGE_BUILD" == false ]] || return 0
    command -v udevadm >/dev/null || die "udevadm is required to apply the motor board rule"
    $SUDO udevadm control --reload-rules
    $SUDO udevadm trigger --action=add --subsystem-match=tty \
        --property-match='ID_SERIAL_SHORT=AIBOT*' --settle
}

reload_lidar_udev_rule() {
    [[ "$IMAGE_BUILD" == false ]] || return 0
    command -v udevadm >/dev/null || die "udevadm is required to apply the lidar rule"
    $SUDO udevadm control --reload-rules
    $SUDO udevadm trigger --action=add --subsystem-match=tty \
        --property-match='ID_SERIAL_SHORT=0001' --settle
}

install_base_dependencies() {
    log "Installing motor-board and ROS build dependencies"
    $SUDO apt-get update
    $SUDO apt-get install -y \
        openssh-server \
        python3-serial \
        python3-pytest \
        python3-vcstool \
        ros-dev-tools \
        "ros-${ROS_DISTRO_NAME}-geometry-msgs" \
        "ros-${ROS_DISTRO_NAME}-nav-msgs" \
        "ros-${ROS_DISTRO_NAME}-sensor-msgs" \
        "ros-${ROS_DISTRO_NAME}-teleop-twist-keyboard" \
        "ros-${ROS_DISTRO_NAME}-tf2-ros"
}

install_sensor_dependencies() {
    log "Installing camera capture and YDLIDAR dependencies"
    $SUDO apt-get install -y \
        build-essential \
        cmake \
        git \
        libudev-dev \
        pkg-config \
        python3-numpy \
        python3-opencv \
        python3-pil \
        v4l-utils
}

install_description_dependencies() {
    log "Installing robot-description dependencies"
    $SUDO apt-get install -y \
        "ros-${ROS_DISTRO_NAME}-robot-state-publisher" \
        "ros-${ROS_DISTRO_NAME}-xacro"
}

checkout_pinned_repository() {
    local url="$1"
    local commit="$2"
    local target="$3"
    local origin

    if [[ -e "$target" ]]; then
        [[ -d "$target/.git" ]] || die "Expected a Git checkout at ${target}"
        origin="$(git -C "$target" remote get-url origin)" \
            || die "Could not read the Git remote for ${target}"
        [[ "$origin" == "$url" ]] || die "Unexpected Git remote at ${target}: ${origin}"
        [[ -z "$(git -C "$target" status --porcelain)" ]] \
            || die "Refusing to update modified upstream source at ${target}"
    else
        git clone "$url" "$target"
    fi

    if [[ "$(git -C "$target" rev-parse HEAD)" != "$commit" ]]; then
        git -C "$target" fetch --depth 1 origin "$commit"
        git -C "$target" checkout --detach "$commit"
    fi
}

install_ydlidar_sdk() {
    local sdk_source="${REPO_ROOT}/build/ydlidar_sdk_source"
    local sdk_build="${REPO_ROOT}/build/ydlidar_sdk"

    log "Building the pinned YDLIDAR SDK"
    checkout_pinned_repository \
        "https://github.com/YDLIDAR/YDLidar-SDK.git" \
        "$YDLIDAR_SDK_COMMIT" \
        "$sdk_source"
    cmake -S "$sdk_source" -B "$sdk_build" \
        -DCMAKE_BUILD_TYPE=Release \
        -DCMAKE_INSTALL_PREFIX=/usr/local
    cmake --build "$sdk_build" --parallel "$(nproc)"
    $SUDO cmake --install "$sdk_build"
    $SUDO ldconfig
}

install_motor_udev_rule() {
    local properties
    log "Installing AIBOT motor board udev rule"
    $SUDO rm -f \
        /etc/udev/rules.d/99-aibot-motor.rules \
        /etc/udev/rules.d/99-aibot-base.rules
    $SUDO install -m 0644 \
        "${REPO_ROOT}/src/aibot_motor_board/config/99-aibot-motor-board.rules" \
        /etc/udev/rules.d/99-aibot-motor-board.rules
    reload_motor_udev_rule
    [[ "$IMAGE_BUILD" == false ]] || return 0
    if [[ -e /dev/linobase ]]; then
        properties="$(udevadm info --query=property --name=/dev/linobase)" \
            || die "Could not identify /dev/linobase"
        grep -qx 'ID_VENDOR_ID=10c4' <<< "$properties" \
            && grep -qx 'ID_MODEL_ID=ea60' <<< "$properties" \
            && grep -q '^ID_SERIAL_SHORT=AIBOT' <<< "$properties" \
            || die "/dev/linobase does not identify an AIBOT motor board; check for conflicting udev rules"
        log "Motor board device is available at /dev/linobase"
    else
        printf 'WARNING: /dev/linobase not found. Check the board USB connection and serial ID; the rule will also apply when the board is connected.\n' >&2
    fi
}

install_lidar_udev_rule() {
    local properties
    log "Installing AIBOT lidar udev rule"
    $SUDO install -m 0644 \
        "${REPO_ROOT}/config/99-aibot-lidar.rules" \
        /etc/udev/rules.d/99-aibot-lidar.rules
    reload_lidar_udev_rule
    [[ "$IMAGE_BUILD" == false ]] || return 0
    if [[ -e /dev/ydlidar ]]; then
        properties="$(udevadm info --query=property --name=/dev/ydlidar)" \
            || die "Could not identify /dev/ydlidar"
        grep -qx 'ID_VENDOR_ID=10c4' <<< "$properties" \
            && grep -qx 'ID_MODEL_ID=ea60' <<< "$properties" \
            && grep -qx 'ID_SERIAL_SHORT=0001' <<< "$properties" \
            || die "/dev/ydlidar does not identify the expected lidar USB adapter"
        log "Lidar device is available at /dev/ydlidar"
    else
        printf 'WARNING: /dev/ydlidar not found. Check the lidar USB connection and serial ID; the rule will also apply when connected.\n' >&2
    fi
}

install_ethernet_netplan() {
    command -v netplan >/dev/null || { printf 'WARNING: netplan not found, skipping Ethernet setup\n' >&2; return; }
    log "Enabling DHCP on the Ethernet port via Netplan"
    $SUDO install -m 0600 "${REPO_ROOT}/config/60-ethernet-dhcp.yaml" /etc/netplan/60-ethernet-dhcp.yaml
    if ! $SUDO netplan generate; then
        $SUDO rm -f /etc/netplan/60-ethernet-dhcp.yaml
        die "Netplan rejected the Ethernet configuration"
    fi
    [[ "$IMAGE_BUILD" == true ]] || $SUDO netplan apply
}

usage() {
    echo "Usage: $0 [--image-build]"
}

main() {
    case "${1:-}" in
        "") ;;
        --image-build)
            [[ $# -eq 1 ]] || { usage >&2; exit 1; }
            IMAGE_BUILD=true
            ;;
        -h|--help) usage; return ;;
        *) usage >&2; exit 1 ;;
    esac

    check_platform

    if ros_installed; then
        log "ROS 2 ${ROS_DISTRO_NAME} is already installed, skipping"
    else
        timed_step "Configure locale" set_locale
        timed_step "Configure ROS apt repository" enable_repositories
        timed_step "Install ROS base" install_ros
        ros_installed || die "ROS 2 ${ROS_DISTRO_NAME} installation failed"
    fi
    setup_environment
    timed_step "Install base and ROS build dependencies" install_base_dependencies
    timed_step "Install camera and lidar dependencies" install_sensor_dependencies
    timed_step "Install robot-description dependencies" install_description_dependencies
    timed_step "Build and install YDLIDAR SDK" install_ydlidar_sdk
    timed_step "Install motor-board udev rule" install_motor_udev_rule
    timed_step "Install lidar udev rule" install_lidar_udev_rule
    timed_step "Configure Ethernet DHCP" install_ethernet_netplan
    timed_step "Import and build ROS workspace" "${REPO_ROOT}/build-workspace.sh"

    if [[ "$IMAGE_BUILD" == true ]]; then
        log "System dependencies and the ROS workspace are ready in the image."
    else
        log "Done. Open a new shell to use the ROS workspace. Rebuild source changes with ./build-workspace.sh."
    fi
}

main "$@"
