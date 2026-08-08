from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, ExecuteProcess
from launch_ros.actions import Node
from launch.substitutions import LaunchConfiguration, PathJoinSubstitution
# from launch_ros.substitutions import FindPackageShare # If needed for default config path

def generate_launch_description():
    twist_mux_config_file_arg = DeclareLaunchArgument(
        "twist_mux_config_file",
        description="Path to the twist_mux configuration YAML file."
    )
    twist_mux_config_path = LaunchConfiguration("twist_mux_config_file")

    zero_speed_sender_proc = ExecuteProcess(
        cmd=['ros2', 'topic', 'pub', '--rate', '1.0', '/cmd_vel_zero', 'geometry_msgs/msg/Twist',
             "{linear: {x: 0.0, y: 0.0, z: 0.0}, angular: {x: 0.0, y: 0.0, z: 0.0}}"],
        name='zero_speed_sender',
        output='log'
    )

    twist_mux_node = Node(
        package='twist_mux',
        executable='twist_mux',
        output='screen',
        remappings={('/cmd_vel_out', '/cmd_vel_mux')}, # Or configure in YAML
        parameters=[twist_mux_config_path],
    )

    twist_stamper_node = Node(
        package="twist_stamper",
        executable="twist_stamper",
        remappings=[("/cmd_vel_in", "/cmd_vel_mux"), ("/cmd_vel_out", "/terrabot/cmd_vel")],
    )

    return LaunchDescription([
        twist_mux_config_file_arg,
        # zero_speed_sender_proc, # Decide if you want this always running
        twist_mux_node,
        twist_stamper_node,
    ])