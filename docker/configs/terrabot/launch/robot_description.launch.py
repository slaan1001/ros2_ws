from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, TimerAction
from launch_ros.actions import Node
from launch.substitutions import Command, FindExecutable, PathJoinSubstitution, LaunchConfiguration
from launch_ros.substitutions import FindPackageShare
from launch_ros.parameter_descriptions import ParameterValue

def generate_launch_description():
    # Declare arguments that can be passed from the XML file
    hardware_interface_arg = DeclareLaunchArgument(
        "hardware_interface",
        default_value="mock",
        description="Which hardware to use for ros2_control (e.g., mock, odrive, gazeebo)",
    )

    odrive_can_interface_arg = DeclareLaunchArgument(
        "odrive_can_interface",
        default_value="vcan0",
        description="CAN interface name (e.g., vcan0, can0)"
    )

    # Get the LaunchConfigurations
    odrive_can_interface = LaunchConfiguration("odrive_can_interface")
    hardware_interface = LaunchConfiguration("hardware_interface")


    # Load the robot description from the xacro file
    terrabot_pkg_share = FindPackageShare('terrabot')
    xacro_file = PathJoinSubstitution([terrabot_pkg_share, "urdf", "terrabot.urdf.xacro"])
    robot_description_raw = ParameterValue(Command(
        [
            PathJoinSubstitution([FindExecutable(name="xacro")]), " ",
            xacro_file, " ",
            "hardware_interface:=", hardware_interface, " ",
            "odrive_can_interface:=", odrive_can_interface, " ",
        ]
    ), value_type=str)

    # Configure the robot_state_publisher node
    robot_state_publisher_node = Node(
        package="robot_state_publisher",
        executable="robot_state_publisher",
        output="both",
        parameters=[{"robot_description": robot_description_raw}],
    )

    delay_robot_state_publisher = TimerAction(
        period=2.0, # Or make this an argument too
        actions=[robot_state_publisher_node]
    )

    return LaunchDescription([
        hardware_interface_arg,
        # terrabot_pkg_share_arg,
        odrive_can_interface_arg,
        # robot_state_publisher_node, # If not using TimerAction
        delay_robot_state_publisher, # If using TimerAction
    ])