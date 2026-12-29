#!/usr/bin/env bash
# Benchmark the glass motions of Problem 2 with private Kautham servers.
#   run_glass_benchmark.sh --quick                  short check, about two minutes
#   run_glass_benchmark.sh [--runs N] [MOTION...]   default: 10 runs of every motion
# Motions: approach retreat transport tip place clear
set -euo pipefail
project_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
tamp_ws="${TAMP_WS:-$(cd "$project_root/.." && pwd)/ros_tamp_dependency_ws}"
ros_setup="${ROS_SETUP:-/opt/ros/jazzy/setup.bash}"
quick=0
runs=10
motions=()
while [[ $# -gt 0 ]]; do
  case "$1" in
    --quick) quick=1; shift ;;
    --runs) runs="${2:?missing number of runs}"; shift 2 ;;
    approach|retreat|transport|tip|place|clear) motions+=("$1"); shift ;;
    *) sed -n '2,5p' "$0" >&2; exit 2 ;;
  esac
done
[[ "$runs" =~ ^[1-9][0-9]*$ ]] || { echo "--runs needs a positive number" >&2; exit 2; }
[[ "${#motions[@]}" -gt 0 ]] || motions=(approach retreat transport tip place clear)
# Another ROS domain, so that a server in another terminal is not disturbed.
export ROS_DOMAIN_ID="${GLASS_BENCHMARK_DOMAIN:-77}"
run_id="$(date -u +%Y%m%dT%H%M%SZ)_${BASHPID}"
raw="$project_root/benchmarking/raw"
set +u
source "$ros_setup"
source "$tamp_ws/install/setup.bash"
set -u
server=""
stop_server() {
  [[ -z "$server" ]] && return
  kill -TERM -- "-$server" 2>/dev/null || true
  wait "$server" 2>/dev/null || true
  server=""
}
trap stop_server EXIT

outputs=()
measure() {  # LABEL, then options of benchmark_glass_motions.py
  local output="$raw/glass_${1}_${run_id}.csv" log
  log="$(mktemp /tmp/rob3_glass_benchmark_XXXXXX.log)"
  setsid ros2 launch kautham_ros kautham_ros_node.launch.py > "$log" 2>&1 &
  server=$!
  "$project_root/scripts/check_manipulation_runtime.sh" --services > /dev/null
  python3 "$project_root/scripts/benchmark_glass_motions.py" --output "$output" "${@:2}" ||
    { echo "BENCHMARK FAILED; inspect $log" >&2; exit 1; }
  stop_server
  outputs+=("$output")
}

if [[ "$quick" == 1 ]]; then
  measure quick --motions retreat transport tip --runs 2 --limit 5
else
  # Kautham keeps the memory of every query: about 7 GB after 120 of them. A new
  # server for each motion and for at most 10 runs keeps this small.
  for motion in "${motions[@]}"; do
    for ((left = runs, part = 1; left > 0; left -= 10, part++)); do
      measure "${motion}_part$part" --motions "$motion" --runs "$((left < 10 ? left : 10))"
    done
  done
fi
name="glass_$([[ "$quick" == 1 ]] && echo quick || echo motions)_${run_id}"
python3 "$project_root/scripts/analyze_glass_benchmark.py" "${outputs[@]}" --folder "$raw" --name "$name"
