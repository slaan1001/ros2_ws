FROM ros:jazzy-ros-base AS dev

SHELL ["/bin/bash", "-o", "pipefail", "-c"]

RUN apt-get update && \
    apt-get install --no-install-recommends --yes \
      build-essential \
      git \
      python3-colcon-common-extensions \
      python3-rosdep && \
    rm -rf /var/lib/apt/lists/*

RUN apt-get update && \
    apt-get install -y --no-install-recommends can-utils

RUN rosdep update --rosdistro="${ROS_DISTRO}"

# gtsam points and glim install
RUN apt-get update && \
    apt-get install -y --no-install-recommends curl gpg

RUN curl -s https://koide3.github.io/ppa/setup_ppa.sh | sudo bash

RUN apt-get update && apt-get install -y --no-install-recommends \
    libiridescence-dev \
    libboost-all-dev \
    libglfw3-dev \
    libmetis-dev \
    libgtsam-points-dev \
    ros-jazzy-glim-ros \
    ros-jazzy-foxglove-bridge \
    ros-jazzy-navigation2 \
    ros-jazzy-nav2-bringup \
    && rm -rf /var/lib/apt/lists/*
    
RUN ldconfig

ENV ROS_WS=/opt/ros_ws
WORKDIR $ROS_WS
RUN mkdir -p src

WORKDIR $ROS_WS/src

# Install git and ssh client
RUN apt-get update && apt-get install -y git openssh-client

# Add host key to known_hosts
RUN mkdir -p -m 0700 ~/.ssh && ssh-keyscan github.com >> ~/.ssh/known_hosts

RUN --mount=type=ssh git clone --recursive https://github.com/xR3b0rn/dbcppp.git 
ARG CACHE_BUST=1
RUN --mount=type=ssh git clone --recursive git@github.com:slaan1001/glim_localization.git
ARG CACHE_BUST=1
RUN --mount=type=ssh git clone --recursive git@github.com:slaan1001/nav2_config.git
ARG CACHE_BUST=1
RUN --mount=type=ssh git clone --recursive git@github.com:slaan1001/velodyne.git
ARG CACHE_BUST=1
RUN --mount=type=ssh git clone --recursive git@github.com:slaan1001/vbox_3i_driver.git
ARG CACHE_BUST=1
RUN --mount=type=ssh git clone --recursive git@github.com:slaan1001/terrabot.git

WORKDIR $ROS_WS

RUN rosdep update
RUN apt-get update && \
    rosdep install \
      --from-paths src \
      --ignore-src \
      --rosdistro="${ROS_DISTRO}" \
      --default-yes \
      --skip-keys "dbcppp glim" && \
    rm -rf /var/lib/apt/lists/*

COPY configs /opt/ros_ws/docker/configs
COPY copy_configs.sh /usr/local/bin/copy_configs.sh
RUN chmod +x /usr/local/bin/copy_configs.sh && /usr/local/bin/copy_configs.sh

RUN source /opt/ros/${ROS_DISTRO}/setup.bash && colcon build --symlink-install

COPY ros_entrypoint.sh /usr/local/bin/ros_entrypoint.sh
RUN chmod 0555 /usr/local/bin/ros_entrypoint.sh

ENTRYPOINT ["/usr/local/bin/ros_entrypoint.sh"]
CMD ["bash"]