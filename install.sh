#!/usr/bin/env bash
# Installer for the ARAS MyAGV setup.
# Target: Ubuntu Server 24.04 LTS (Noble), 64-bit (arm64, Raspberry Pi 4).
set -euo pipefail

ROS_DISTRO_NAME="jazzy"
ROS_PACKAGE="ros-${ROS_DISTRO_NAME}-ros-base" # no GUI tools on a headless server
UBUNTU_REQUIRED="noble"
REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
YDLIDAR_DRIVER_COMMIT="4ef70d3f32a85704ade0be54b214f3763b1ab3e8"
YDLIDAR_SDK_COMMIT="e008f32ed7477c6351b49e2215f8fc5a797b8959"
YDLIDAR_SDK_MANIFEST="/var/lib/aibot/ydlidar-sdk-install-manifest.txt"
IMAGE_BUILD=false

log() { printf '\n\033[1;34m==> %s\033[0m\n' "$*"; }
die() { printf '\033[1;31mERROR: %s\033[0m\n' "$*" >&2; exit 1; }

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
    log "Installing ${ROS_PACKAGE} and ros-dev-tools"
    $SUDO apt-get update
    $SUDO apt-get upgrade -y
    $SUDO apt-get install -y "$ROS_PACKAGE" ros-dev-tools
}

setup_environment() {
    local line="source /opt/ros/${ROS_DISTRO_NAME}/setup.bash"
    local bashrc
    bashrc="$(bashrc_path)"
    if ! grep -qxF "$line" "$bashrc" 2>/dev/null; then
        log "Adding ROS 2 environment to ${bashrc}"
        echo "$line" >> "$bashrc"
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
    local action="$1"
    [[ "$IMAGE_BUILD" == false ]] || return 0
    command -v udevadm >/dev/null || die "udevadm is required to apply the motor board rule"
    $SUDO udevadm control --reload-rules
    $SUDO udevadm trigger --action="$action" --subsystem-match=tty \
        --property-match='ID_SERIAL_SHORT=AIBOT*' --settle
}

reload_lidar_udev_rule() {
    local action="$1"
    [[ "$IMAGE_BUILD" == false ]] || return 0
    command -v udevadm >/dev/null || die "udevadm is required to apply the lidar rule"
    $SUDO udevadm control --reload-rules
    $SUDO udevadm trigger --action="$action" --subsystem-match=tty \
        --property-match='ID_SERIAL_SHORT=0001' --settle
}

