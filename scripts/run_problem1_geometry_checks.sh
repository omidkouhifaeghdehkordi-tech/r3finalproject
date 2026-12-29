#!/usr/bin/env bash
# Reproduce isolated Kautham geometry probes; raw outputs are uniquely named.
set -euo pipefail
project_root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
scenario="$project_root/scenarios/kitchen_sorting"
results="$project_root/benchmarking/raw"
usage() {
  printf 'Usage: %s --check | --run arm|base | --smoke | --benchmark | --gui arm|base\n' "$0" >&2
}
check() {
  python3 "$project_root/scripts/validate_project.py"
  python3 "$project_root/scripts/check_problem1_geometry.py"
}
query_file() {
  case "$1" in
    arm) printf '%s\n' "$scenario/problem_01_reference_arm_approach.xml" ;;
    base) printf '%s\n' "$scenario/problem_01_reference_base_route.xml" ;;
    *) usage; exit 2 ;;
  esac
}
if [[ "$#" -eq 1 && "$1" == --check ]]; then
  check
  exit
fi
if [[ "$#" -eq 2 && "$1" == --gui ]]; then
  query="$(query_file "$2")"
  printf 'Open in Kautham GUI with File > Open:\n  %s\n' "$query"
  printf 'Model directory if requested:\n  %s\n' "$project_root/models"
  printf 'Click GetPath, inspect the path, then Start Move. Capture a screenshot and record collision/pose observations.\n'
  exit
fi
if [[ "$#" -eq 2 && "$1" == --run ]]; then
  mode=single
  selected="$(query_file "$2")"
elif [[ "$#" -eq 1 && "$1" == --smoke ]]; then
  mode=benchmark
  selected="$scenario/kitchen_sorting_reference_arm_benchmarking_smoke.xml"
elif [[ "$#" -eq 1 && "$1" == --benchmark ]]; then
  mode=benchmark
  selected="$scenario/kitchen_sorting_reference_arm_benchmarking.xml"
else
  usage
  exit 2
fi
check
command -v kautham-console >/dev/null || { printf 'kautham-console is unavailable\n' >&2; exit 1; }
mkdir -p "$results"
run_id="$(date -u +%Y%m%dT%H%M%SZ)_${BASHPID}"
label="$(basename "$selected" .xml)"
console_log="$results/${label}_${run_id}.console.txt"
if [[ "$mode" == single ]]; then
  printf 'Running %s; raw console output: %s\n' "$selected" "$console_log"
  if kautham-console -s "$selected" "$project_root/models" >"$console_log" 2>&1 && \
     rg -q 'The problem has been solved successfully\.' "$console_log"; then
    printf 'PATH SOLVED by Kautham console: %s\n' "$selected"
  else
    printf 'PATH NOT VERIFIED; inspect %s\n' "$console_log" >&2
    exit 1
  fi
else
  runtime_xml="$(mktemp "$scenario/.problem1_runtime_XXXXXXXX.xml")"
  trap 'rm -f -- "$runtime_xml"' EXIT
  benchmark_log="$results/${label}_${run_id}.log"
  benchmark_log_relative="../../benchmarking/raw/${label}_${run_id}.log"
  python3 - "$selected" "$runtime_xml" "$benchmark_log_relative" <<'PY'
import sys
import xml.etree.ElementTree as ET
source, target, log = sys.argv[1:]
tree = ET.parse(source)
for param in tree.findall('./Parameter'):
    if param.get('Name') == 'filename':
        param.set('Value', log)
tree.write(target, encoding='unicode', xml_declaration=True)
PY
  printf 'Running benchmark; raw console output: %s\n' "$console_log"
  if (cd "$results" && kautham-console -b "$runtime_xml" "$project_root/models") >"$console_log" 2>&1 && [[ -s "$benchmark_log" ]]; then
    printf 'BENCHMARK COMPLETED; inspect per-planner solved/status rows in %s\n' "$benchmark_log"
  else
    printf 'BENCHMARK FAILED; inspect %s\n' "$console_log" >&2
    exit 1
  fi
fi
