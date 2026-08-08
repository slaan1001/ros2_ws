from launch import LaunchDescription
from launch.launch_description_sources import AnyLaunchDescriptionSource, PythonLaunchDescriptionSource
from launch.actions import IncludeLaunchDescription, DeclareLaunchArgument, RegisterEventHandler, ExecuteProcess, TimerAction
from launch_ros.actions import Node
from launch.substitutions import Command, FindExecutable, PathJoinSubstitution, LaunchConfiguration
from launch_ros.substitutions import FindPackageShare
from launch_ros.parameter_descriptions import ParameterValue
from launch.event_handlers import OnProcessExit, OnProcessStart

def generate_launch_description():
    # Declare launch argument for using mock hardware
    mock_hw_arg = DeclareLaunchArgument(
        "use_mock_hardware",
        default_value="true",
        description="Start robot with mock hardware mirroring command to its states.",
    )
    use_mock_hardware = LaunchConfiguration("use_mock_hardware")

    # Find the package share directory for terrabot
    terrabot_pkg_share = FindPackageShare("terrabot")

    # Load the robot description from the xacro file
    xacro_file = PathJoinSubstitution([terrabot_pkg_share, "urdf", "terrabot.urdf.xacro"])
    robot_description_raw = ParameterValue(Command(
        [
            PathJoinSubstitution([FindExecutable(name="xacro")]), " ",
            xacro_file, " ",
            "use_mock_hardware:=", use_mock_hardware,
        ]
    ), value_type=str)

    # Configure the robot_state_publisher node to publish robot state
    robot_state_publisher = Node(
        package="robot_state_publisher",
        executable="robot_state_publisher",
        output="both",
        parameters=[{"robot_description": robot_description_raw}],
        # arguments=['--ros-args', '--log-level', 'debug'],
    )

    # Include the foxglove bridge launch file to visualize the robot
    foxglove_bridge_launch_path = PathJoinSubstitution(
        [FindPackageShare("foxglove_bridge"), "launch", "foxglove_bridge_launch.xml"]
    )
    foxglove_bridge = IncludeLaunchDescription(AnyLaunchDescriptionSource([foxglove_bridge_launch_path]))

    # Load the ros2_control configuration file
    ros2_control_config = PathJoinSubstitution([terrabot_pkg_share, "config", "terrabot_forwarding_controllers.yaml"])

    # Configure the controller_manager node to manage controllers
    can_to_ros_node = Node(
        package="terrabot",
        executable="can_to_ros_node",
        parameters=[{"can_interface": "vcan0"}],
        output="both",
        # arguments=['--ros-args', '--log-level', 'debug'],
    )

    controller_activator_node = Node(
        package="terrabot",
        executable="ros_activation_node",
        # parameters=[ ],
        output="both",
        # arguments=['--ros-args', '--log-level', 'debug'],
    )

    # Configure the controller_manager node to manage controllers
    controller_manager = Node(
        package="controller_manager",
        executable="ros2_control_node",
        parameters=[ ros2_control_config],
        output="both",
        # arguments=['--ros-args', '--log-level', 'debug'],
    )

    # Spawn the joint_state_broadcaster controller
    joint_state_broadcaster_spawner = Node(
        package="controller_manager",
        executable="spawner",
        arguments=["joint_state_broadcaster", "--controller-manager", "/controller_manager"],
        output="both",
    )

    # Spawn the terrabot controller
    robot_controller_spawner = Node(
        package="controller_manager",
        executable="spawner",
        arguments=["terrabot", "--controller-manager", "/controller_manager", "--inactive"],
        output="both",
         # arguments=['--ros-args', '--log-level', 'debug'],
    )

    delay_robot_state_publisher = TimerAction(
    period=2.0, # Wait 3 seconds, adjust as needed
    actions=[robot_state_publisher]
)


    
    delay_robot_controller_spawn =RegisterEventHandler(
            event_handler=OnProcessExit(
                target_action=joint_state_broadcaster_spawner,
                on_exit=[robot_controller_spawner],
            )
        )
    
    delay_controller_activator = RegisterEventHandler(
                event_handler=OnProcessExit(
                target_action=robot_controller_spawner,
                on_exit=[controller_activator_node],
            )
        )

        # --- Define the process to execute ---
    zero_speed_sender = ExecuteProcess(
        cmd=['ros2', 'topic', 'pub', '--rate', '1.0', '/cmd_vel_zero', 'geometry_msgs/msg/Twist',
            "{linear: {x: 0.0, y: 0.0, z: 0.0}, angular: {x: 0.0, y: 0.0, z: 0.0}}"
        ],
        name='zero_speed_sender', # Optional name for the process in logs
        output='log' # Show output in the terminal where ros2 launch was run
    )
 
    # Construct the full path to the YAML configuration file within the terrabot package
    twist_mux_config_path =  PathJoinSubstitution([terrabot_pkg_share,  'config', "twist_mux.yaml"])

        # Loads parameters from the config file found in the terrabot package
    twist_mux_node = Node(
        package='twist_mux',
        executable='twist_mux',
        output='screen',
        remappings={('/cmd_vel_out', '/cmd_vel_mux')},
        parameters=[twist_mux_config_path], # Pass the path to the config file
        # The output remapping is handled by 'out_topic' in the YAML now.
        # No remapping needed here unless overriding the YAML.
    )

    # Configure the twist_stamper node for remapping cmd_vel topics
    twist_stamper = Node(
        package="twist_stamper",
        executable="twist_stamper",
        remappings=[("/cmd_vel_in", "/cmd_vel_mux"), ("/cmd_vel_out", "/terrabot/cmd_vel")],
    )

    socketcan_launch_path = PathJoinSubstitution(
        [FindPackageShare("ros2_socketcan"), "launch", "socket_can_receiver.launch.py"]
    )
    socketcan = IncludeLaunchDescription(PythonLaunchDescriptionSource([socketcan_launch_path]),launch_arguments={
            'interface': 'vcan0', 
            'interval_sec': '0.001', # Replace with your hardcoded value (as a string)
            'enable_can_fd': 'false', # Replace with your hardcoded value (e.g., 'true' or 'false' as a string)
            'enable_frame_loopback': 'false', # Replace with your hardcoded value (e.g., 'true' or 'false' as a string)
            'from_can_bus_topic': 'can_topic', # Replace with your hardcoded value
            'use_bus_time': 'true', # Replace with your hardcoded value (e.g., 'true' or 'false' as a string)
        }.items() # .items() is necessary to pass the dictionary as a list of tuples
    )

    # Return the launch description with all nodes and arguments
    return LaunchDescription(
        [
            # socketcan,
            mock_hw_arg,
            robot_state_publisher,
            # robot_controller_spawner,

            controller_manager,
            joint_state_broadcaster_spawner,
            # delay_joint_state_spawn,
            delay_robot_controller_spawn,
            
            can_to_ros_node,
            delay_controller_activator,
            # zero_speed_sender,
            # twist_stamper,
            # twist_mux_node,

            foxglove_bridge,

        ]
    )