uninstall_ydlidar_sdk() {
    if [[ -f "$YDLIDAR_SDK_MANIFEST" ]]; then
        log "Removing files installed by the YDLIDAR SDK"
        while IFS= read -r installed_file; do
            [[ "$installed_file" == /usr/local/* ]] \
                || die "Unexpected path in YDLIDAR SDK manifest: ${installed_file}"
            $SUDO rm -f -- "$installed_file"
        done < "$YDLIDAR_SDK_MANIFEST"
        $SUDO rm -f -- "$YDLIDAR_SDK_MANIFEST"
        $SUDO ldconfig
    fi
}

uninstall() {
    log "Uninstalling ROS 2 ${ROS_DISTRO_NAME}"
    uninstall_ydlidar_sdk
    $SUDO rm -f \
        /etc/udev/rules.d/99-aibot-base.rules \
        /etc/udev/rules.d/99-aibot-motor.rules \
        /etc/udev/rules.d/99-aibot-lidar.rules
    if [[ -f /etc/netplan/60-ethernet-dhcp.yaml ]]; then
        $SUDO rm -f /etc/netplan/60-ethernet-dhcp.yaml
        command -v netplan >/dev/null && $SUDO netplan apply || true
    fi
    if command -v udevadm >/dev/null; then
        reload_motor_udev_rule change
        reload_lidar_udev_rule change
    fi
    $SUDO apt-get remove -y "~nros-${ROS_DISTRO_NAME}-*" || true
    $SUDO apt-get remove -y ros2-apt-source || true
    $SUDO apt-get update
    $SUDO apt-get autoremove -y

    local bashrc
    bashrc="$(bashrc_path)"
    if [[ -f "$bashrc" ]]; then
        sed -i "\|^source /opt/ros/${ROS_DISTRO_NAME}/setup.bash\$|d" "$bashrc"
    fi

    # Locale settings and the universe repository are left untouched on purpose.
    log "Uninstall complete"
}

install_base_dependencies() {
    log "Installing AIBOT base driver dependencies"
    $SUDO apt-get install -y \
        net-tools \
        openssh-server \
        python3-serial \
        python3-pytest \
        "ros-${ROS_DISTRO_NAME}-geometry-msgs" \
        "ros-${ROS_DISTRO_NAME}-nav-msgs" \
        "ros-${ROS_DISTRO_NAME}-sensor-msgs" \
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
        v4l-utils \
        "ros-${ROS_DISTRO_NAME}-std-srvs" \
        "ros-${ROS_DISTRO_NAME}-visualization-msgs"
}

install_aras_dependencies() {
    log "Installing ARAS mapping dependencies"
    $SUDO apt-get install -y \
        "ros-${ROS_DISTRO_NAME}-nav2-map-server" \
        "ros-${ROS_DISTRO_NAME}-robot-state-publisher" \
        "ros-${ROS_DISTRO_NAME}-slam-toolbox" \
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
    local install_manifest="${sdk_build}/install_manifest.txt"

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
    [[ -s "$install_manifest" ]] \
        || die "YDLIDAR SDK install manifest was not generated at ${install_manifest}"
    $SUDO install -D -m 0644 "$install_manifest" "$YDLIDAR_SDK_MANIFEST"
    $SUDO ldconfig
}

install_ydlidar_driver_source() {
    log "Checking out the pinned YDLIDAR ROS 2 driver"
    checkout_pinned_repository \
        "https://github.com/YDLIDAR/ydlidar_ros2_driver.git" \
        "$YDLIDAR_DRIVER_COMMIT" \
        "${REPO_ROOT}/src/ydlidar_ros2_driver"
}

install_motor_udev_rule() {
    local properties
    log "Installing AIBOT motor board udev rule"
    $SUDO rm -f /etc/udev/rules.d/99-aibot-motor.rules # old name before the rename
    $SUDO install -m 0644 \
        "${REPO_ROOT}/src/aibot_base/config/99-aibot-base.rules" \
        /etc/udev/rules.d/99-aibot-base.rules
    reload_motor_udev_rule add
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
    reload_lidar_udev_rule add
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
    echo "Usage: $0 [--motor-udev-only|--lidar-udev-only|--uninstall|--image-build]"
}

main() {
    case "${1:-}" in
        "") ;;
        --uninstall) check_platform; uninstall; return ;;
        --motor-udev-only) check_platform; install_motor_udev_rule; return ;;
        --lidar-udev-only) check_platform; install_lidar_udev_rule; return ;;
        --image-build) IMAGE_BUILD=true ;;
        -h|--help) usage; return ;;
        *) usage >&2; exit 1 ;;
    esac

    check_platform

    if ros_installed; then
        log "ROS 2 ${ROS_DISTRO_NAME} is already installed, skipping"
    else
        set_locale
        enable_repositories
        install_ros
        ros_installed || die "ROS 2 ${ROS_DISTRO_NAME} installation failed"
    fi
    setup_environment
    install_base_dependencies
    install_sensor_dependencies
    install_aras_dependencies
    install_ydlidar_sdk
    install_ydlidar_driver_source
    install_motor_udev_rule
    install_lidar_udev_rule
    install_ethernet_netplan

    log "Done. Build the workspace with: source /opt/ros/${ROS_DISTRO_NAME}/setup.bash && colcon build --base-paths src"
}

main "$@"
