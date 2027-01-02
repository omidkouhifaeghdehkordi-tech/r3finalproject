#!/usr/bin/env python3
"""Measure how far Tiago drives between every two stations, for the costs in the PDDL.

Plans every drive in Kautham in both directions, with the empty hand and the first
base setting of the Behavior Trees. The robot does not move. Writes one row per
planned path. The PDDL distance of two stations is the median of their usable paths,
in centimetres, over both directions.

Needs a running Kautham server (scripts/run_kautham_ros_server.sh) and a terminal with
the ROS setup files sourced:
  python3 scripts/measure_drives.py --output new_file.csv
Without a server, --show summarizes the saved measurement. With --problem 8 the scene and the
stations of that problem are used, and its appliances stand open, because then the way is longest.
"""

import argparse
from contextlib import redirect_stdout
import csv
import io
from itertools import permutations
import math
from pathlib import Path
import statistics
import time

from validate_pddl_plan import read_expr, sections, typed

BENCHMARKING = Path(__file__).resolve().parents[1] / "benchmarking"
# The four stations of the main scene, then the drives from and to the bottle and the sponge.
DRIVES = tuple(BENCHMARKING / f"drive_lengths{name}.csv" for name in ("", "_bottle", "_sponge"))
# The kitchen with the dishwasher, and the drives from and to the fridge and the guest. Both stood open.
APPLIANCE_DRIVES = tuple(BENCHMARKING / f"drive_lengths_{name}.csv" for name in ("dishwasher", "drink"))
FIELDS = ["from", "to", "run", "outcome", "length_m", "time_s", "note"]


def rows_of(paths):
    for path in paths:
        with path.open(newline="") as handle:
            yield from csv.DictReader(handle)


def distances(paths=DRIVES):
    """{(from, to): cm}, with the same value in both directions."""
    lengths = {}
    for row in rows_of(paths):
        if row["outcome"] == "usable":
            lengths.setdefault(frozenset((row["from"], row["to"])), []).append(float(row["length_m"]))
    return {pair: round(100 * statistics.median(values))
            for stations, values in lengths.items() for pair in permutations(sorted(stations))}


def measure(output, runs, starts, only=None, problem=None):
    from types import SimpleNamespace

    import tamp_config

    from analyze_glass_benchmark import CAN, bt_settings
    from can_transfer_runtime import PlannerUnsolved, prepare
    from sorting_motions import ARM_HOME, EMPTY_BASE_CONTROLS, STATION_BASES, SortingMotions
    from test_can1_attachment import Client

    settings = bt_settings("return", CAN)[0]
    client = Client()
    args = SimpleNamespace(visualize=False, delay=0., playback="fast", record=None, trace_rviz=False)
    if problem:
        args.scene = tamp_config.load(problem, tree_exists=False).scene
    motions = SortingMotions(client, args)
    log = io.StringIO()
    try:
        with output.open("x", newline="") as handle, redirect_stdout(log):
            writer = csv.DictWriter(handle, FIELDS, restval="", lineterminator="\n")
            writer.writeheader()
            prepare(client, motions.args)
            client.move(ARM_HOME, "arm home")
            if problem:
                from appliances import APPLIANCES, ApplianceMotions
                for name in appliances_of(problem):
                    ApplianceMotions(motions).set(name, APPLIANCES[name].opening)
            for start, goal in permutations(starts, 2):
                if (only and only.isdisjoint((start, goal))):
                    continue
                client.switch(EMPTY_BASE_CONTROLS)
                motions._restore(STATION_BASES[start], f"stand at {start}")
                for run in range(1, runs + 1):
                    # Kautham seeds its planners from the clock in whole seconds.
                    second = int(time.time())
                    while int(time.time()) == second:
                        time.sleep(.02)
                    row, clock = {"from": start, "to": goal, "run": run}, time.perf_counter()
                    try:
                        motions.plan("return", "", settings, (start, goal))
                        points = [state.v[:2] for state in motions.take_path("return")]
                        row.update(outcome="usable",
                                   length_m=f"{sum(map(math.dist, points, points[1:])):.3f}")
                    except PlannerUnsolved as error:
                        row.update(outcome="refused", note=str(error))
                    writer.writerow({**row, "time_s": f"{time.perf_counter() - clock:.2f}"})
                    handle.flush()
    except Exception:
        print(log.getvalue()[-3000:])
        raise
    finally:
        client.close()


def objects_of(problem, kind):
    """The names of one type in the PDDL problem."""
    import tamp_config

    objects = typed(sections(read_expr(tamp_config.load(problem, tree_exists=False).problem))[":objects"])
    return [name for name, its_kind in objects.items() if its_kind == kind]


def appliances_of(problem):
    return objects_of(problem, "appliance")


def show(paths):
    rows = list(rows_of(paths))
    for (start, goal), length in sorted(distances(paths).items()):
        if start < goal:
            both = [r for r in rows if {r["from"], r["to"]} == {start, goal}]
            usable = [float(r["length_m"]) for r in both if r["outcome"] == "usable"]
            print(f"{start:20}{goal:20} median {length:4} cm; {min(usable):.2f} to {max(usable):.2f} m; "
                  f"usable {len(usable)}/{len(both)}")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--output", type=Path, help="new CSV file")
    parser.add_argument("--show", action="store_true", help="summarize the saved measurement only")
    parser.add_argument("--runs", type=int, default=10, help="per drive and direction")
    parser.add_argument("--stations", nargs="+", default=["pickup_area", "glass_pickup_area", "recycling_area",
                                                          "glass_storage", "bottle_pickup_area", "sponge_area"],
                        help="only drives between these")
    parser.add_argument("--problem", type=int, help="the scene and the stations of this problem, from 8 on")
    parser.add_argument("--station", nargs="+", default=[], help="only drives from or to one of these stations")
    args = parser.parse_args()
    if not args.show:
        if args.output is None:
            parser.error("--output is needed for a new measurement")
        measure(args.output, args.runs, objects_of(args.problem, "location") if args.problem else args.stations,
                set(args.station), args.problem)
    show([args.output] if not args.show else APPLIANCE_DRIVES if args.problem else DRIVES)


if __name__ == "__main__":
    main()
