FROM osrf/ros:jazzy-desktop

RUN apt-get update && \
    apt-get install -y --no-install-recommends \
        build-essential \
        cmake \
        python3-colcon-common-extensions \
        ros-jazzy-ament-cmake \
        ros-jazzy-compressed-image-transport \
        ros-jazzy-rqt-graph \
        ros-jazzy-robot-state-publisher \
        ros-jazzy-xacro && \
    rm -rf /var/lib/apt/lists/*

WORKDIR /opt/aibot_ws
COPY robot/src/aibot_description ./src/aibot_description
RUN /bin/bash -c "source /opt/ros/jazzy/setup.bash && \
    colcon build --base-paths src --packages-select aibot_description"

RUN echo "source /opt/ros/jazzy/setup.bash" >> /root/.bashrc && \
    echo "source /opt/aibot_ws/install/setup.bash" >> /root/.bashrc
