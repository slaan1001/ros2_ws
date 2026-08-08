#!/usr/bin/env bash
set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# Run copy_configs.sh on host machine immediately after container starts
(
    for i in {1..30}; do
        CONTAINER_ID=$(docker ps -q --filter "ancestor=vbox_velodyne_glim_nav2:v1.0" 2>/dev/null | head -n 1)
        if [ -z "$CONTAINER_ID" ]; then
            CONTAINER_ID=$(sudo docker ps -q --filter "ancestor=vbox_velodyne_glim_nav2:v1.0" 2>/dev/null | head -n 1)
        fi

        if [ -n "$CONTAINER_ID" ]; then
            sleep 1
            "$SCRIPT_DIR/copy_configs.sh" "$CONTAINER_ID" >/dev/null 2>&1
            break
        fi
        sleep 0.5
    done
) &

sudo docker run -it --rm \
  --net=host --ipc=host \
  -e ROS_DOMAIN_ID="${ROS_DOMAIN_ID:-0}" \
  -e FASTDDS_BUILTIN_TRANSPORTS=UDPv4 \
  -v /dev/shm:/dev/shm \
  -v "${HOME}:${HOME}" \
  --privileged \
  vbox_velodyne_glim_nav2:v1.0