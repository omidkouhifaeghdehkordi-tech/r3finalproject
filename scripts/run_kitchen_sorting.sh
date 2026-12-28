#!/usr/bin/env bash
# Open the custom Kautham scene through the GUI's documented File > Open flow.
set -euo pipefail

project_root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
scenario="$project_root/scenarios/kitchen_sorting/kitchen_sorting_kautham_problem.xml"

if [[ "${1:-}" == "--check" && "$#" -eq 1 ]]; then
  "$project_root/scripts/check_tiago_baseline.sh"
  [[ -f "$scenario" ]] || { printf 'FAIL   custom scenario missing: %s\n' "$scenario" >&2; exit 1; }
  printf 'PASS   custom scenario exists: %s\n' "$scenario"
  exit 0
fi
if [[ "$#" -ne 0 ]]; then
  printf 'Usage: %s [--check]\n' "$0" >&2
  exit 2
fi

"$project_root/scripts/run_kitchen_sorting.sh" --check
printf '\nKautham GUI: use File > Open and select the custom problem:\n  %s\n' "$scenario"
printf 'Add this model directory in the GUI if needed:\n  %s\n' "$project_root/models"
printf 'This scene has one can, one glass, two sorting trays, and an arm retract query.\n'
export QT_QPA_PLATFORM="${QT_QPA_PLATFORM:-xcb}"
exec kautham-gui
