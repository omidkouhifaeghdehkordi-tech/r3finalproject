#!/usr/bin/env bash
# Run isolated Tiago can-transfer probes. No simulated attachment is claimed.
set -euo pipefail
project_root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
scenario="$project_root/scenarios/kitchen_sorting"
evidence="$project_root/docs/evidence/kautham/milestone5a2"
usage() {
  printf 'Usage: %s --check | --status | --run NAME | --gui NAME\n' "$0" >&2
  printf 'NAME: pickup-arm, pickup-retreat-unattached, base-empty, place-static, place-retreat-static, gripper-partial, gripper-full-collision\n' >&2
}
file_for() {
  case "$1" in
    pickup-arm) echo "$scenario/problem_01_can1_west_arm_approach.xml" ;;
    pickup-retreat-unattached) echo "$scenario/problem_01_can1_west_arm_retreat_unattached.xml" ;;
    base-empty) echo "$scenario/problem_01_pickup_west_to_recycling_base_empty.xml" ;;
    place-static) echo "$scenario/problem_01_recycling_static_can_arm_approach.xml" ;;
    place-retreat-static) echo "$scenario/problem_01_recycling_static_can_arm_retreat.xml" ;;
    gripper-partial) echo "$scenario/problem_01_can1_west_gripper_partial_close.xml" ;;
    gripper-full-collision) echo "$scenario/problem_01_can1_west_gripper_closure_probe.xml" ;;
    *) usage; exit 2 ;;
  esac
}
case "${1:-}" in
  --check)
    [[ "$#" -eq 1 ]] || { usage; exit 2; }
    python3 "$project_root/scripts/validate_project.py"
    python3 "$project_root/scripts/check_problem1_geometry.py"
    python3 "$project_root/scripts/check_can_transfer.py"
    ;;
  --status)
    [[ "$#" -eq 1 ]] || { usage; exit 2; }
    command -v kautham-console >/dev/null && echo 'Kautham console: available' || echo 'Kautham console: missing'
    if command -v ros2 >/dev/null && ros2 pkg list 2>/dev/null | rg -xq 'kautham_ros'; then
      echo 'kautham_ros: available; attach/detach still requires a real test'
    else
      echo 'kautham_ros: missing; ROS attach/detach cannot run here'
    fi
    ;;
  --gui)
    [[ "$#" -eq 2 ]] || { usage; exit 2; }
    xml="$(file_for "$2")"
    printf 'Launch: QT_QPA_PLATFORM=xcb %s/scripts/run_kitchen_sorting.sh\n' "$project_root"
    printf 'File > Open: %s\nModels folder if requested: %s/models\n' "$xml" "$project_root"
    if [[ "$2" == gripper-full-collision ]]; then
      printf 'Expected diagnostic: GetPath should fail because the fully closed left finger collides with the can.\n'
    else
      printf 'Then GetPath -> Start Move. Inspect the can, gripper, robot base, and kitchen clearance.\n'
    fi
    ;;
  --run)
    [[ "$#" -eq 2 ]] || { usage; exit 2; }
    xml="$(file_for "$2")"
    "$project_root/scripts/run_can_transfer_checks.sh" --check
    command -v kautham-console >/dev/null || { echo 'kautham-console missing' >&2; exit 1; }
    mkdir -p "$evidence"
    run_id="$(date -u +%Y%m%dT%H%M%SZ)_${BASHPID}"
    log="$evidence/${2}_${run_id}.console.txt"
    printf 'Running %s; raw log: %s\n' "$xml" "$log"
    kautham-console -s "$xml" "$project_root/models" >"$log" 2>&1 || true
    if [[ "$2" == gripper-full-collision ]]; then
      if rg -q 'goal sample is in collision' "$log" && rg -q 'gripper_left_finger_link' "$log" && rg -q 'The problem has NOT been solved successfully' "$log"; then
        echo 'EXPECTED BLOCKER: fully closed left finger collides with cokecan_1; no grasp success claimed.'
      else
        echo "Unexpected full-close result: inspect $log" >&2; exit 1
      fi
    elif rg -q 'EXACT_SOLUTION found' "$log" && rg -q 'The problem has been solved successfully' "$log" && ! rg -q 'sample is in collision' "$log"; then
      echo "EXACT PATH: $2 (object attachment/release not implied)"
    else
      echo "PATH NOT VERIFIED: $2; inspect $log" >&2; exit 1
    fi
    ;;
  *) usage; exit 2 ;;
esac
