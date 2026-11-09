FROM osrf/ros:jazzy-desktop

RUN apt-get update && \
    apt-get install -y --no-install-recommends ros-jazzy-compressed-image-transport && \
    rm -rf /var/lib/apt/lists/*

RUN echo "source /opt/ros/jazzy/setup.bash" >> /root/.bashrc
