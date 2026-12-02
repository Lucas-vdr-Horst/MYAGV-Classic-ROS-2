# Command-center monitoring

The robot runs ROS nodes and publishes sensor topics. The command-center
computer runs RViz and ROS command-line tools; it does not start robot drivers
or control the robot. For robot-side setup, see
[robot operation](robot-operation.md).

## Requirements

- A Linux PC or laptop with Docker Engine and Docker Compose.
- A graphical X11 session or XWayland and `xhost`.
- Robot and command-center on the same reachable network.
- A compatible ROS 2 middleware setup on both hosts.

The configured `osrf/ros:jazzy-desktop` image is available for `amd64`; ARM
systems need a compatible Jazzy desktop image. The commands below assume a
standard rootful Docker installation.

## Start sensor nodes on the robot

The prebuilt image keeps the checkout at `~/myagv_classic_ros_2`. If you
installed manually, replace that path with your checkout location. Start the
lidar in a sourced terminal on the robot:

```bash
cd ~/myagv_classic_ros_2/robot
source /opt/ros/jazzy/setup.bash
source install/setup.bash
ros2 launch aibot_lidar lidar.launch.py
```

If you also want to view the camera, start it in a second sourced robot
terminal:

```bash
cd ~/myagv_classic_ros_2/robot
source /opt/ros/jazzy/setup.bash
source install/setup.bash
ros2 launch aibot_camera camera.launch.py
```

The combined launch is also available as
`ros2 launch aibot_bringup robot.launch.py`; it includes the motor-board
driver, lidar, and camera. It does not issue movement commands.

## Start RViz on the command-center

Clone the repository on the command-center if it is not already present, then
run these commands from a terminal in the graphical session:

```bash
git clone https://github.com/Lucas-vdr-Horst/MYAGV-Classic-ROS-2.git
cd MYAGV-Classic-ROS-2/command_center
export ROS_DOMAIN_ID=0
xhost +si:localuser:root
docker compose up -d --build
docker compose exec ros_monitor bash -c \
  'source /opt/ros/jazzy/setup.bash && source /opt/aibot_ws/install/setup.bash && exec rviz2 -d /opt/aibot/monitoring.rviz'
```

The RViz configuration displays `/scan` in the `laser` frame and the camera
image from `/camera/image_raw/compressed` using JPEG image transport. Both
subscriptions use Keep Last, best-effort, volatile QoS. The camera feed is
provided by the robot's camera launch; it is not started by the command-center
container. The container builds `aibot_description` so package mesh resources
in the robot description can be resolved by RViz. Rebuild the container after
updating the mesh or compressed image transport plugin.

Software rendering is enabled, so the container does not require GPU device
access. Close RViz to return to the shell.

To inspect the ROS node and topic connections, open a second command-center
terminal and run rqt_graph in the same container:

```bash
docker compose exec ros_monitor bash -c \
  'source /opt/ros/jazzy/setup.bash && exec ros2 run rqt_graph rqt_graph'
```

The graph shows nodes discovered in the configured ROS domain. Rebuild the
container after changing its installed ROS packages.

Inspect topics or a scan from another command-center terminal:

```bash
docker compose exec ros_monitor bash -c \
  'source /opt/ros/jazzy/setup.bash && ros2 topic list -t'
docker compose exec ros_monitor bash -c \
  'source /opt/ros/jazzy/setup.bash && ros2 topic echo --once --qos-reliability best_effort /scan'
```

## ROS 2 network settings

`ROS_DOMAIN_ID` must match on the robot and command-center. Set it before
launching ROS nodes or starting the container. The default is `0`. For normal
DDS discovery, leave `ROS_AUTOMATIC_DISCOVERY_RANGE` as `SUBNET` and do not
set `ROS_LOCALHOST_ONLY=1` on the robot. The compose service uses host
networking and passes the discovery settings through.

Wi-Fi client isolation, multicast filtering, VPNs, or firewalls can block
discovery or DDS traffic. Ensure both hosts can reach each other and use
compatible middleware. See the
[ROS 2 discovery guide](https://docs.ros.org/en/jazzy/Tutorials/Advanced/Improved-Dynamic-Discovery.html)
for static peers and discovery configuration. If ROS CLI discovery was
started with different environment settings, restart the local daemon:

```bash
ros2 daemon stop
```

## Stop and clean up

When finished, stop the container and revoke the X11 access grant:

```bash
docker compose down
xhost -si:localuser:root
```

The X11 grant permits local root processes to access the graphical session
while enabled. Host networking exposes the container to the command-center's
network. Use these settings only on a trusted machine and network. ROS 2
without additional security is not an authorization boundary: other nodes on
the ROS network may publish commands even though this workstation does not
start a steering tool.
