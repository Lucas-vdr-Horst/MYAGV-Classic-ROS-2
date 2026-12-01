# command_center monitoring

The robot runs ROS nodes and publishes sensor topics. The command_center runs
RViz and ROS command-line tools only; it does not start robot drivers or
steering controls. For robot-side bring-up, see [robot operation](robot-operation.md).

## Requirements

- A Linux PC or laptop with Docker Engine and Docker Compose.
- A graphical X11 session or XWayland and `xhost`.
- Robot and command_center on the same reachable network.
- A compatible ROS 2 middleware setup on both hosts.

The configured `osrf/ros:jazzy-desktop` image is available for `amd64`; ARM
systems need a compatible Jazzy desktop image. The commands below assume a
standard rootful Docker installation.

## Start the robot lidar

On the robot:

```bash
cd ~/aras_myagv
source /opt/ros/jazzy/setup.bash
source install/setup.bash
ros2 launch aibot_lidar lidar.launch.py
```

In a second sourced robot terminal, publish the model and its fixed transforms:

```bash
ros2 launch aras description.launch.py
```

The SLAM launch already starts this publisher; do not run both together.

## Start RViz on the command_center

Clone the repository on the command_center and run these commands from the graphical
session terminal:

```bash
git clone https://gitlab.com/Lucas_van_der_Horst/aras_myagv.git
cd aras_myagv/command_center
export ROS_DOMAIN_ID=0
xhost +si:localuser:root
docker compose up -d --build
docker compose exec ros_monitor bash -c \
  'source /opt/ros/jazzy/setup.bash && exec rviz2 -d /opt/aibot/monitoring.rviz'
```

The RViz configuration displays `/scan` in the `laser` frame and the camera
image from `/camera/image_raw/compressed` using JPEG image transport. Both
subscriptions use Keep Last, best-effort, volatile QoS. The image feed is
provided by the robot's camera launch, either through
`ros2 launch aibot_bringup robot.launch.py` or by starting
`ros2 launch aibot_camera camera.launch.py` independently; it is not started
by the command_center container. Rebuild the container after updating the
project to install the compressed image transport plugin.
Software rendering is enabled, so the container does not require GPU device
access. Close RViz to return to the shell.

Both RViz views display the robot from `/robot_description` using simple URDF
shapes, including the body, wheels, and lidar. No mesh or robot workspace is
needed on the command_center. The model uses approximate visual geometry and
the wheels are fixed; it does not show wheel rotation.

Inspect topics or a scan from another command_center terminal:

```bash
docker compose exec ros_monitor bash -c \
  'source /opt/ros/jazzy/setup.bash && ros2 topic list -t'
docker compose exec ros_monitor bash -c \
  'source /opt/ros/jazzy/setup.bash && ros2 topic echo --once --qos-reliability best_effort /scan'
```

## View a SLAM map

Start `ros2 launch aras slam.launch.py` on the robot instead of the standalone
lidar launch; see [experimental SLAM](robot-operation.md#experimental-slam).
On the command_center, start the container as above, then open the SLAM view:

```bash
docker compose exec ros_monitor bash -c \
  'source /opt/ros/jazzy/setup.bash && exec rviz2 -d /opt/aibot/slam.rviz'
```

The SLAM view uses the `map` fixed frame and displays `/map` with reliable,
transient-local QoS and `/scan` with best-effort QoS. It also retains the
optional camera image. The standalone sensor view remains available through
`monitoring.rviz` and uses the `laser` fixed frame.

If the container was created before `slam.rviz` was added, run
`docker compose up -d` again to recreate it with the new file mounted.

## ROS 2 network settings

`ROS_DOMAIN_ID` must match on the robot and command_center. Set it before launching
ROS nodes or starting the container. The default is `0`. For normal DDS
discovery, leave `ROS_AUTOMATIC_DISCOVERY_RANGE` as `SUBNET` and do not set
`ROS_LOCALHOST_ONLY=1` on the robot. The compose service uses host networking
and passes the discovery settings through.

Wi-Fi client isolation, multicast filtering, VPNs, or firewalls can block
discovery or DDS traffic. Ensure both hosts can reach each other and use
compatible middleware. See the [ROS 2 discovery guide](https://docs.ros.org/en/jazzy/Tutorials/Advanced/Improved-Dynamic-Discovery.html)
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
while enabled. Host networking exposes the container to the command_center's network.
Use these settings only on a trusted machine and network. ROS 2 without additional
security is not an authorization boundary: other nodes on the ROS network may
publish commands even though this workstation does not start a steering tool.
