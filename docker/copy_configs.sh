#!/usr/bin/env bash
set -e

# Script to copy configs.
# - If run on HOST: Auto-detects running container, performs 'docker cp' from host configs to container, then runs copy_configs.sh inside container.
# - If run inside CONTAINER: Syncs /opt/ros_ws/docker/configs to workspace src and global ROS install paths.

# Check if running on HOST (outside Docker container)
if [ ! -f /.dockerenv ] && [ ! -f /run/.containerenv ] && [ ! -d "/opt/ros_ws/src" ]; then
    echo "==> [HOST MODE] Detecting container and syncing host configs..."

    # Determine host script & configs directory
    SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
    HOST_CONFIGS_DIR="$SCRIPT_DIR/configs"

    if [ ! -d "$HOST_CONFIGS_DIR" ]; then
        if [ -d "$SCRIPT_DIR/docker/configs" ]; then
            HOST_CONFIGS_DIR="$SCRIPT_DIR/docker/configs"
        else
            echo "Error: Host configs directory '$HOST_CONFIGS_DIR' not found."
            exit 1
        fi
    fi

    # Target container ID/Name from $1 argument or auto-detect
    CONTAINER_ID="${1:-}"

    if [ -z "$CONTAINER_ID" ]; then
        CONTAINER_ID=$(docker ps -q --filter "ancestor=vbox_velodyne_glim_nav2:v1.0" 2>/dev/null | head -n 1)
        if [ -z "$CONTAINER_ID" ]; then
            CONTAINER_ID=$(sudo docker ps -q --filter "ancestor=vbox_velodyne_glim_nav2:v1.0" 2>/dev/null | head -n 1)
        fi
        if [ -z "$CONTAINER_ID" ]; then
            CONTAINER_ID=$(docker ps -q 2>/dev/null | head -n 1)
        fi
        if [ -z "$CONTAINER_ID" ]; then
            CONTAINER_ID=$(sudo docker ps -q 2>/dev/null | head -n 1)
        fi
    fi

    if [ -z "$CONTAINER_ID" ]; then
        echo "Error: No active Docker container found."
        echo "Usage: $0 [container_id_or_name]"
        exit 1
    fi

    echo "==> Target container: $CONTAINER_ID"
    echo "==> Copying host configs from $HOST_CONFIGS_DIR to container..."
    docker cp "$HOST_CONFIGS_DIR/." "$CONTAINER_ID:/opt/ros_ws/docker/configs/" 2>/dev/null || \
    sudo docker cp "$HOST_CONFIGS_DIR/." "$CONTAINER_ID:/opt/ros_ws/docker/configs/"

    echo "==> Executing copy_configs.sh inside container..."
    docker exec "$CONTAINER_ID" /usr/local/bin/copy_configs.sh 2>/dev/null || \
    sudo docker exec "$CONTAINER_ID" /usr/local/bin/copy_configs.sh

    echo "==> Host to container config update complete!"
    exit 0
fi

# ==========================================
# [CONTAINER MODE Execution]
# ==========================================
DOCKER_CONFIGS_DIR="${DOCKER_CONFIGS_DIR:-/opt/ros_ws/docker/configs}"
TARGET_WS_DIR="${2:-/opt/ros_ws/src}"
INSTALL_WS_DIR="${INSTALL_WS_DIR:-/opt/ros_ws/install}"
ROS_DISTRO_DIR="/opt/ros/${ROS_DISTRO:-jazzy}"

# 1. Determine config source directory inside container
GIVEN_SRC="${1:-}"

if [ -n "$GIVEN_SRC" ] && [ -d "$GIVEN_SRC" ]; then
    SRC_DIR="$GIVEN_SRC"
elif [ -d "/configs" ]; then
    SRC_DIR="/configs"
elif [ -d "$HOME/ros2_ws/docker/configs" ]; then
    SRC_DIR="$HOME/ros2_ws/docker/configs"
elif [ -d "$DOCKER_CONFIGS_DIR" ]; then
    SRC_DIR="$DOCKER_CONFIGS_DIR"
else
    echo "Error: No config source directory found."
    exit 1
fi

mkdir -p "$DOCKER_CONFIGS_DIR"

# 2. Copy source configs into /opt/ros_ws/docker/configs first if source is external
if [ "$(realpath "$SRC_DIR" 2>/dev/null)" != "$(realpath "$DOCKER_CONFIGS_DIR" 2>/dev/null)" ]; then
    echo "==> Copying external configs from $SRC_DIR to $DOCKER_CONFIGS_DIR..."
    shopt -s nullglob
    FILES=("$SRC_DIR"/*)
    if [ ${#FILES[@]} -gt 0 ]; then
        cp -r "${FILES[@]}" "$DOCKER_CONFIGS_DIR"/
    fi
fi

# 3. Sync configs to workspace src and ROS global install paths
echo "==> Syncing configs from $DOCKER_CONFIGS_DIR..."
mkdir -p "$TARGET_WS_DIR"

shopt -s nullglob
for item in "$DOCKER_CONFIGS_DIR"/*; do
    [ -e "$item" ] || continue
    pkg_name=$(basename "$item")

    if [ "$pkg_name" = "glim" ]; then
        GLIM_GLOBAL_CONFIG_DIR="$ROS_DISTRO_DIR/share/glim/config"
        GLIM_ROS_GLOBAL_CONFIG_DIR="$ROS_DISTRO_DIR/share/glim_ros/config"

        if [ -d "$ROS_DISTRO_DIR/share/glim" ]; then
            mkdir -p "$GLIM_GLOBAL_CONFIG_DIR"
            echo "==> Copying glim config to global ROS install: $GLIM_GLOBAL_CONFIG_DIR"
            if [ -d "$item/config" ]; then
                cp -r "$item/config"/* "$GLIM_GLOBAL_CONFIG_DIR"/
            else
                cp -r "$item"/* "$GLIM_GLOBAL_CONFIG_DIR"/
            fi
        fi

        if [ -d "$ROS_DISTRO_DIR/share/glim_ros" ]; then
            mkdir -p "$GLIM_ROS_GLOBAL_CONFIG_DIR"
            echo "==> Copying glim config to global ROS install: $GLIM_ROS_GLOBAL_CONFIG_DIR"
            if [ -d "$item/config" ]; then
                cp -r "$item/config"/* "$GLIM_ROS_GLOBAL_CONFIG_DIR"/
            else
                cp -r "$item"/* "$GLIM_ROS_GLOBAL_CONFIG_DIR"/
            fi
        fi
    else
        echo "==> Copying $pkg_name config to workspace src: $TARGET_WS_DIR/$pkg_name"
        mkdir -p "$TARGET_WS_DIR/$pkg_name"
        cp -r "$item"/* "$TARGET_WS_DIR/$pkg_name"/

        actual_pkg_name="$pkg_name"
        if [ "$pkg_name" = "vbox_3i_driver" ]; then
            actual_pkg_name="vbox_can_driver"
        fi

        PKG_INSTALL_SHARE="$INSTALL_WS_DIR/$actual_pkg_name/share/$actual_pkg_name"
        if [ -d "$PKG_INSTALL_SHARE" ]; then
            echo "==> Copying $pkg_name config to install share: $PKG_INSTALL_SHARE"
            cp -r "$item"/* "$PKG_INSTALL_SHARE"/
        fi
    fi
done

echo "==> Configs successfully updated."
