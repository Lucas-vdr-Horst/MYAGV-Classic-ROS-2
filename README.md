# MYAGV Classic ROS 2

<p align="center">
  <a href="docs/videos/teleop-floor-test.mp4">
    <img src="docs/images/myagv-classic-floor-test.jpg" alt="MyAGV Classic robot during a floor teleoperation test. Click to watch the demo." width="480">
  </a>
</p>

<p align="center">
  <a href="https://docs.ros.org/en/jazzy/"><img src="https://img.shields.io/badge/ROS_2-Jazzy-22314E?logo=ros" alt="ROS 2 Jazzy"></a>
  <a href="https://releases.ubuntu.com/24.04/"><img src="https://img.shields.io/badge/Ubuntu-24.04-E95420?logo=ubuntu&amp;logoColor=white" alt="Ubuntu 24.04"></a>
  <a href="https://myagv-classic-ros-2.readthedocs.io/en/latest/"><img src="https://img.shields.io/badge/Docs-Read_the_Docs-8CA1AF?logo=readthedocs&amp;logoColor=white" alt="Read the Docs"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/Project_packages-GPL--3.0--or--later-blue" alt="Project packages: GPL-3.0-or-later"></a>
</p>

The goal of this project is to provide a modern ROS 2 software platform for
the older Elephant Robotics MyAGV generation, not the newer
2023 model. “MyAGV Classic” is our descriptive name for this older robot, not
an official Elephant Robotics model name.

The ROS 2 Jazzy workspace targets Ubuntu Server 24.04 on a Raspberry Pi 4. It
includes the motor-board driver, lidar and camera support, and a Docker-based
RViz monitor for a separate command-center computer.

Basic teleoperation has been demonstrated, but mapping and autonomous
navigation are future work. See the [project status](docs/index.md#project-status)
for current capabilities and known limitations.

Robot-side software and image tools live in `robot/`. The separate
`command_center/` folder contains the RViz workstation setup.

Watch the [20-second floor teleoperation demo](docs/videos/teleop-floor-test.mp4).

## Get started

There is currently no prebuilt image in
[GitHub Releases](https://github.com/Lucas-vdr-Horst/MYAGV-Classic-ROS-2/releases).
For now, install Ubuntu Server 24.04 LTS (64-bit) on the Raspberry Pi 4 or
another compatible computer, then follow the
[manual installation guide](docs/installation.md):

```bash
git clone https://github.com/Lucas-vdr-Horst/MYAGV-Classic-ROS-2.git
cd MYAGV-Classic-ROS-2/robot
./install.sh
```

The installer adds the pinned YDLIDAR ROS driver and builds the workspace.
Open a new terminal after it finishes; ROS and the project packages are
automatically available there. To rebuild after changing source files, run
`./build-workspace.sh`.

Before a first motor test, read the
[robot operation safety notes](docs/robot-operation.md#safety-first).
The [Raspberry Pi image guide](docs/raspberry-pi-image.md) explains how to
build a flashable image and configure Wi-Fi.

## Documentation

Browse the guides on
[Read the Docs](https://myagv-classic-ros-2.readthedocs.io/en/latest/), or
read the Markdown files below directly.

### Robot

- [Raspberry Pi image](docs/raspberry-pi-image.md) — image availability,
  first-boot setup, Wi-Fi, updates, and building an image yourself.
- [Installation](docs/installation.md) — manual installation and USB device
  setup if you are not using the image.
- [Robot operation](docs/robot-operation.md) — motor, lidar, and camera
  launches, teleoperation, safety, and limitations.
- [Troubleshooting](docs/troubleshooting.md) — common hardware and ROS issues.

### Command center

- [Command-center monitoring](docs/command-center-monitoring.md) — run RViz
  and ROS tools from another computer.

### Development and reference

- [Hardware reference](docs/hardware-reference.md) — observations,
  implementation details, and open questions.
- [Development](docs/development.md) — workspace, tests, and contribution
  workflow.

## License

The project-maintained ROS 2 packages are licensed under the GNU General Public
License v3.0 or (at your option) any later version. See [LICENSE](LICENSE).
Third-party packages and vendored sources retain their own licenses; in
particular, the YDLIDAR ROS 2 driver is separately licensed under MIT.
