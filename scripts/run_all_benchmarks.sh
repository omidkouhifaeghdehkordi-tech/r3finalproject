#!/usr/bin/env bash
set -euo pipefail
project_root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
scenario="$project_root/scenarios/kitchen_sorting"
raw="$project_root/benchmarking/raw"
usage() { echo "Usage: $0 --check | --smoke arm|base_empty | --run arm|base_empty | --run all" >&2; exit 2; }
[[ $# -ge 1 ]] || usage
if [[ "$1" == --check && $# -eq 1 ]]; then
  python3 "$project_root/scripts/prepare_benchmark_configs.py"
  python3 "$project_root/scripts/validate_project.py"
  exit
fi
[[ $# -eq 2 ]] || usage
mode="$1"
experiment="$2"
[[ "$mode" == --smoke || "$mode" == --run ]] || usage
[[ "$experiment" == arm || "$experiment" == base_empty || ( "$mode" == --run && "$experiment" == all ) ]] || usage
if [[ "$experiment" == all ]]; then
  "$0" --run arm
  "$0" --run base_empty
  exit
fi
command -v kautham-console >/dev/null || { echo "kautham-console missing" >&2; exit 1; }
python3 "$project_root/scripts/prepare_benchmark_configs.py" >/dev/null
kind=10runs
[[ "$mode" == --smoke ]] && kind=smoke
source_xml="$scenario/benchmark_${experiment}_${kind}.xml"
[[ -f "$source_xml" && -d "$project_root/models" ]] || { echo "Benchmark files or models missing" >&2; exit 1; }
mkdir -p "$raw"
run_id="$(date -u +%Y%m%dT%H%M%SZ)_${BASHPID}"
stem="benchmark_${experiment}_${kind}_${run_id}"
result_log="$raw/${stem}.log"
console_log="$raw/${stem}.console.txt"
[[ ! -e "$result_log" && ! -e "$console_log" ]] || {
  echo "Refusing to overwrite existing benchmark output: $stem" >&2; exit 1;
}
runtime_xml="$(mktemp "$scenario/.benchmark_runtime_XXXXXXXX.xml")"
trap 'rm -f -- "$runtime_xml"' EXIT
python3 - "$source_xml" "$runtime_xml" "../../benchmarking/raw/${stem}.log" <<'PY'
import sys
import xml.etree.ElementTree as ET
source, target, output = sys.argv[1:]
tree = ET.parse(source)
for item in tree.findall("./Parameter"):
    if item.get("Name") == "filename":
        item.set("Value", output)
tree.write(target, encoding="unicode", xml_declaration=True)
PY
echo "Running $experiment $kind: $source_xml"
echo "Raw OMPL log: $result_log"
echo "Console output: $console_log"
if (cd "$raw" && kautham-console -b "$runtime_xml" "$project_root/models") >"$console_log" 2>&1 && [[ -s "$result_log" ]]; then
  echo "BENCHMARK COMPLETED: $result_log"
else
  echo "BENCHMARK FAILED; inspect $console_log" >&2
  exit 1
fi
