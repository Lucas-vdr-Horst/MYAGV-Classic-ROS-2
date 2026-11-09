#!/usr/bin/env bash
# Installer for the ARAS MyAGV setup.
# Target: Ubuntu Server 24.04 LTS (Noble), 64-bit (arm64, Raspberry Pi 4).
set -euo pipefail

ROS_DISTRO_NAME="jazzy"
ROS_PACKAGE="ros-${ROS_DISTRO_NAME}-ros-base" # no GUI tools on a headless server
UBUNTU_REQUIRED="noble"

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
        echo "$(getent passwd "$SUDO_USER" | cut -d: -f6)/.bashrc"
    else
        echo "${HOME}/.bashrc"
    fi
}

uninstall() {
    log "Uninstalling ROS 2 ${ROS_DISTRO_NAME}"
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

usage() {
    echo "Usage: $0 [--uninstall]"
}

main() {
    case "${1:-}" in
        "") ;;
        --uninstall) check_platform; uninstall; return ;;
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

    # Future installation steps go here.

    log "Done. Open a new shell or run: source /opt/ros/${ROS_DISTRO_NAME}/setup.bash"
}

main "$@"
