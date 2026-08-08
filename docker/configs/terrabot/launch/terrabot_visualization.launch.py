from launch import LaunchDescription
from launch.actions import IncludeLaunchDescription
from launch.launch_description_sources import AnyLaunchDescriptionSource
from launch.substitutions import PathJoinSubstitution
from launch_ros.substitutions import FindPackageShare

def generate_launch_description():
    foxglove_bridge_launch_path = PathJoinSubstitution(
        [FindPackageShare("foxglove_bridge"), "launch", "foxglove_bridge_launch.xml"]
    )
    foxglove_bridge_include = IncludeLaunchDescription(
        AnyLaunchDescriptionSource([foxglove_bridge_launch_path])
    )

    return LaunchDescription([
        foxglove_bridge_include,
    ])