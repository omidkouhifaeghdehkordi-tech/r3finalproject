#!/usr/bin/env python3
"""Benchmark every glass motion of Problem 2 in the state where the BT plans it.

kautham-console -b cannot hold an object, so this script uses the ROS services. It
executes the saved Problem 2 plan with the project's own motion code. Before each
glass motion it stops and plans that motion repeatedly with every configuration,
without moving the robot. The can is then already sorted, both trays are present and
the glass is attached whenever the robot carries it. Every returned path is checked
again for collisions in small steps, independently of the planner.

Needs a running Kautham server; scripts/run_glass_benchmark.sh starts one.
"""

import argparse
from contextlib import redirect_stdout
import csv
from dataclasses import replace
import hashlib
import math
import os
from pathlib import Path
import platform
import sys
import time

from kautham_ros_interfaces.srv import CheckCollision

import sorting_motions
from arm_path_runtime import spaced_arm_controls
from bt_stage_server import StageSession
from can_transfer_runtime import PlannerUnsolved
from sorting_motions import ARM_HOME, OBJECTS, WRIST, WRIST_POUR, tilt_and_rim
from test_can1_attachment import ARM_NAMES

GLASS = "glass_1"
FIELDS = ["motion", "config", "planner", "range", "limit_s", "control_mode", "run", "outcome",
          "time_s", "queries", "states", "travel", "travel_unit", "max_tilt_deg",
          "collision_free", "states_checked", "states_touching", "started_unix", "path_id", "note"]
# Planner and Range. The first three are those of the earlier can and base benchmark.
PLANNERS = {
    "rrt_r010": ("omplRRT", "0.10"),
    "connect_r010": ("omplRRTConnect", "0.10"),
    "connect_r005": ("omplRRTConnect", "0.05"),
    "prm": ("omplPRM", ""),  # Kautham's default settings; PRM has no Range
    "rrt_r002": ("omplRRT", "0.02"),
    "connect_r002": ("omplRRTConnect", "0.02"),
    "connect_r001": ("omplRRTConnect", "0.01"),
}
ARM = ("rrt_r010", "connect_r010", "connect_r005", "connect_r002", "prm")
BASE = ("rrt_r010", "connect_r010", "connect_r005", "prm")
CAREFUL = ("rrt_r002", "connect_r010", "connect_r005", "connect_r002", "connect_r001", "prm")
# Largest step, in normalized controls, of the independent collision check: about
# 1 to 2 degrees per arm joint, and 6 mm or 0.4 degrees for the base.
ARM_STEP, BASE_STEP = .005, .001
# How the empty-handed motions are controlled. "guided" is what the project uses.
GUIDED, OPEN, FULL = "guided", "open_fingers", "all_joints"
MODES = ((OPEN, "connect_r010"), (FULL, "connect_r010"))
PLAN = {
    "approach": [(GUIDED, p) for p in ARM] + list(MODES),
    "retreat": [("", p) for p in CAREFUL],
    "transport": [("", p) for p in BASE],
    "tip": [("", p) for p in CAREFUL],
    "place": [("", p) for p in ARM],
    "clear": [(GUIDED, p) for p in ARM] + list(MODES),
}
# First setting of each planner recovery SubTree, to continue the task.
BT_CHOICE = {motion: ("omplRRTConnect", "0.02" if motion in ("retreat", "tip") else "0.10", "60")
             for motion in (*PLAN, "return")}


def with_mode(obj, mode):
    """The same object, planned with another control mode for its empty-handed motions."""
    if mode == OPEN:   # fingers fixed, one search between arm home and the glass
        return replace(obj, approach_via=(), clear_via=())
    if mode == FULL:   # the planner also moves the fingers, one search
        return replace(obj, approach_controls=None, clear_controls=None,
                       approach_via=(), clear_via=())
    return obj


def waypoints(motion, o):
    """Full controls at the start, at the fixed poses on the way, and at the goal."""
    pour = list(o.carry)
    pour[WRIST] = WRIST_POUR
    return {"approach": [ARM_HOME, *([*pose, 1.] for pose in o.approach_via), o.grasp_open],
            "retreat": [o.lift, o.carry], "transport": [o.base_start, o.base_goal],
            "tip": [o.carry, pour], "place": [o.carry, o.place],
            "clear": [o.place_open, *([*pose, 1.] for pose in o.clear_via), ARM_HOME]}[motion]


