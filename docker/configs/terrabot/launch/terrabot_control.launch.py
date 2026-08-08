from launch import LaunchDescription
from launch.actions import (
    DeclareLaunchArgument,
    EmitEvent,
    LogInfo,
    RegisterEventHandler,
)
from launch.events import Shutdown
from launch_ros.actions import Node
from launch.substitutions import LaunchConfiguration
from launch.event_handlers import OnProcessExit


def start_after_success(next_action, process_name):
    def on_exit(event, _context):
        if event.returncode == 0:
            return [next_action]

        reason = f"{process_name} exited with code {event.returncode}"
        return [
            LogInfo(msg=f'ERROR: {reason}'),
            EmitEvent(event=Shutdown(reason=reason)),
        ]

    return on_exit


def generate_launch_description():
    control_config_file_arg = DeclareLaunchArgument(
        "control_config_file",
        description="Path to the ros2_control configuration YAML file."
    )
    ros2_control_config = LaunchConfiguration("control_config_file")

    controller_manager_node = Node(
        package="controller_manager",
        executable="ros2_control_node",
        parameters=[ros2_control_config],
        output="both",
    )

    joint_state_broadcaster_spawner_node = Node(
        package="controller_manager",
        executable="spawner",
        arguments=["joint_state_broadcaster", "--controller-manager", "/controller_manager"],
        output="both",
    )

    robot_controller_spawner_node = Node(
        package="controller_manager",
        executable="spawner",
        arguments=["terrabot", "--controller-manager", "/controller_manager", "--inactive"],
        output="both",
    )

    controller_activator_node = Node(
        package="terrabot", # Assuming terrabot package
        executable="ros_activation_node",
        output="both",
    )

    delay_robot_controller_spawn_handler = RegisterEventHandler(
        event_handler=OnProcessExit(
            target_action=joint_state_broadcaster_spawner_node,
            on_exit=start_after_success(
                robot_controller_spawner_node,
                "joint_state_broadcaster spawner",
            ),
        )
    )

    delay_controller_activator_handler = RegisterEventHandler(
        event_handler=OnProcessExit(
            target_action=robot_controller_spawner_node,
            on_exit=start_after_success(
                controller_activator_node,
                "terrabot controller spawner",
            ),
        )
    )

    return LaunchDescription([
        control_config_file_arg,
        controller_manager_node,
        joint_state_broadcaster_spawner_node,
        delay_robot_controller_spawn_handler,
        delay_controller_activator_handler,
    ])
