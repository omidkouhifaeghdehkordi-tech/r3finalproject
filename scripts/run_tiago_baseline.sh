#!/usr/bin/env bash
# Launch the verified Kautham GUI command; loading via CLI flags is not documented.
set -euo pipefail

project_root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
scenario="$project_root/scenarios/kitchen_sorting/reference/tiago_kitchen_scenario.xml"

if [[ "${1:-}" == "--check" && "$#" -eq 1 ]]; then
  exec "$project_root/scripts/check_tiago_baseline.sh"
fi
if [[ "$#" -ne 0 ]]; then
  printf 'Usage: %s [--check]\n' "$0" >&2
  exit 2
fi

if ! "$project_root/scripts/check_tiago_baseline.sh"; then
  printf '\nBaseline preflight failed; resolve FAIL items above before launching.\n' >&2
  exit 1
fi

printf '\nOpening Kautham GUI. Use File > Open and select:\n  %s\n' "$scenario"
printf 'If models are not found, add this model directory in the GUI:\n  %s\n' "$project_root/models"
printf 'Then run the existing query manually and record its actual result.\n'
export QT_QPA_PLATFORM="${QT_QPA_PLATFORM:-xcb}"
exec kautham-gui