class Recorder:
    """Times the Solve calls and keeps the returned paths, also of rejected plans."""

    def __init__(self, session):
        self.session, self.client = session, session.client
        self.solves, self.paths, self.last_second = [], [], 0
        call, arm_path, plan = self.client.call, sorting_motions.arm_path, self.client.plan

        def timed_call(name, *args, **kwargs):
            if name != "Solve":
                return call(name, *args, **kwargs)
            started = time.time()
            clock = time.perf_counter()
            response = call(name, *args, **kwargs)
            self.solves.append((started, time.perf_counter() - clock))
            self.last_second = int(started)
            return response

        def kept(function):
            def wrapper(*args, **kwargs):
                path = function(*args, **kwargs)
                self.paths.append(path)
                return path
            return wrapper

        self.client.call = timed_call
        self.client.plan = kept(plan)
        sorting_motions.arm_path = kept(arm_path)

    def trial(self, motion, settings):
        # Kautham seeds its planners from the clock in whole seconds. Two trials in
        # the same second would grow the same tree and count one result twice.
        while int(time.time()) <= self.last_second:
            time.sleep(.02)
        self.solves, self.paths, note = [], [], ""
        try:
            self.session.motions.plan(motion, GLASS, settings)
            outcome = "solved"
        except RuntimeError as exc:
            note = str(exc)
            if note.endswith("planner failed"):
                outcome = "unsolved"
            elif note.endswith("returned no full-state path"):
                # At the time limit some planners keep the tree branch nearest to the
                # goal. Kautham then answers "solved" but has no path to give.
                outcome, note = "unsolved", "approximate solution only"
            elif isinstance(exc, PlannerUnsolved):
                outcome = "rejected"  # solved, but refused by the project's own checks
            else:
                raise
        self.session.motions.paths.pop(motion, None)
        states = [state for path in self.paths for state in path]
        row = {"outcome": outcome, "note": note, "queries": len(self.solves),
               "time_s": f"{sum(t for _, t in self.solves):.4f}",
               "started_unix": f"{self.solves[0][0]:.3f}"}
        if outcome != "unsolved" and states:
            row.update(self.path_metrics(motion, states))
            row.update(self.check(motion, [self.controls(motion, state) for state in states]))
            if outcome == "rejected":
                row["note"] = note
        return row

    def controls(self, motion, state):
        """Normalized controls of a planned state."""
        if motion == "transport":
            return self.session.motions._base_controls(state)
        values = dict(zip(self.client.path_dof_names(), state.v))
        row = []
        for name in ARM_NAMES:
            joint = "gripper_left_finger_joint" if name == "gripper_finger_joint" else name
            low, high = self.client.fk.limits[joint]
            row.append(min(1., max(0., (values[joint] - low) / (high - low))))
        return row

    def check(self, motion, controls):
        """Test a path for collisions in small steps, then restore the committed state."""
        dense = spaced_arm_controls(controls, BASE_STEP if motion == "transport" else ARM_STEP)
        touching = []
        for state in dense:
            response = self.client.call("CheckCollision", CheckCollision,
                                        CheckCollision.Request(config=state))
            if not (response.response and response.collisionfree):
                touching.append(" ".join(response.msg.split()))
        self.session.motions._restore(waypoints(motion, OBJECTS[GLASS])[0], "restore after path check")
        row = {"collision_free": "no" if touching else "yes", "states_checked": len(dense),
               "states_touching": len(touching)}
        if touching:
            row["note"] = max(set(touching), key=touching.count)
        return row

    def path_metrics(self, motion, states):
        values = [list(state.v) for state in states]
        if motion == "transport":
            points, unit = [v[:2] for v in values], "m"
        else:
            names = self.client.path_dof_names()
            arm = [names.index(f"arm_{i}_joint") for i in range(1, 8)]
            points, unit = [[v[i] for i in arm] for v in values], "rad"
        row = {"states": len(states), "travel_unit": unit,
               "travel": f"{sum(map(math.dist, points, points[1:])):.4f}",
               "path_id": hashlib.sha1(repr([[round(x, 6) for x in v] for v in values])
                                       .encode()).hexdigest()[:10]}
        if motion == "retreat":
            row["max_tilt_deg"] = f"{max(tilt_and_rim(p)[0] for p in self.session.motions._object_poses(states)):.2f}"
        return row


