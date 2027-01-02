#!/usr/bin/env bash
set -euo pipefail
project_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
tree_id=""  # empty: the tree named in the settings file of the problem
problem="1"
replan=0
problem_file=""
kitchen=""
slips=""
box=0
memory=0
request=""
visualize=0
inject_plan_failure=0
delay="0"
playback="smooth"
while [[ "$#" -gt 0 ]]; do
  case "$1" in
    --tree) tree_id="${2:?missing tree ID}"; shift 2 ;;
    --problem) problem="${2:?missing problem number}"; shift 2 ;;
    --replan) replan=1; shift ;;
    --problem-file) replan=1; problem_file="${2:?missing PDDL problem file}"; shift 2 ;;
    --kitchen) kitchen="${2:?missing kitchen}"; shift 2 ;;
    --slips) slips="${2:?missing object and number, for example glass=1}"; shift 2 ;;
    --box) box=1; shift ;;
    --memory) memory=1; shift ;;
    --request) request="${2:?missing request, for example \"bring me a cold drink\"}"; shift 2 ;;
    --visualize) visualize=1; shift ;;
    --inject-place-plan-failure-once) inject_plan_failure=1; shift ;;
    --delay) delay="${2:?missing delay}"; shift 2 ;;
    --playback) playback="${2:?missing playback mode}"; shift 2 ;;
    *) echo "usage: $0 [--problem NUMBER] [--tree TREE_ID] [--replan] [--problem-file FILE] [--kitchen dirty|clean|FILE] [--slips OBJECT=TIMES] [--box] [--memory] [--request "WORDS"] [--visualize] [--delay SECONDS] [--playback fast|smooth] [--inject-place-plan-failure-once]" >&2; exit 2 ;;
  esac
done
[[ "$playback" == fast || "$playback" == smooth ]] || { echo "unknown playback mode: $playback" >&2; exit 2; }
# The settings file in scenarios/kitchen_sorting/config/ names the plan and the tree.
config="$problem"
if [[ "$replan" == 1 ]]; then
  # Plan and go: solve the problem now, and build its tree from the new plan.
  python3 "$project_root/scripts/build_tree.py" "$problem" --replan \
    ${problem_file:+--problem-file "$problem_file"} || exit 2
  config="$project_root/build/plan_and_go/tampconfig.xml"
fi
if [[ "$memory" == 1 ]]; then
  # Plan with what Tiago found in earlier visits. It is kept in build/memory/.
  [[ "$problem" == 7 && "$replan" == 0 ]] || { echo "--memory is for Problem 7, without --replan" >&2; exit 2; }
  python3 "$project_root/scripts/kitchen_memory.py" --plan || exit 2
  config="$project_root/build/memory/plan/tampconfig.xml"
fi
if [[ -n "$request" ]]; then
  # Plan only for what was asked. Tiago says so if it does not understand the words.
  [[ "$replan" == 0 ]] || { echo "--request makes its own problem file: use it without --replan" >&2; exit 2; }
  python3 "$project_root/scripts/understand_request.py" "$config" "$request" --plan || exit 2
  config="$project_root/build/request/tampconfig.xml"
fi
settings="$(python3 "$project_root/scripts/tamp_config.py" "$config" --tree "$tree_id")" || exit 2
{ read -r domain_file; read -r problem_file; read -r plan_file; read -r tree_file; read -r tree_id; } <<< "$settings"
"$project_root/scripts/check_bt_runtime.sh"
tamp_ws="${TAMP_WS:-$(cd "$project_root/.." && pwd)/ros_tamp_dependency_ws}"
ros_setup="${ROS_SETUP:-/opt/ros/jazzy/setup.bash}"
set +u
source "$ros_setup"
source "$tamp_ws/install/setup.bash"
set -u
python3 "$project_root/scripts/validate_pddl_plan.py" "$domain_file" "$problem_file" "$plan_file"
run_id="$(date -u +%Y%m%dT%H%M%SZ)_${BASHPID}"
case "$problem" in
  1) evidence="$project_root/docs/evidence/behavior_trees/milestone6b" ;;
  2) evidence="$project_root/docs/evidence/behavior_trees/milestone8c" ;;
  *) evidence="$project_root/docs/evidence/behavior_trees/problem_0$problem" ;;
esac
evidence="${BT_LOGS:-$evidence}"  # a test of many runs keeps its logs in a folder of its own
mkdir -p "$evidence"
socket_dir="$(mktemp -d /tmp/rob3_bt_XXXXXX)"
stage_socket="$socket_dir/stage.sock"
server_log="$evidence/${tree_id}_${run_id}.server.txt"
trace_log="$evidence/${tree_id}_${run_id}.bt.txt"
# The same run as a list of events, for scripts/live_view.py: one file from each of the two programs.
events="$evidence/${tree_id}_${run_id}"
server_args=(--socket "$stage_socket" --delay "$delay" --playback "$playback" --problem "$config"
  --events "$events.events.jsonl")
if [[ -n "$kitchen" ]]; then server_args+=(--kitchen "$kitchen"); fi
if [[ -n "$slips" ]]; then server_args+=(--slips "$slips"); fi
if [[ "$box" == 1 ]]; then server_args+=(--box); fi
if [[ -n "$request" ]]; then server_args+=(--introduction "$(cat "$project_root/build/request/sentence.txt")"); fi
if [[ "$memory" == 1 ]]; then server_args+=(--memory "$project_root/build/memory/kitchen.jsonl"); fi
if [[ "$visualize" == 1 ]]; then server_args+=(--visualize); fi
if [[ "$inject_plan_failure" == 1 ]]; then server_args+=(--inject-place-plan-failure-once); fi
python3 "$project_root/scripts/bt_stage_server.py" "${server_args[@]}" > "$server_log" 2>&1 &
server_pid=$!
cleanup() {
  if [[ -S "$stage_socket" ]]; then
    python3 - "$stage_socket" <<'PY' || true
import socket, sys
with socket.socket(socket.AF_UNIX) as s:
    s.settimeout(5)
    s.connect(sys.argv[1])
    s.sendall(b'SHUTDOWN\n')
    s.recv(100)
PY
  fi
  wait "$server_pid" 2>/dev/null || true
  rm -rf -- "$socket_dir"
}
trap cleanup EXIT
for _ in {1..100}; do
  [[ -S "$stage_socket" ]] && break
  if ! kill -0 "$server_pid" 2>/dev/null; then
    tail -n 1 "$server_log" >&2
    echo "BT stage server exited; see $server_log" >&2; exit 1
  fi
  sleep .1
done
[[ -S "$stage_socket" ]] || { echo "BT stage server did not start; see $server_log" >&2; exit 1; }
set +e
"$project_root/build/bt_runtime/rob3_bt_problem1" \
  "$tree_file" \
  "$stage_socket" "$tree_id" "$events.tree.jsonl" 2>&1 | tee "$trace_log"
result="${PIPESTATUS[0]}"
set -e
echo "BT trace: $trace_log"
echo "Kautham stage log: $server_log"
exit "$result"
