# MyAGV project for Applied Robotics and Autonomous Systems ACIT4820

This project is based on MyAGV from Elepehant Robotics. Note that it's not the 2023 version of the robot, but the older one.

## Install
1. Flash Ubuntu Server 24.04 LTS (64-bit) onto the SD card.
The robot uses raspberry pi 4.
Raspberry Imager is recommended, it contains the image under "Other general-purpose OS" -> "Ubuntu" -> "Ubuntu Server 24.04 LTS (64-bit)".
Configure your wifi and enable ssh in the Raspberry Imager before flashing the SD card, for the easiest headless setup.
2. Insert the SD card into the Raspberry Pi 4 and power it on.
3. Connect to the Raspberry Pi via SSH using the configured wifi network.
4. Clone this repository:
```bash
git clone https://gitlab.com/Lucas_van_der_Horst/aras_myagv.git
cd aras_myagv
```
5. Run the installation script:
```bash
./install.sh
```