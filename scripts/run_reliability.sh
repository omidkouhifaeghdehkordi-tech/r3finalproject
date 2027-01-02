#!/usr/bin/env bash
# Many complete tasks with random trouble. The Kautham server must be running in another terminal.
# Example: ./scripts/run_reliability.sh --runs 14
set -euo pipefail
exec python3 "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/reliability_test.py" "$@"
