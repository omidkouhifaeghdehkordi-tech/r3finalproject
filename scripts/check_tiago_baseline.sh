#!/usr/bin/env bash
# Static and environment checks. A PASS here never means a Kautham query succeeded.
set -u

project_root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
scenario="$project_root/scenarios/kitchen_sorting/reference/tiago_kitchen_scenario.xml"
robot="$project_root/models/robots/robot_instances/tiago_robot/tiago.urdf.xacro"
failures=0

pass() { printf 'PASS   %s\n' "$1"; }
fail() { printf 'FAIL   %s\n' "$1"; failures=$((failures + 1)); }
manual() { printf 'MANUAL %s\n' "$1"; }

if [[ -f "$scenario" ]]; then pass "baseline scenario exists"; else fail "baseline scenario missing: $scenario"; fi
if [[ -f "$robot" ]]; then pass "Tiago xacro exists"; else fail "Tiago xacro missing: $robot"; fi

if command -v python3 >/dev/null 2>&1; then
  if python3 "$project_root/scripts/validate_project.py"; then
    pass "static XML and local reference checks"
  else
    fail "static project validation"
  fi
else
  fail "python3 is required for static validation"
fi

if [[ -f /opt/ros/jazzy/setup.bash ]]; then
  # xacro in the copied model uses ROS substitution syntax.
  # ROS setup scripts read unset variables, so disable nounset only while sourcing.
  set +u
  # shellcheck disable=SC1091
  source /opt/ros/jazzy/setup.bash
  set -u
  pass "ROS 2 Jazzy environment available"
else
  fail "ROS 2 Jazzy setup missing at /opt/ros/jazzy/setup.bash"
fi

if command -v xacro >/dev/null 2>&1 && [[ -f "$robot" ]]; then
  temporary_urdf="$(mktemp --suffix=.urdf)"
  if xacro "$robot" > "$temporary_urdf"; then
    if python3 - "$temporary_urdf" "$robot" <<'PY'
from pathlib import Path
import sys
from xml.etree import ElementTree as ET

urdf = Path(sys.argv[1])
model_dir = Path(sys.argv[2]).parent
refs = {node.attrib['filename'] for node in ET.parse(urdf).iter('mesh')}
missing = [ref for ref in sorted(refs) if not (model_dir / ref).is_file()]
if missing:
    print('Missing expanded URDF meshes:', *missing, sep='\n  ')
    sys.exit(1)
print(f'Expanded URDF mesh paths resolved: {len(refs)}')
PY
    then pass "Tiago xacro expansion and mesh resolution"; else fail "expanded Tiago mesh resolution"; fi
  else
    fail "Tiago xacro expansion"
  fi
  rm -f -- "$temporary_urdf"
else
  fail "xacro unavailable after ROS setup"
fi

if command -v kautham-gui >/dev/null 2>&1; then
  pass "Kautham GUI executable: $(command -v kautham-gui)"
else
  fail "Kautham GUI executable not on PATH; see docs/SETUP.md"
fi

if [[ -n "${DISPLAY:-}" || -n "${WAYLAND_DISPLAY:-}" ]]; then
  pass "graphical session variable present"
  if [[ -n "${DISPLAY:-}" ]] && command -v xset >/dev/null 2>&1; then
    if xset q >/dev/null 2>&1; then pass "X11/XWayland display reachable"; else fail "X11/XWayland display not reachable"; fi
  else
    manual "verify GUI display connectivity"
  fi
else
  fail "DISPLAY and WAYLAND_DISPLAY are unset"
fi

manual "open the scenario in Kautham and run its existing query; static checks cannot verify planning"
printf 'Preflight result: %s\n' "$([[ "$failures" -eq 0 ]] && echo PASS || echo FAIL)"
exit "$([[ "$failures" -eq 0 ]] && echo 0 || echo 1)"

