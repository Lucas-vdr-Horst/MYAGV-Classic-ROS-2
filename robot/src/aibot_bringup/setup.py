from glob import glob

from setuptools import find_packages, setup


package_name = "aibot_bringup"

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
    description="Combined bringup for the AIBOT robot.",
    license="GPL-3.0-or-later",
)
