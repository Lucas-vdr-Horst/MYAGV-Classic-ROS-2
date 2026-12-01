# MYAGV Classic ROS 2

ROS 2 Jazzy support for the Elephant Robotics MyAGV, targeting Ubuntu Server
24.04 on a Raspberry Pi 4. The workspace includes the motor-board driver,
lidar and camera support, and a Docker-based RViz monitor for a separate
command-center computer.

## Get started with the Raspberry Pi image

The quickest way to try the project is the prebuilt Raspberry Pi image. If no
image is attached to a release yet, use the
[manual installation guide](docs/installation.md) instead.

1. Download the latest `.img.xz` image from the project's
   [GitHub Releases](https://github.com/Lucas-vdr-Horst/MYAGV-Classic-ROS-2/releases/latest).
2. Flash it to an SD card with Raspberry Pi Imager or another image-writing
   tool.
3. Optional: before first boot, configure Wi-Fi with the
   [Wi-Fi setup guide](docs/raspberry-pi-image.md#configure-wi-fi-before-first-boot).
   Ethernet uses DHCP by default.
4. Boot the Pi, find its IP address in your router, and connect:

   ```bash
   ssh ubuntu@PI_IP_ADDRESS
   ```

   The initial password is `MyAGV`. It is shared by all images, so change it
   immediately when prompted and use the image only on a trusted network until
   you do.
5. Build the workspace:

   ```bash
   cd ~/myagv_classic_ros_2
   source /opt/ros/jazzy/setup.bash
   colcon build --base-paths src
   source install/setup.bash
   ```

   For a cautious first motor test, follow the
   [robot operation guide](docs/robot-operation.md#safety-first) before
   starting any driver or control node.

## Documentation

- [Raspberry Pi image](docs/raspberry-pi-image.md) — flashing, first boot,
  Wi-Fi, updates, and building the image yourself.
- [Installation](docs/installation.md) — manual installation and USB device
  setup if you are not using the image.
- [Robot operation](docs/robot-operation.md) — motor, lidar, and camera
  launches, teleoperation, safety, and limitations.
- [Command-center monitoring](docs/command-center-monitoring.md) — run RViz
  and ROS tools from another computer.
- [Troubleshooting](docs/troubleshooting.md) — common hardware and ROS issues.
- [Hardware reference](docs/hardware-reference.md) — observations,
  implementation details, and open questions.
- [Development](docs/development.md) — workspace, tests, and contribution
  workflow.

The documentation is written in Markdown and configured for
[Read the Docs](https://readthedocs.org/) using MkDocs. See [the documentation
home](docs/index.md) to choose a guide.

## License

The project-maintained ROS 2 packages are licensed under the GNU General Public
License v3.0 or (at your option) any later version. See [LICENSE](LICENSE).
Third-party packages and vendored sources retain their own licenses; in
particular, the YDLIDAR ROS 2 driver is separately licensed under MIT.
