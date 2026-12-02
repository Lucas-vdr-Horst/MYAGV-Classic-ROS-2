#!/usr/bin/env bash
set -Eeuo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROS_SETUP="/opt/ros/jazzy/setup.bash"

[[ -f "$ROS_SETUP" ]] || {
    printf 'ERROR: ROS 2 Jazzy is not installed at %s\n' "$ROS_SETUP" >&2
    exit 1
}

cd "$REPO_ROOT"

# Build against the ROS underlay, not a workspace overlay sourced by the caller.
unset AMENT_PREFIX_PATH COLCON_PREFIX_PATH CMAKE_PREFIX_PATH
unset LD_LIBRARY_PATH PYTHONPATH ROS_PACKAGE_PATH
export PATH="/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"
source "$ROS_SETUP"

vcs import --input config/ros.repos src
colcon build --base-paths src
