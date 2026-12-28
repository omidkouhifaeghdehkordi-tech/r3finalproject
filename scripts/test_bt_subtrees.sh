#!/usr/bin/env bash
set -euo pipefail
project_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
for tree in TestPick TestMove TestPlace; do
  echo "Executing real BehaviorTree.CPP tree: $tree"
  "$project_root/scripts/run_bt_problem1.sh" --tree "$tree"
done
