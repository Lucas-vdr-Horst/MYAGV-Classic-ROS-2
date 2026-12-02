from glob import glob

from setuptools import find_packages, setup


package_name = "aibot_lidar"

setup(
    name=package_name,
    version="0.1.0",
    packages=find_packages(exclude=["test"]),
    data_files=[
        ("share/ament_index/resource_index/packages", ["resource/" + package_name]),
        ("share/" + package_name, ["package.xml"]),
        ("share/" + package_name + "/launch", glob("launch/*.launch.py")),
        ("share/" + package_name + "/config", glob("config/*")),
    ],
    install_requires=["setuptools"],
    zip_safe=True,
    maintainer="ARAS MyAGV",
    maintainer_email="maintainer@example.com",
    description="Robot-specific YDLIDAR launch configuration.",
    license="GPL-3.0-or-later",
)
