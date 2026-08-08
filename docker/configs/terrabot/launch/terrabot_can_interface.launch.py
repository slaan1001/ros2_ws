from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription
from launch_ros.actions import Node
from launch.substitutions import LaunchConfiguration, PathJoinSubstitution
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch_ros.substitutions import FindPackageShare

def generate_launch_description():
    can_interface_arg = DeclareLaunchArgument(
        "can_interface",
        default_value="vcan0",
        description="CAN interface name (e.g., vcan0, can0)"
    )

    can_interface = LaunchConfiguration("can_interface")

    can_to_ros_node = Node(
        package="terrabot", # Assuming terrabot package
        executable="can_to_ros_node",
        parameters=[{"can_interface": can_interface}],
        output="both",
    )

    socketcan_launch_path = PathJoinSubstitution(
        [FindPackageShare("ros2_socketcan"), "launch", "socket_can_receiver.launch.py"]
    )

    # socketcan_include = IncludeLaunchDescription(
    #     PythonLaunchDescriptionSource([socketcan_launch_path]),
    #     launch_arguments={
    #         'interface': can_interface,
    #         'interval_sec': '0.001',
    #         'enable_can_fd': 'false',
    #         'enable_frame_loopback': 'false',
    #         'from_can_bus_topic': 'can_topic', # Or make this an arg
    #         'use_bus_time': 'true',
    #     }.items()
    # )

    return LaunchDescription([
        can_interface_arg,
        can_to_ros_node,
        # socketcan_include,
    ])