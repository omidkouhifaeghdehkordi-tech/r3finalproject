#!/usr/bin/env bash
set -euo pipefail
project_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ros_setup="${ROS_SETUP:-/opt/ros/jazzy/setup.bash}"
[[ -f "$ros_setup" ]] || { echo "ROS Jazzy setup missing: $ros_setup" >&2; exit 1; }
set +u
source "$ros_setup"
set -u
ros2 pkg prefix behaviortree_cpp >/dev/null
python3 - "$project_root/scenarios/kitchen_sorting/BTs/problem_01_can_transfer.xml" <<'PY'
import sys
from pathlib import Path
import xml.etree.ElementTree as ET
root = ET.parse(sys.argv[1]).getroot()
assert root.get('BTCPP_format') == '4'
assert root.find("BehaviorTree[@ID='KitchenSortingProblem1']") is not None
include = Path(sys.argv[1]).with_name(root.find("include").get("path"))
ids = {tree.get('ID') for tree in ET.parse(include).getroot().findall('BehaviorTree')}
assert {'PickForSortingTask', 'TransportObjectTask', 'RecycleCanTask', 'StoreGlassTask'} <= ids
print('BT XML static structure: PASS; runtime registration checked at execution')
PY
cmake -S "$project_root/scripts/bt_runtime" -B "$project_root/build/bt_runtime" \
  -DCMAKE_PREFIX_PATH="$(dirname "$ros_setup")"
cmake --build "$project_root/build/bt_runtime" -j2
"$project_root/scripts/check_manipulation_runtime.sh" --services
echo "BehaviorTree.CPP runtime and Kautham services: available"
