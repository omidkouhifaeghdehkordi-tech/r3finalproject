#!/usr/bin/env bash
# Start a private Kautham server, benchmark the glass motions of Problem 2, stop the server.
#   run_glass_benchmark.sh --quick      2 runs, 5 s limit, only the carrying motions
#   run_glass_benchmark.sh [OPTIONS]    options of benchmark_glass_motions.py, e.g. --runs 10
set -euo pipefail
project_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
tamp_ws="${TAMP_WS:-$(cd "$project_root/.." && pwd)/ros_tamp_dependency_ws}"
ros_setup="${ROS_SETUP:-/opt/ros/jazzy/setup.bash}"
options=("$@")
kind=runs
if [[ "${1:-}" == --quick ]]; then
  kind=quick
  options=(--motions retreat transport tip --runs 2 --limit 5 "${@:2}")
fi
# Another ROS domain, so that a server in another terminal is not disturbed.
export ROS_DOMAIN_ID="${GLASS_BENCHMARK_DOMAIN:-77}"
run_id="$(date -u +%Y%m%dT%H%M%SZ)_${BASHPID}"
output="$project_root/benchmarking/raw/glass_motions_${kind}_${run_id}.csv"
server_log="$(mktemp /tmp/rob3_glass_benchmark_XXXXXX.log)"
set +u
source "$ros_setup"
source "$tamp_ws/install/setup.bash"
set -u
setsid ros2 launch kautham_ros kautham_ros_node.launch.py > "$server_log" 2>&1 &
server=$!
trap 'kill -TERM -- "-$server" 2>/dev/null || true; wait "$server" 2>/dev/null || true' EXIT
"$project_root/scripts/check_manipulation_runtime.sh" --services > /dev/null
echo "Kautham log: $server_log"
python3 "$project_root/scripts/benchmark_glass_motions.py" --output "$output" "${options[@]}"
python3 "$project_root/scripts/analyze_glass_benchmark.py" "$output"
