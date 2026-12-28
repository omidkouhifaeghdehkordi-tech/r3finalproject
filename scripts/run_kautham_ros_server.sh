#!/usr/bin/env bash
set -euo pipefail
project_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
tamp_ws="${TAMP_WS:-$(cd "$project_root/.." && pwd)/ros_tamp_dependency_ws}"
ros_setup="${ROS_SETUP:-/opt/ros/jazzy/setup.bash}"
[[ -f "$ros_setup" && -f "$tamp_ws/install/setup.bash" ]] || {
  echo "ROS Jazzy or built TAMP workspace missing; see docs/ROS_RUNTIME_SETUP.md" >&2; exit 1;
}
# The course visualizeRVIZ service starts one robot_state_publisher per model
# with a shell background command, but closeProblem does not stop those nodes.
# Reusing their /kthm/ frame names in the next run gives RViz multiple TF and
# robot_description publishers for the same entities. Clean only those stale
# course publishers, and only when no Kautham ROS server is already running.
python3 - <<'PY'
from pathlib import Path
import os
import signal
import sys
import time

publishers = []
server_running = False
for proc in Path('/proc').iterdir():
    if not proc.name.isdigit():
        continue
    try:
        args = (proc / 'cmdline').read_bytes().split(b'\0')
    except (OSError, PermissionError):
        continue
    if not args or not args[0]:
        continue
    executable = args[0].rsplit(b'/', 1)[-1]
    if executable == b'kautham_ros_node':
        server_running = True
    is_publisher = executable == b'robot_state_publisher' or (
        len(args) > 4 and args[1].endswith(b'/ros2') and
        args[2:5] == [b'run', b'robot_state_publisher', b'robot_state_publisher'])
    if is_publisher and any(arg.startswith(b'__ns:=/kthm/') for arg in args):
        publishers.append(int(proc.name))

if server_running:
    print('Kautham ROS server is already running; leave its visualization intact.',
          file=sys.stderr)
    sys.exit(1)
for pid in publishers:
    try:
        os.kill(pid, signal.SIGTERM)
    except ProcessLookupError:
        pass
if publishers:
    time.sleep(.3)
    remaining = [pid for pid in publishers if Path(f'/proc/{pid}').exists()]
    print(f'Stale /kthm/ visualization publishers: signaled {len(publishers)}, '
          f'still present {len(remaining)}. Close old RViz windows before replay.',
          flush=True)
PY
set +u
source "$ros_setup"
source "$tamp_ws/install/setup.bash"
set -u
exec ros2 launch kautham_ros kautham_ros_node.launch.py
