# Kautham ROS 2 runtime (Milestone 5A.3)

The [UPC Kautham TAMP tutorial](https://sir.upc.edu/projects/kautham_tutorials/exercises/tamp/tamp.html) points to `task_and_motion_planning2`; the [ROS interface tutorial](https://sir.upc.edu/projects/kautham_tutorials/intermediate/ros_interface/ros_interface.html) describes the service node. The requested Robotics III BT page returned an access error on 2026-11-21; no BT implementation is inferred from it. The original `kautham_demos` checkout was not changed.

## Tested local installation

- Ubuntu 24.04, ROS 2 Jazzy, Kautham 5.3.0, `colcon`.
- External source checkout: sibling `../ros_tamp_dependency_ws/src/task_and_motion_planning2`, meta commit `ecaca957e64e413e0c40e9332503c859b1a370ae`, `kautham_ros` submodule `77c67436dd1ab01ee22ee6acdd15a992cc0116d5`. The dependency workspace is **outside** this submission.
- `kautham_ros_interfaces` and `kautham_ros` built and discovered. `downward_ros2` and `ktmpb_client` were not built or run; the upstream Tiago TAMP demonstration has not been executed.
- `libcoin-dev` was absent. The user authorized installation, but `sudo -n` required a password. A copy of Ubuntu's `libcoin-dev` headers was extracted under the external workspace's `local_deps/coin/`; no system package was installed. This header workaround is local and must be reproduced on another machine or replaced by a normal package installation.

Build recipe for this machine after cloning the official repository recursively into the sibling workspace:

```bash
cd ../ros_tamp_dependency_ws
mkdir -p local_deps
cd local_deps
apt download libcoin-dev
mkdir -p coin
dpkg-deb -x libcoin-dev_*.deb coin
cd ..
source /opt/ros/jazzy/setup.bash
colcon build --symlink-install --packages-up-to kautham_ros \
  --cmake-args "-DCMAKE_CXX_FLAGS=-I$(pwd)/local_deps/coin/usr/include"
```

The official clone command used was `git clone --recurse-submodules https://gitioc.upc.edu/rostutorials/task_and_motion_planning2.git src/task_and_motion_planning2`. Use `sudo apt-get install libcoin-dev` only if authorized and available; that would replace the local header workaround. The build also relies on the already installed Ubuntu/ROS dependencies, including Kautham. No system-wide Python package was changed.

From this project root, start the server in one terminal:

```bash
./scripts/run_kautham_ros_server.sh
```

In a second terminal:

```bash
./scripts/check_manipulation_runtime.sh --services
./scripts/run_can1_attachment_test.sh
./scripts/run_can1_attachment_test.sh --transport
```

`TAMP_WS` may override the sibling dependency workspace path; `ROS_SETUP` may override `/opt/ros/jazzy/setup.bash`. Start only one Kautham server and run one manipulation client at a time; the node holds a single mutable problem. Stop the server with Ctrl-C. `--services` checks actual service types at `/kautham_node/`; it fails when the server is stopped. The test uses direct typed `rclpy` calls with bounded waits and checks each response, because the upstream Python helper's move function does not return the service success flag.

Discovered service interfaces: `OpenProblem`, `CloseProblem`, `Solve`, `GetPath`, `SetRobotsConfig`, `CheckCollision`, `GetObstaclePos`, `SetObstaclePos`, `AttachObstacle2RobotLink`, `DetachObstacle`, plus control/query services. `AttachObstacle2RobotLink` takes string `obstacle_name`, `robot_name`, `robot_link_name`. The source-derived Tiago link is `gripper_link`. The server opened and closed the project's can-1 west problem through ROS.

This runtime is an external development prerequisite, not part of the self-contained scene/models. A fresh reproduction still needs the course Kautham/ROS installation and this ROS workspace. The project's relative scenario references do not point into the dependency workspace.
