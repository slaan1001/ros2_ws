# Place this file in: terrabot/launch/keyboard_twist_mux_launch.py

import os
from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch_ros.actions import Node

def generate_launch_description():
    # --- Configuration ---
    # Set the package name to your robot's package
    pkg_name = 'terrabot' # <--- MODIFIED HERE
    config_file_name = 'twist_mux_keyboard_config.yaml'
    # ---------------------

    # Construct the full path to the YAML configuration file within the terrabot package
    config_path = os.path.join(
        get_package_share_directory(pkg_name), # Finds the terrabot package
        'config',
        config_file_name
    )

    # --- Node Definitions ---

    # 1. Keyboard Teleop Node
    keyboard_teleop_node = Node(
        package='teleop_twist_keyboard',
        executable='teleop_twist_keyboard',
        name='teleop_twist_keyboard',
        output='screen',
        prefix='xterm -e', # Requires xterm: sudo apt install xterm
        remappings=[
            ('/cmd_vel', '/cmd_vel_key') # Remap default output to twist_mux input topic
        ]
    )

    # 2. Twist Mux Node
    # Loads parameters from the config file found in the terrabot package
    twist_mux_node = Node(
        package='twist_mux',
        executable='twist_mux',
        name='twist_mux',
        output='screen',
        parameters=[config_path], # Pass the path to the config file
        # The output remapping is handled by 'out_topic' in the YAML now.
        # No remapping needed here unless overriding the YAML.
    )

    # --- Launch Description ---
    # Combine nodes into a launch description
    return LaunchDescription([
        keyboard_teleop_node,
        twist_mux_node
        # Add other nodes specific to Terrabot here if needed
        # e.g., robot_state_publisher, joint_state_publisher, controllers...
    ])