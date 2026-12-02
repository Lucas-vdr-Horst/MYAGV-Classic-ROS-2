#!/usr/bin/env bash
set -Eeuo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROS_SETUP="/opt/ros/jazzy/setup.bash"

timed_step() {
    local name="$1"
    shift
    local start_ms status elapsed_ms
    start_ms="$(date +%s%3N)"
    printf '\n==> %s\n' "$name"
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

[[ -f "$ROS_SETUP" ]] || {
    printf 'ERROR: ROS 2 Jazzy is not installed at %s\n' "$ROS_SETUP" >&2
    exit 1
}

cd "$REPO_ROOT"

# Build against the ROS underlay, not a workspace overlay sourced by the caller.
unset AMENT_PREFIX_PATH COLCON_PREFIX_PATH CMAKE_PREFIX_PATH
unset LD_LIBRARY_PATH PYTHONPATH ROS_PACKAGE_PATH
export PATH="/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"
# ROS setup scripts read optional variables such as AMENT_TRACE_SETUP_FILES.
set +u
source "$ROS_SETUP"
set -u

timed_step "Import pinned ROS source dependencies" \
    vcs import --input ros.repos src
timed_step "Build ROS workspace with colcon" \
    colcon build --base-paths src
