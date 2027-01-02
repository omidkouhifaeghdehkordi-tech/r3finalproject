#!/usr/bin/env bash
# Benchmark the glass, can, bottle or empty-handed motions with private Kautham servers.
#   run_glass_benchmark.sh [OBJECT] --quick                  a few motions, one to three minutes
#   run_glass_benchmark.sh [OBJECT] [--runs N] [MOTION...]   default: 10 runs of every motion
#   run_glass_benchmark.sh --drives --star [--quick] ...     RRT* against RRTConnect, also for
#                                                            --glass transport and --can transport
# OBJECT: --can, --can-messy (beside the bottle), --bottle, --drives; default: the glass
# Glass motions: approach retreat transport tip place clear
# Can and bottle motions: approach retreat transport place clear
# Empty drives:  to_glass to_can back_to_can
set -euo pipefail
project_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
tamp_ws="${TAMP_WS:-$(cd "$project_root/.." && pwd)/ros_tamp_dependency_ws}"
ros_setup="${ROS_SETUP:-/opt/ros/jazzy/setup.bash}"
quick=0
star=0
object=glass
runs=10
motions=()
while [[ $# -gt 0 ]]; do
  case "$1" in
    --quick) quick=1; shift ;;
    --star) star=1; shift ;;
    --glass) object=glass; shift ;;
    --can) object=can; shift ;;
    --can-messy) object=can_messy; shift ;;
    --bottle) object=bottle; shift ;;
    --drives) object=drives; shift ;;
    --runs) runs="${2:?missing number of runs}"; shift 2 ;;
    approach|retreat|transport|tip|place|clear|to_glass|to_can|back_to_can) motions+=("$1"); shift ;;
    *) sed -n '2,10p' "$0" >&2; exit 2 ;;
  esac
done
[[ "$runs" =~ ^[1-9][0-9]*$ ]] || { echo "--runs needs a positive number" >&2; exit 2; }
declare -A object_ids=([glass]=glass_1 [can]=cokecan_1 [can_messy]=cokecan_1 [bottle]=bottle_1 [drives]=empty_hand)
declare -A available=([glass]="approach retreat transport tip place clear" [can]="approach retreat transport place clear"
                      [can_messy]="approach retreat transport place clear" [bottle]="approach retreat transport place clear"
                      [drives]="to_glass to_can back_to_can")
object_id="${object_ids[$object]}"
scene=()
[[ "$object" != can_messy ]] || scene=(--problem 4)
[[ "${#motions[@]}" -gt 0 ]] || read -ra motions <<< "${available[$object]}"
settings=()
if [[ "$star" == 1 ]]; then
  [[ "$object" == drives || ("${motions[*]}" == transport && "$quick" == 0) ]] ||
    { echo "--star compares drives only, and with --quick only an empty one" >&2; exit 2; }
  settings=(--configs connect_r010 star_r010_3s star_3s star_10s star_30s)
fi
for motion in "${motions[@]}"; do
  [[ " ${available[$object]} " == *" $motion "* ]] || { echo "$object has no motion $motion" >&2; exit 2; }
done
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
  local output="$raw/${object}_${1}_${run_id}.csv" log
  log="$(mktemp /tmp/rob3_glass_benchmark_XXXXXX.log)"
  setsid ros2 launch kautham_ros kautham_ros_node.launch.py > "$log" 2>&1 &
  server=$!
  "$project_root/scripts/check_manipulation_runtime.sh" --services > /dev/null
  python3 "$project_root/scripts/benchmark_glass_motions.py" --output "$output" "${scene[@]}" "${@:2}" ||
    { echo "BENCHMARK FAILED; inspect $log" >&2; exit 1; }
  stop_server
  outputs+=("$output")
}

if [[ "$quick" == 1 && "$star" == 1 ]]; then
  measure quick_star --object empty_hand --motions back_to_can --runs 2 --configs connect_r010 star_r010_3s star_3s star_10s
elif [[ "$quick" == 1 && "$object" == drives ]]; then
  for motion in to_glass back_to_can; do
    measure "quick_$motion" --object "$object_id" --motions "$motion" --runs 2 --limit 5
  done
elif [[ "$quick" == 1 ]]; then
  measure quick --object "$object_id" --motions approach place clear --runs 2 --limit 5
else
  # Kautham keeps the memory of every query: about 7 GB after 120 of them. A new
  # server for each motion and for at most 10 runs keeps this small. The pour has more
  # settings than the others.
  for motion in "${motions[@]}"; do
    most=10
    [[ "$motion" != tip ]] || most=5
    for ((left = runs, part = 1; left > 0; left -= most, part++)); do
      measure "${motion}_part$part" --object "$object_id" --motions "$motion" --runs "$((left < most ? left : most))" "${settings[@]}"
    done
  done
fi
name="${object}_$([[ "$star" == 0 ]] || echo star_)$([[ "$quick" == 1 ]] && echo quick || echo motions)_${run_id}"
python3 "$project_root/scripts/analyze_glass_benchmark.py" "${outputs[@]}" --folder "$raw" --name "$name"