class Benchmark:
    def __init__(self, args, writer, handle, log):
        self.args, self.writer, self.handle, self.log = args, writer, handle, log
        with redirect_stdout(log):
            self.session = StageSession(problem=2, playback="fast")
        self.recorder = Recorder(self.session)
        self.remaining = set(args.motions)

    def stage(self, name, robot, obj="", source="", destination="", motion="", *settings):
        with redirect_stdout(self.log):
            self.session.execute(name, robot, obj, source, destination, motion, *settings)

    def motion(self, motion, robot, obj, source, destination):
        if obj == GLASS and motion in self.remaining:
            self.measure(motion)
            self.remaining.discard(motion)
        if not self.remaining:
            return False
        for attempt in range(3):  # continue the task as the BT would
            try:
                self.stage("PlanMotion", robot, obj, source, destination, motion, *BT_CHOICE[motion])
                return True
            except PlannerUnsolved:
                if attempt == 2:
                    raise
        return False

    def measure(self, motion):
        configs = [c for c in PLAN[motion] if not self.args.configs or c[1] in self.args.configs]
        print(f"{motion}: {len(configs)} configurations, {self.args.runs} runs each", flush=True)
        original = OBJECTS[GLASS]
        # Would joining the fixed poses with straight joint-space lines already do?
        for mode in dict.fromkeys(mode for mode, _ in configs):
            OBJECTS[GLASS] = with_mode(original, mode)
            try:
                with redirect_stdout(self.log):
                    print(f"STRAIGHT LINE {motion} {mode}", flush=True)
                    self.activate(motion)
                    row = self.recorder.check(motion, waypoints(motion, OBJECTS[GLASS]))
            finally:
                OBJECTS[GLASS] = original
            row.update(motion=motion, config="straight_line", control_mode=mode, run=0, outcome="checked")
            self.writer.writerow(row)
            print(f"  straight line {mode or '':13} collision free: {row['collision_free']}", flush=True)
        for run in range(1, self.args.runs + 1):
            # One run of every configuration per round: a slow phase of the computer
            # then affects all of them, not just one.
            for mode, config in configs:
                planner, planner_range = PLANNERS[config]
                settings = (planner, planner_range, f"{self.args.limit:g}")
                OBJECTS[GLASS] = with_mode(original, mode)
                try:
                    with redirect_stdout(self.log):
                        print(f"TRIAL {motion} {mode} {config} run {run}", flush=True)
                        row = self.recorder.trial(motion, settings)
                finally:
                    OBJECTS[GLASS] = original
                row.update(motion=motion, config=config, planner=planner, range=planner_range,
                           limit_s=settings[2], control_mode=mode, run=run)
                self.writer.writerow(row)
                self.handle.flush()
                print(f"  run {run:2} {config:13}{mode:13} {row['outcome']:9} {float(row['time_s']):6.2f} s"
                      f"{'  PATH COLLIDES' if row.get('collision_free') == 'no' else ''}  {row['note']}", flush=True)

    def activate(self, motion):
        """Load the control file that moves every joint used by the collision check."""
        o = OBJECTS[GLASS]
        self.session.client.switch(o.base_controls if motion == "transport" else
                                   o.pickup_controls if motion in ("approach", "retreat") else
                                   o.place_controls)

    def run(self):
        self.stage("InitializeScenario", "tiago")
        for name, robot, *rest in self.session.plan:
            if name == "classify_for_sorting":
                self.stage("ClassifyForSorting", robot, *rest)
                continue
            if name == "pick_for_sorting":
                steps = (("approach", "GraspObject"), ("retreat", "RetreatWithObject"))
            elif name == "transport_object":
                steps = (("transport", "TransportObject"),)
            elif name == "return_empty":
                steps, rest = (("return", "ReturnEmpty"),), ["", *rest]
            else:
                rest = [rest[0], "", rest[1]]
                steps = {"empty_glass": (("tip", "EmptyGlass"),),
                         "recycle_can": (("place", "RecycleCan"), ("clear", "ClearPlacement")),
                         "store_glass": (("place", "StoreGlass"), ("clear", "ClearPlacement"))}[name]
            for motion, execute in steps:
                if not self.motion(motion, robot, *rest):
                    return
                self.stage(execute, robot, *rest)

    def close(self):
        with redirect_stdout(self.log):
            self.session.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--motions", nargs="+", choices=tuple(PLAN), default=list(PLAN))
    parser.add_argument("--configs", nargs="+", choices=tuple(PLANNERS), help="default: all")
    parser.add_argument("--runs", type=int, default=10)
    parser.add_argument("--limit", type=float, default=15., help="seconds per Kautham query")
    parser.add_argument("--output", type=Path, required=True, help="new CSV file for the trials")
    args = parser.parse_args()
    log_path = args.output.with_suffix(".log")
    if args.output.exists() or log_path.exists():
        parser.error(f"refusing to overwrite {args.output}")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", newline="") as handle, log_path.open("w") as log:
        print(f"{platform.platform()}; {os.cpu_count()} logical CPUs; {args}", file=log, flush=True)
        writer = csv.DictWriter(handle, FIELDS, restval="", lineterminator="\n")
        writer.writeheader()
        benchmark = Benchmark(args, writer, handle, log)
        try:
            print("Preparing Problem 2: the can is sorted first (about half a minute)", flush=True)
            benchmark.run()
        finally:
            benchmark.close()
    if benchmark.remaining:
        sys.exit(f"not measured: {sorted(benchmark.remaining)}")
    print(f"BENCHMARK COMPLETED: {args.output}", flush=True)


if __name__ == "__main__":
    main()
