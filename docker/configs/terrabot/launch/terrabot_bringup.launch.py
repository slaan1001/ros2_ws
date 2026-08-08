import os
import yaml
import ament_index_python.packages
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription, ExecuteProcess, RegisterEventHandler, OpaqueFunction, TimerAction
from launch.conditions import IfCondition, UnlessCondition
from launch.event_handlers import OnProcessExit
from launch.launch_description_sources import AnyLaunchDescriptionSource, PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration, PathJoinSubstitution
from launch_ros.actions import Node, ComposableNodeContainer
from launch_ros.descriptions import ComposableNode
from launch_ros.substitutions import FindPackageShare

def launch_setup(context, *args, **kwargs):
    terrabot_share = FindPackageShare('terrabot')
    nav2_config_share = FindPackageShare('nav2_config')
    vbox_share = FindPackageShare('vbox_can_driver')
    vbox_share_dir = ament_index_python.packages.get_package_share_directory('vbox_can_driver')
    velodyne_driver_share = ament_index_python.packages.get_package_share_directory('velodyne_driver')
    velodyne_pointcloud_share = ament_index_python.packages.get_package_share_directory('velodyne_pointcloud')

    # 1. Velodyne Driver & Transform configs directly from package shares
    driver_params_file = os.path.join(velodyne_driver_share, 'config', 'VLP16-velodyne_driver_node-params.yaml')
    with open(driver_params_file, 'r') as f:
        velodyne_driver_params = yaml.safe_load(f)['velodyne_driver_node']['ros__parameters']

    transform_params_file = os.path.join(velodyne_pointcloud_share, 'config', 'VLP16-velodyne_transform_node-params.yaml')
    with open(transform_params_file, 'r') as f:
        velodyne_transform_params = yaml.safe_load(f)['velodyne_transform_node']['ros__parameters']

    velodyne_transform_params['calibration'] = os.path.join(velodyne_pointcloud_share, 'params', 'VLP16db.yaml')

    # 2. VBox driver params directly from vbox_can_driver package share
    vbox_params_file = os.path.join(vbox_share_dir, 'config', 'params.yaml')
    vbox_dbc_candidates = [
        os.path.join(vbox_share_dir, 'data', 'terrabot2.DBC'),
        os.path.join(vbox_share_dir, 'src', 'terrabot2.DBC'),
        '/opt/ros_ws/src/vbox_3i_driver/data/terrabot2.DBC',
        os.path.expanduser('~/ros2_ws/src/vbox_3i_driver/data/terrabot2.DBC'),
    ]
    vbox_dbc_filepath = next((p for p in vbox_dbc_candidates if os.path.exists(p)), os.path.join(vbox_share_dir, 'data', 'terrabot2.DBC'))

    use_sim_time = LaunchConfiguration('use_sim_time')
    use_composition_raw = LaunchConfiguration('use_composition').perform(context)
    use_composition_bool = use_composition_raw.lower() in ('true', '1', 'yes')
    use_composition_str = 'True' if use_composition_bool else 'False'

    use_intra_process_comms_raw = LaunchConfiguration('use_intra_process_comms').perform(context)
    use_intra_process_comms = use_intra_process_comms_raw.lower() in ('true', '1', 'yes')
    use_intra_process_comms_str = 'True' if use_intra_process_comms else 'False'

    # 3. GLIM config path resolution (checks custom argument, docker configs, glim share, or glim_localization share)
    raw_config_path = LaunchConfiguration('config_path').perform(context)
    expanded_config_path = os.path.abspath(os.path.expanduser(raw_config_path))

    candidates = [
        expanded_config_path,
        '/opt/ros_ws/docker/configs/glim/config',
    ]

    try:
        glim_share = ament_index_python.packages.get_package_share_directory('glim')
        candidates.append(os.path.join(glim_share, 'config'))
    except Exception:
        pass

    try:
        glim_ros_share = ament_index_python.packages.get_package_share_directory('glim_ros')
        candidates.append(os.path.join(glim_ros_share, 'config'))
    except Exception:
        pass

    try:
        glim_loc_share = ament_index_python.packages.get_package_share_directory('glim_localization')
        candidates.append(os.path.join(glim_loc_share, 'config'))
    except Exception:
        pass

    final_glim_config_path = ""
    for cand in candidates:
        if cand and os.path.exists(os.path.join(cand, 'config.json')):
            final_glim_config_path = cand
            break

    if not final_glim_config_path:
        final_glim_config_path = expanded_config_path

    robot_description_launch = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            PathJoinSubstitution([terrabot_share, 'launch', 'robot_description.launch.py'])
        )
    )

    vbox_launch = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            PathJoinSubstitution([vbox_share, 'launch', 'vbox_driver.launch.py'])
        ),
        condition=UnlessCondition(use_composition_str),
        launch_arguments={
            'use_composition': use_composition_str,
            'use_intra_process_comms': use_intra_process_comms_str,
            'launch_container': 'False'
        }.items()
    )

    velodyne_launch = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            PathJoinSubstitution([FindPackageShare('velodyne_pointcloud'), 'launch', 'velodyne_vlp16_intraprocess_launch.py'])
        ),
        condition=UnlessCondition(use_composition_str),
        launch_arguments={
            'use_composition': use_composition_str,
            'use_intra_process_comms': use_intra_process_comms_str,
            'launch_container': 'False'
        }.items()
    )

    foxglove_bridge_node = Node(
        package='foxglove_bridge',
        executable='foxglove_bridge',
        name='foxglove_bridge',
        output='screen',
        parameters=[{
            'use_sim_time': use_sim_time,
            'num_threads': 2,
            'send_buffer_limit': 10000000,
            'use_zstd': True,
        }]
    )

    terrabot_container = ComposableNodeContainer(
        condition=IfCondition(use_composition_str),
        name='terrabot_container',
        namespace='',
        package='rclcpp_components',
        executable='component_container_isolated',
        composable_node_descriptions=[
            ComposableNode(
                package='glim_ros',
                plugin='glim::GlimROS',
                name='glim_rosnode',
                parameters=[{'config_path': final_glim_config_path},
                            {'use_sim_time': use_sim_time}],
                extra_arguments=[{'use_intra_process_comms': use_intra_process_comms}]
            ),
            # ComposableNode(
            #     package='velodyne_pointcloud',
            #     plugin='velodyne_pointcloud::Transform',
            #     name='velodyne_transform_node',
            #     parameters=[velodyne_transform_params],
            #     extra_arguments=[{'use_intra_process_comms': use_intra_process_comms}]
            # ),
            # ComposableNode(
            #     package='velodyne_driver',
            #     plugin='velodyne_driver::VelodyneDriver',
            #     name='velodyne_driver_node',
            #     parameters=[velodyne_driver_params],
            #     extra_arguments=[{'use_intra_process_comms': use_intra_process_comms}]
            # ),
            # ComposableNode(
            #     package='vbox_can_driver',
            #     plugin='vbox_can_driver::VBoxCanDriver',
            #     name='vbox_node',
            #     parameters=[
            #         vbox_params_file,
            #         {'dbc_filepath': vbox_dbc_filepath}
            #     ],
            #     extra_arguments=[{'use_intra_process_comms': use_intra_process_comms}]
            # )
        ],
        output='screen'
    )

    glim_node = Node(
        condition=UnlessCondition(use_composition_str),
        package='glim_ros',
        executable='glim_rosnode',
        name='glim_rosnode',
        output='screen',
        parameters=[{'config_path': final_glim_config_path},
                    {'use_sim_time': use_sim_time}]
    )

    # 3. Wait Process for 'map' Transform
    wait_script = """
import rclpy, time, tf2_ros
rclpy.init()
node = rclpy.create_node('map_tf_waiter')
buf = tf2_ros.Buffer()
lis = tf2_ros.TransformListener(buf, node)
node.get_logger().info('Waiting for map transform from GLIM...')
start = time.time()
while rclpy.ok():
    rclpy.spin_once(node, timeout_sec=0.1)
    if buf.can_transform('map', 'odom', rclpy.time.Time()) or buf.can_transform('map', 'base_footprint', rclpy.time.Time()) or buf.can_transform('map', 'base_link', rclpy.time.Time()):
        node.get_logger().info('Map transform detected! Launching Nav2 navigation...')
        break
    if time.time() - start > 120.0:
        node.get_logger().error('Timeout waiting for map transform.')
        break
node.destroy_node()
rclpy.shutdown()
"""

    wait_for_map_tf = ExecuteProcess(
        cmd=['python3', '-c', wait_script],
        output='screen'
    )

    # 4. Nav2 Navigation Launch (Triggered after TF ready)
    navigation_launch = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            PathJoinSubstitution([nav2_config_share, 'launch', 'navigation.launch.py'])
        ),
        launch_arguments={
            'use_sim_time': use_sim_time,
            'use_composition': use_composition_str,
            'use_intra_process_comms': use_intra_process_comms_str,
            'launch_container': 'True',
            'container_name': 'nav2_container'
        }.items()
    )

    navigation_event_handler = RegisterEventHandler(
        OnProcessExit(
            target_action=wait_for_map_tf,
            on_exit=[navigation_launch]
        )
    )

    return [
        robot_description_launch,
        # vbox_launch,
        # velodyne_launch,
        terrabot_container,
        glim_node,
        wait_for_map_tf,
        foxglove_bridge_node,
        navigation_event_handler
    ]

def generate_launch_description():
    declare_use_sim_time = DeclareLaunchArgument(
        'use_sim_time',
        default_value='True',
        description='Use simulation (bag/Gazebo) clock if true'
    )

    declare_use_composition = DeclareLaunchArgument(
        'use_composition',
        default_value='True',
        description='Whether to use composed bringup (single container)'
    )

    declare_use_intra_process_comms = DeclareLaunchArgument(
        'use_intra_process_comms',
        default_value='True',
        description='Whether to use intra-process communication'
    )

    default_config = os.path.expanduser('~/glim_config/config')

    declare_config_path = DeclareLaunchArgument(
        'config_path',
        default_value=default_config,
        description='Path to GLIM configuration directory'
    )

    ld = LaunchDescription()
    ld.add_action(declare_use_sim_time)
    ld.add_action(declare_use_composition)
    ld.add_action(declare_use_intra_process_comms)
    ld.add_action(declare_config_path)
    ld.add_action(OpaqueFunction(function=launch_setup))
    return ld
