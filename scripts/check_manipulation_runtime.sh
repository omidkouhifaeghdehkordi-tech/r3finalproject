#!/usr/bin/env bash
set -euo pipefail
project_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
tamp_ws="${TAMP_WS:-$(cd "$project_root/.." && pwd)/ros_tamp_dependency_ws}"
ros_setup="${ROS_SETUP:-/opt/ros/jazzy/setup.bash}"
[[ -f "$ros_setup" ]] || { echo "Missing ROS setup: $ros_setup" >&2; exit 1; }
[[ -f "$tamp_ws/install/setup.bash" ]] || { echo "Missing built dependency workspace: $tamp_ws" >&2; exit 1; }
set +u
source "$ros_setup"
source "$tamp_ws/install/setup.bash"
set -u
for package in kautham_ros kautham_ros_interfaces; do
  ros2 pkg prefix "$package" >/dev/null || { echo "Missing ROS package: $package" >&2; exit 1; }
  echo "Package available: $package"
done
if [[ "${1:-}" == "--services" ]]; then
  for service in OpenProblem CloseProblem Solve GetPath SetRobotsConfig CheckCollision GetObstaclePos SetObstaclePos AttachObstacle2RobotLink DetachObstacle; do
    ros2 service type "/kautham_node/$service" | grep -q '^kautham_ros_interfaces/srv/' || {
      echo "Missing service: /kautham_node/$service" >&2; exit 1;
    }
    echo "Service available: /kautham_node/$service"
  done
fi
