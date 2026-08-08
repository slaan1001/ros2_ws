import os
from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import IncludeLaunchDescription, DeclareLaunchArgument, RegisterEventHandler
from launch.launch_description_sources import AnyLaunchDescriptionSource
from launch_ros.actions import Node
import xacro # Library to process XACRO files
from launch.event_handlers import OnProcessExit # Needed for sequenced startup
from launch.substitutions import Command, FindExecutable, PathJoinSubstitution, LaunchConfiguration
from launch_ros.substitutions import FindPackageShare

# Best Practice: Standard entry point for ROS 2 launch files.
# It should return a LaunchDescription object containing all actions to be performed.
def generate_launch_description():

    # --- Robot Description Setup ---

    # Define the package name where the robot description (URDF/XACRO) is located.
    # Reminder: If this launch file might be reused for different robots or configurations,
    # consider using LaunchArguments to make the package name and file path configurable
    # from the command line or other launch files.
    pkg_name = 'terrabot'
    # Define the relative path to the XACRO file within the package.
    file_subpath = 'urdf/terrabot.urdf.xacro'

    # Process the XACRO file to generate the URDF XML string.
    # Process:
    # 1. Get the absolute path to the package's shared directory.
    # 2. Join the package path and the relative file path to get the full XACRO file path.
    # 3. Use the `xacro` library to parse the file and convert it to an XML string.
    #    This resolves includes, properties, and macros within the XACRO file.
    xacro_file = os.path.join(get_package_share_directory(pkg_name),file_subpath)
    # Best Practice: The 'robot_description' parameter is the standard way to provide
    # the robot's URDF model to various ROS nodes (like robot_state_publisher and controller_manager).
    robot_description_raw = xacro.process_file(xacro_file).toxml()

    # --- Core Robot Nodes ---

    # Configure the Robot State Publisher node.
    # Process: This node subscribes to joint states (typically from /joint_states) and uses
    # the URDF (provided via 'robot_description') to calculate and publish the TF transforms
    # between robot links. Essential for visualization and many navigation/manipulation tasks.
    # Reminder: Ensure that a source for /joint_states (like joint_state_broadcaster) is active.
    robot_state_publisher = Node(
        package='robot_state_publisher',
        executable='robot_state_publisher',
        # output='screen' or 'log' are also options. 'both' is useful for debugging.
        output='both',
        # Pass the processed URDF string as a parameter to the node.
        parameters=[{'robot_description': robot_description_raw}],
        # Reminder: Add other parameters specific to robot_state_publisher if needed,
        # e.g., 'use_sim_time' if running in simulation.
    )

    # --- Visualization ---

    # Include the Foxglove Bridge launch file.
    # Process: This action finds the 'foxglove_bridge' package and includes its specific launch file.
    # Foxglove Bridge provides a websocket server to stream ROS 2 data to Foxglove Studio for visualization.
    # Reminder: This creates a dependency on the 'foxglove_bridge' package being installed.
    # This is primarily for debugging/visualization and could be made optional (e.g., using a LaunchArgument).
    foxglove_bridge_dir = get_package_share_directory('foxglove_bridge')
    foxglove_bridge_launch_path = os.path.join(foxglove_bridge_dir, 'launch', 'foxglove_bridge_launch.xml')
    foxglove_bridge = IncludeLaunchDescription(
        # Use AnyLaunchDescriptionSource to handle different launch file formats (Python, XML, YAML).
        AnyLaunchDescriptionSource([foxglove_bridge_launch_path])
    )

    # --- Utility Nodes ---

    # Configure the Twist Stamper node.
    # Process: This node takes Twist messages from '/cmd_vel_in' (remapped from /cmd_vel),
    # adds a timestamp to create TwistStamped messages, and publishes them to '/cmd_vel_out'
    # (remapped to /terrabot/cmd_vel).
    # Reason: Often used when the velocity command source (e.g., teleop node) publishes
    # geometry_msgs/Twist, but the robot controller (like ros2_control diff_drive_controller)
    # requires geometry_msgs/TwistStamped.
    # Reminder: Verify if the target controller ('terrabot') actually needs TwistStamped.
    # If it accepts Twist, this node might be unnecessary complexity.
    twist_stamper = Node(
        package='twist_stamper',
        executable='twist_stamper',
        # Remap input and output topics.
        remappings=[('/cmd_vel_in','/cmd_vel'), # Listen to the standard /cmd_vel topic
                    ('/cmd_vel_out','/terrabot/cmd_vel')] # Publish to the controller's expected topic
      )

    # --- ROS2 Control Setup ---

    # Define the path to the ros2_control configuration file.
    # Process: This YAML file contains parameters for the controller_manager and defines
    # the controllers to be loaded (e.g., joint_state_broadcaster, diff_drive_controller),
    # specifying their types, associated joints, and other settings.
    robot_controllers_dir = get_package_share_directory(pkg_name)
    robot_controllers = os.path.join(robot_controllers_dir, 'config', "terrabot_controllers.yaml")
    # Reminder: Ensure 'terrabot_controllers.yaml' exists in the 'config' directory of 'terrabot'
    # and is correctly configured for your robot's hardware interface and controllers.

    # Configure the Controller Manager node.
    # Process: This is the core node of ros2_control. It loads the hardware interface plugin
    # (specified within the <ros2_control> tags in the URDF/XACRO) and manages the lifecycle
    # of controllers defined in the parameters file.
    controller_manager = Node(
        package="controller_manager",
        executable="ros2_control_node", # The executable for the controller manager
        # Pass both the robot description (which contains hardware interface info)
        # and the controller configuration YAML.
        parameters=[
            {"robot_description": robot_description_raw},
            robot_controllers
        ],
        output="both", # Show output in console and log file.
        # Reminder: Uncomment the following line for verbose debugging output from ros2_control
        # arguments=['--ros-args', '--log-level', 'debug']
    )

    # Configure the Spawner for the Joint State Broadcaster.
    # Process: Uses the 'spawner' executable (provided by controller_manager) to load and start
    # the controller named 'joint_state_broadcaster'. This controller reads the state
    # from the hardware interfaces (defined in URDF and handled by the hardware interface plugin)
    # and publishes them to the /joint_states topic.
    # Reason: /joint_states is crucial for robot_state_publisher and other components.
    # Best Practice: This is a standard and essential component of most ros2_control setups.
    joint_state_broadcaster_spawner = Node(
        package="controller_manager",
        executable="spawner",
        # Arguments: controller name, controller manager service name
        arguments=["joint_state_broadcaster", "--controller-manager", "/controller_manager"],
        output="both",
    )

    # Configure the Spawner for the main robot controller.
    # Process: Uses the 'spawner' executable to load and start the controller named 'terrabot'
    # (this name must match a controller defined in 'terrabot_controllers.yaml').
    # Reason: This is typically the main motion controller (e.g., differential drive, arm trajectory controller)
    # that receives commands (e.g., /terrabot/cmd_vel) and sends them to the hardware interface.
    robot_controller_spawner = Node(
        package="controller_manager",
        executable="spawner",
        # Arguments: controller name, controller manager service name
        arguments=["terrabot", "--controller-manager", "/controller_manager"],
        output="both",
    )

    # --- Startup Sequencing ---

    # Delay the start of the main robot controller until the joint_state_broadcaster has successfully started.
    # Process: Uses a RegisterEventHandler with OnProcessExit. It waits for the process associated
    # with `joint_state_broadcaster_spawner` to exit (which happens after it successfully spawns the controller).
    # Once that event occurs, it executes the list of actions provided in `on_exit` (in this case, starting the `robot_controller_spawner`).
    # Reason: Critical for ros2_control stability. The main controller (`terrabot`) often depends on the state interfaces
    # being claimed and published by the `joint_state_broadcaster`. Starting the main controller too early can lead to errors
    # or failures as the required interfaces might not be ready.
    # Best Practice: This event handler approach is the standard method for ensuring correct controller startup order in ros2_control.
    delay_robot_controller_spawner_after_joint_state_broadcaster_spawner = RegisterEventHandler(
        event_handler=OnProcessExit(
            target_action=joint_state_broadcaster_spawner, # Trigger action
            on_exit=[robot_controller_spawner], # Action(s) to run upon trigger exit
        )
    )

    # --- Launch Description Assembly ---

    # Create the LaunchDescription object and add all defined actions.
    # Reminder: The order of actions in this list generally doesn't dictate startup order,
    # *except* when explicitly managed by event handlers like the one above.
    # Grouping related nodes can improve readability.
    return LaunchDescription([
        # Utility Nodes
        twist_stamper,

        # Core ros2_control nodes (controller_manager starts first)
        controller_manager,
        # Start joint_state_broadcaster immediately after controller_manager is ready
        joint_state_broadcaster_spawner,
        # Use the event handler to delay the main controller start
        delay_robot_controller_spawner_after_joint_state_broadcaster_spawner,

        # Core robot state publishing (depends on joint_state_broadcaster)
        robot_state_publisher,

        # Optional visualization tool
        foxglove_bridge,

        # Potential additions/reminders for the future:
        # - Add LaunchArguments for configurability (robot model, controller file, use_sim_time, etc.)
        # - Add arguments for RViz2 launch for standard ROS visualization.
        # - Consider adding Gazebo launch integration if simulation is needed.
        # - Add teleoperation node launch (e.g., teleop_twist_keyboard).
    ])