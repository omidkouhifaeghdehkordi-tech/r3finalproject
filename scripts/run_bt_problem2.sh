#!/usr/bin/env bash
set -euo pipefail
project_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
exec "$project_root/scripts/run_bt_problem1.sh" --problem 2 --tree KitchenSortingProblem2 "$@"
