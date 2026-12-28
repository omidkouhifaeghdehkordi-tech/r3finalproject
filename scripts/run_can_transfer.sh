#!/usr/bin/env bash
set -euo pipefail
project_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
tamp_ws="${TAMP_WS:-$(cd "$project_root/.." && pwd)/ros_tamp_dependency_ws}"
ros_setup="${ROS_SETUP:-/opt/ros/jazzy/setup.bash}"
if [[ "${1:-}" == "--preflight" ]]; then
  python3 "$project_root/scripts/validate_project.py"
  "$project_root/scripts/check_manipulation_runtime.sh" --services
  exit
fi
[[ -f "$ros_setup" && -f "$tamp_ws/install/setup.bash" ]] || {
  echo "ROS or built course TAMP workspace missing; see docs/ROS_RUNTIME_SETUP.md" >&2; exit 1;
}
set +u
source "$ros_setup"
source "$tamp_ws/install/setup.bash"
set -u
if [[ "${1:-}" == "--diagnose" ]]; then
  shift
  exec python3 "$project_root/scripts/diagnose_attachment_transform.py" "$@"
fi
exec python3 "$project_root/scripts/can_transfer_runtime.py" "$@"
