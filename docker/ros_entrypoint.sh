#!/usr/bin/env bash

set -e

export FASTDDS_BUILTIN_TRANSPORTS=UDPv4

if [ -f "/usr/local/bin/copy_configs.sh" ]; then
  /usr/local/bin/copy_configs.sh
fi

source "/opt/ros/${ROS_DISTRO}/setup.bash"

# Source the built local workspace
if [ -f "/opt/ros_ws/install/setup.bash" ]; then
  source "/opt/ros_ws/install/setup.bash"
fi

exec "$@"

