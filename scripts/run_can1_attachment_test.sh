#!/usr/bin/env bash
set -euo pipefail
project_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
tamp_ws="${TAMP_WS:-$(cd "$project_root/.." && pwd)/ros_tamp_dependency_ws}"
ros_setup="${ROS_SETUP:-/opt/ros/jazzy/setup.bash}"
[[ -f "$ros_setup" && -f "$tamp_ws/install/setup.bash" ]] || {
  echo "ROS Jazzy or built TAMP workspace missing; see docs/ROS_RUNTIME_SETUP.md" >&2; exit 1;
}
set +u
source "$ros_setup"
source "$tamp_ws/install/setup.bash"
set -u
exec python3 "$project_root/scripts/test_can1_attachment.py" "$@"
