#!/usr/bin/env python3
"""Compare the empty drives of Tiago and of Tiago Dual, which has two arms.

Both robots drive the same three ways in the same kitchen, with the first two base settings
of the Behavior Trees. Every returned path is checked in small steps, as during the task.
Nothing moves except for these checks. Tiago Dual is only used here: the sorting tasks need
arm poses that were found for Tiago.

Needs a running Kautham server (scripts/run_kautham_ros_server.sh) and a terminal with the
ROS setup files sourced. Use a new server for each robot, because Kautham keeps the memory
of old queries:
  python3 scripts/compare_robots.py tiago --output tiago.csv
  python3 scripts/compare_robots.py tiago_dual --output tiago_dual.csv
Without a server, --show summarizes the saved comparison.
"""

import argparse
from contextlib import redirect_stdout
import csv
import io
import math
from pathlib import Path
import statistics
import time

from analyze_glass_benchmark import CAN, DRIVES, bt_settings

ROOT = Path(__file__).resolve().parents[1]
SAVED = ROOT / "benchmarking/robot_comparison.csv"
# robot: (scene, control file that moves only the base)
ROBOTS = {"tiago": ("kitchen_sorting_kautham_problem.xml", "controls/tiago_only_mobile.cntr"),
          "tiago_dual": ("kitchen_sorting_tiago_dual_kautham_problem.xml",
                         "controls/tiago_dual_only_mobile.cntr")}
FIELDS = ["robot", "from", "to", "planner", "range", "run", "outcome", "length_m", "time_s", "note"]


def measure(robot, output, runs, limit):
    from types import SimpleNamespace

    from can_transfer_runtime import PlannerUnsolved
    from kautham_ros_interfaces.srv import OpenProblem
    from sorting_motions import STATION_BASES, SortingMotions
    from test_can1_attachment import SCENE, Client, require

    scene, controls = ROBOTS[robot]
    client, log = Client(), io.StringIO()
    motions = SortingMotions(client, SimpleNamespace(visualize=False, delay=0., playback="fast"))
    try:
        with output.open("x", newline="") as handle, redirect_stdout(log):
            writer = csv.DictWriter(handle, FIELDS, restval="", lineterminator="\n")
            writer.writeheader()
            request = OpenProblem.Request(problem=str(SCENE / scene), dir=[str(ROOT / "models")])
            require(client.call("OpenProblem", OpenProblem, request).response, f"Kautham rejected {scene}")
            client.opened = True
            client.switch(controls)
            for start, goal in DRIVES.values():
                for run in range(1, runs + 1):
                    for planner, planner_range, _ in bt_settings("return", CAN)[:2]:
                        # Kautham seeds its planners from the clock in whole seconds.
                        second = int(time.time())
                        while int(time.time()) == second:
                            time.sleep(.02)
                        row = dict(zip(FIELDS, (robot, start, goal, planner, planner_range, run)))
                        clock = time.perf_counter()
                        try:
                            states = motions._plan_base(STATION_BASES[start], STATION_BASES[goal], start, goal,
                                                        "drive", (planner, planner_range, limit), controls)
                            points = [state.v[:2] for state in states]
                            row.update(outcome="usable",
                                       length_m=f"{sum(map(math.dist, points, points[1:])):.3f}")
                        except PlannerUnsolved as error:
                            row.update(outcome="refused", note=str(error))
                        except RuntimeError as error:
                            row.update(outcome="unsolved", note=str(error))
                        # With the check of the path, which is part of planning in the tree.
                        writer.writerow({**row, "time_s": f"{time.perf_counter() - clock:.2f}"})
                        handle.flush()
    except Exception:
        print(log.getvalue()[-3000:])
        raise
    finally:
        client.close()


def show(path):
    with path.open(newline="") as handle:
        rows = list(csv.DictReader(handle))
    keys = ("from", "to", "range", "robot")
    for key in sorted({tuple(row[k] for k in keys) for row in rows}):
        group = [row for row in rows if tuple(row[k] for k in keys) == key]
        usable = [row for row in group if row["outcome"] == "usable"]
        length, seconds = (statistics.median(float(row[c]) for row in usable) if usable else math.nan
                           for c in ("length_m", "time_s"))
        start, goal, planner_range, robot = key
        print(f"{start:18}{goal:18}Range {planner_range:5}{robot:11} usable {len(usable):2}/{len(group)}; "
              f"median {length:.2f} m, {seconds:.2f} s with the check")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("robot", nargs="?", choices=ROBOTS)
    parser.add_argument("--output", type=Path, help="new CSV file")
    parser.add_argument("--runs", type=int, default=20)
    parser.add_argument("--limit", default="15", help="seconds for one query")
    parser.add_argument("--show", action="store_true", help="summarize the saved comparison only")
    args = parser.parse_args()
    if not args.show:
        if not (args.robot and args.output):
            parser.error("a new measurement needs a robot and --output")
        measure(args.robot, args.output, args.runs, args.limit)
    show(SAVED if args.show else args.output)


if __name__ == "__main__":
    main()
