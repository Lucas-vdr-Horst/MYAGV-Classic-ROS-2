from glob import glob

from setuptools import find_packages, setup


package_name = "aibot_camera"

setup(
    name=package_name,
    version="0.1.0",
    packages=find_packages(exclude=["test"]),
    data_files=[
        ("share/ament_index/resource_index/packages", ["resource/" + package_name]),
        ("share/" + package_name, ["package.xml"]),
        ("share/" + package_name + "/launch", glob("launch/*.launch.py")),
    ],
    install_requires=["setuptools"],
    zip_safe=True,
    maintainer="ARAS MyAGV",
    maintainer_email="maintainer@example.com",
    description="OV5647 camera capture and ROS 2 image streaming.",
    license="GPL-3.0-or-later",
    tests_require=["pytest"],
    entry_points={
        "console_scripts": [
            "capture_photo = aibot_camera.capture_photo:main",
            "camera_stream = aibot_camera.camera_stream:main",
        ],
    },
)
