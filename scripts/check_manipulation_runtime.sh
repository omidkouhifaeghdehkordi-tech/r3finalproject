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
  # ROS discovery finds the services one by one in the first seconds after the
  # server starts, so keep asking until all are there or the time is up.
  wait_seconds="${KAUTHAM_SERVICE_WAIT:-30}"
  services=(OpenProblem CloseProblem Solve GetPath SetRobotsConfig CheckCollision GetObstaclePos SetObstaclePos AttachObstacle2RobotLink DetachObstacle)
  deadline=$((SECONDS + wait_seconds))
  announced=0
  while true; do
    found="$(ros2 service list -t 2>/dev/null || true)"
    missing=()
    for service in "${services[@]}"; do
      grep -q "^/kautham_node/$service \[kautham_ros_interfaces/srv/" <<< "$found" || missing+=("$service")
    done
    [[ "${#missing[@]}" == 0 ]] && break
    if (( SECONDS >= deadline )); then
      printf 'Missing service: /kautham_node/%s\n' "${missing[@]}" >&2
      echo "Not available after $wait_seconds s. Is ./scripts/run_kautham_ros_server.sh still running in another terminal?" >&2
      exit 1
    fi
    if [[ "$announced" == 0 ]]; then
      echo "Waiting up to $wait_seconds s for the Kautham server..."
      announced=1
    fi
    sleep 1
  done
  printf 'Service available: /kautham_node/%s\n' "${services[@]}"
fi
