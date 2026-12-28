#!/usr/bin/env python3
"""Replay only PICK's real arm paths and report can/gripper pose invariance."""

import argparse
import csv
from types import SimpleNamespace

from can_transfer_runtime import ROOT, run


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--delay", type=float, default=0.0)
    args = parser.parse_args()
    if args.delay < 0:
        parser.error("--delay must be nonnegative")
    evidence = ROOT / "docs/evidence/kautham/milestone6b"
    before = set(evidence.glob("attached_arm_retreat_*.csv"))
    run(SimpleNamespace(stage="retreat", pause=False, visualize=False,
                        delay=args.delay, record=None))
    created = set(evidence.glob("attached_arm_retreat_*.csv")) - before
    if len(created) != 1:
        raise RuntimeError("expected one new arm-retreat CSV")
    path = created.pop()
    with path.open(newline="") as handle:
        rows = list(csv.DictReader(handle))
    max_translation = max(float(row["local_translation_error_m"]) for row in rows)
    max_rotation = max(float(row["local_rotation_error_rad"]) for row in rows)
    first = next((int(row["index"]) for row in rows
                  if float(row["local_translation_error_m"]) >= .005 or
                  float(row["local_rotation_error_rad"]) >= .02), None)
    print(f"DIAGNOSTIC: {len(rows)} actual retreat states; "
          f"maximum {max_translation:.8f} m / {max_rotation:.8f} rad; "
          f"first failed state={first}; CSV={path}")


if __name__ == "__main__":
    main()
