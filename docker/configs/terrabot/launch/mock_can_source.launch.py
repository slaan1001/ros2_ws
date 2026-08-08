from launch import LaunchDescription
from launch.actions import (
    DeclareLaunchArgument,
    EmitEvent,
    LogInfo,
    RegisterEventHandler,
)
from launch.event_handlers import OnProcessExit
from launch.events import Shutdown
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def generate_launch_description():
    can_interface_argument = DeclareLaunchArgument(
        'can_interface',
        default_value='vcan0',
        description='Virtual CAN interface used by the mock input source',
    )
    can_interface = LaunchConfiguration('can_interface')

    mock_can_source = Node(
        package='terrabot',
        executable='mock_can_source_node',
        name='mock_can_source_node',
        namespace='terrabot/mock',
        parameters=[{'can_interface': can_interface}],
        output='both',
    )

    stop_if_mock_source_exits = RegisterEventHandler(
        OnProcessExit(
            target_action=mock_can_source,
            on_exit=[
                LogInfo(
                    msg='Mock CAN source exited; shutting down mock bring-up.'
                ),
                EmitEvent(
                    event=Shutdown(reason='Required mock CAN source exited')
                ),
            ],
        )
    )

    return LaunchDescription(
        [
            can_interface_argument,
            stop_if_mock_source_exits,
            mock_can_source,
        ]
    )
