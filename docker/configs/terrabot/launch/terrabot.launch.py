from launch import LaunchDescription
from launch.launch_description_sources import AnyLaunchDescriptionSource, PythonLaunchDescriptionSource
from launch.actions import IncludeLaunchDescription, DeclareLaunchArgument, RegisterEventHandler, ExecuteProcess
from launch_ros.actions import Node
from launch.substitutions import Command, FindExecutable, PathJoinSubstitution, LaunchConfiguration
from launch_ros.substitutions import FindPackageShare
from launch_ros.parameter_descriptions import ParameterValue
from launch.event_handlers import OnProcessExit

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
    )

    # Include the foxglove bridge launch file to visualize the robot
    foxglove_bridge_launch_path = PathJoinSubstitution(
        [FindPackageShare("foxglove_bridge"), "launch", "foxglove_bridge_launch.xml"]
    )
    foxglove_bridge = IncludeLaunchDescription(AnyLaunchDescriptionSource([foxglove_bridge_launch_path]))

    # Load the ros2_control configuration file
    ros2_control_config = PathJoinSubstitution([terrabot_pkg_share, "config", "terrabot_controllers.yaml"])

    # Configure the controller_manager node to manage controllers
    controller_manager = Node(
        package="controller_manager",
        executable="ros2_control_node",
        parameters=[{"robot_description": robot_description_raw}, ros2_control_config],
        output="both",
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
        arguments=["terrabot", "--controller-manager", "/controller_manager"],
        output="both",
    )


    default_world = PathJoinSubstitution( [terrabot_pkg_share, 'worlds', 'empty.world'])

    world = LaunchConfiguration('world')

    world_arg = DeclareLaunchArgument(
        'world',
        default_value=default_world,
        description='World to load'
        )

    # Include the Gazebo launch file, provided by the ros_gz_sim package
    gazebo = IncludeLaunchDescription(
                PythonLaunchDescriptionSource(
                    PathJoinSubstitution([FindPackageShare('ros_gz_sim'), 'launch', 'gz_sim.launch.py'])),
                    launch_arguments={'gz_args': ['-r -v4 -s ', world], 'on_exit_shutdown': 'true'}.items()
             )

    # Run the spawner node from the ros_gz_sim package. The entity name doesn't really matter if you only have a single robot.
    gz_spawn_entity = Node(package='ros_gz_sim', 
                        executable='create',
                        arguments=['-topic', 'robot_description',
                                   '-name', 'terrabot',
                                   '-z', '0.1'],
                        output='screen')  
    
    bridge_params = PathJoinSubstitution([terrabot_pkg_share, 'config', 'gz_bridge.yaml'])
 
    ros_gz_bridge = Node(
        package="ros_gz_bridge",
        executable="parameter_bridge",
        parameters=[{
            'config_file': bridge_params  # Pass the substitution directly here
        }],
    )

    ros_gz_image = Node(
        package="ros_gz_image",
        executable="image_bridge",
        arguments=["/camera/left_image_raw", "/camera/right_image_raw"]
    )

    delay_joint_state_spawn = RegisterEventHandler(
                event_handler=OnProcessExit(
                target_action=gz_spawn_entity,
                on_exit=[joint_state_broadcaster_spawner],
            )
        )
    delay_robot_controller_spawn =RegisterEventHandler(
            event_handler=OnProcessExit(
                target_action=joint_state_broadcaster_spawner,
                on_exit=[robot_controller_spawner],
            )
        )
    
    robot_localisation = IncludeLaunchDescription(PythonLaunchDescriptionSource([PathJoinSubstitution([terrabot_pkg_share, 'launch', 'localization.launch.py'])]))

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

    

    # Return the launch description with all nodes and arguments
    return LaunchDescription(
        [
            mock_hw_arg,
            robot_state_publisher,
            twist_stamper,
            zero_speed_sender,
            twist_mux_node,
            robot_localisation,
            # controller_manager,
            # joint_state_broadcaster_spawner,
            # robot_controller_spawner,
            
            foxglove_bridge,
            world_arg,
            gazebo,
            gz_spawn_entity,
            delay_joint_state_spawn,
            delay_robot_controller_spawn,
            ros_gz_bridge,
            ros_gz_image,
        ]
    )