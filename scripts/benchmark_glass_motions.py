#!/usr/bin/env python3
"""Benchmark the glass, can, bottle or empty-handed motions in the state where the BT plans them.

kautham-console -b cannot hold an object, so this script uses the ROS services. It
executes the saved Problem 2 plan with the project's own motion code. Before each
glass motion it stops and plans that motion repeatedly with every configuration,
without moving the robot. The glass is attached whenever the robot carries it, and both
trays are present. With --object cokecan_1 it does the same for the can motions, and with
--object empty_hand for the drives without an object. The drive from the recycling station
back to the can belongs to Problem 3. --problem 4 measures in the messy kitchen: the bottle, or
the can that is placed beside it. Every returned path is checked again for collisions
in small steps, independently of the planner.
The plan decides the state of the other object: since 2026-12-30 the glass is sorted first,
with the can still on the counter. The files glass_*_20261229 and poses_* in benchmarking/raw
were measured the other way round.

Needs a running Kautham server; scripts/run_glass_benchmark.sh starts one.
"""

import argparse
from contextlib import contextmanager, redirect_stdout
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
from analyze_glass_benchmark import BOTTLE, CAN, DRIVES, GLASS, HAND, MOTIONS, bt_settings
from arm_path_runtime import spaced_arm_controls, spaced_base_controls
from bt_stage_server import StageSession
from can_transfer_runtime import PlannerUnsolved
from sorting_motions import ARM_HOME, OBJECTS, STATION_BASES, WRIST, WRIST_POUR, pour_error, tilt_and_rim
from test_can1_attachment import ARM_NAMES

FIELDS = ["object", "motion", "config", "planner", "range", "limit_s", "control_mode", "run", "outcome",
          "time_s", "queries", "states", "travel", "travel_unit", "max_tilt_deg",
          "collision_free", "states_checked", "states_touching", "started_unix", "path_id", "note",
          "problem", "turn_deg"]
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
# RRT* improves its path until the time is over, so each of these has a limit of its own. Two
# states farther apart than Range are never joined to shorten the path. With the usual 0.10 almost
# no states are that close, and RRT* keeps the first path that it finds.
STAR = {"star_r010_3s": ("omplRRTStar", "0.10", "3"), "star_3s": ("omplRRTStar", "2", "3"),
        "star_10s": ("omplRRTStar", "2", "10"), "star_30s": ("omplRRTStar", "2", "30")}
ARM = ("rrt_r010", "connect_r010", "connect_r005", "connect_r002", "prm")
BASE = ("rrt_r010", "connect_r010", "connect_r005", "prm")
CAREFUL = ("rrt_r002", "connect_r010", "connect_r005", "connect_r002", "connect_r001", "prm")
# Largest step, in normalized controls, of the independent collision check: about
# 1 to 2 degrees per arm joint, and 6 mm or 0.4 degrees for the base.
ARM_STEP, BASE_STEP = .005, .001
# How the arm motions are controlled. "guided" is what the project uses near an object:
# open fingers and fixed poses on the way. The other mode is one search in which the
# planner also moves the fingers. The pour uses the wrist only, or all nine joints.
GUIDED, ONE = "guided", "all_joints"
BY_POSES = [(GUIDED, p) for p in ARM] + [(ONE, "connect_r010")]
BASE_MOTIONS = ("transport", *DRIVES)
PLANS = {
    GLASS: {"approach": BY_POSES, "retreat": [("", p) for p in CAREFUL],
            "transport": [("", p) for p in (*BASE, *STAR)],
            "tip": [("", p) for p in CAREFUL] + [(ONE, p) for p in ARM[1:]],
            "place": BY_POSES, "clear": BY_POSES},
    CAN: {"approach": BY_POSES, "retreat": BY_POSES, "transport": [("", p) for p in (*BASE, *STAR)],
          "place": BY_POSES, "clear": BY_POSES},
    HAND: {drive: [("", p) for p in (*BASE, *STAR)] for drive in DRIVES},
}
PLANS[BOTTLE] = PLANS[CAN]
PROBLEM_3 = "back_to_can"  # the only motion that Problem 2 does not contain


def with_mode(obj, mode):
    """The same object, planned with another control mode."""
    if mode == ONE:    # one search, in which the planner also moves the fingers
        return replace(obj, approach_via=(), retreat_via=(), place_via=(), clear_via=())
    return obj


def pour_with_all_joints(motions, o, settings):
    """Plan the pour like SortingMotions does, but let every joint of the arm move."""
    pour = waypoints("tip", o)[-1]
    path = motions._plan_arm(o.carry, pour, f"{o.name} tip with all joints", settings)
    for error in filter(None, map(pour_error, motions._object_poses(path))):
        raise PlannerUnsolved(error)


def waypoints(motion, o):
    """Full controls at the start, at the fixed poses on the way, and at the goal."""
    if motion in DRIVES:
        return [STATION_BASES[station] for station in DRIVES[motion]]

    def past(poses, fingers=1.):
        return [[*pose, fingers] for pose in poses]

    pour = list(o.carry)
    pour[WRIST] = WRIST_POUR
    return {"approach": [ARM_HOME, *past(o.approach_via), o.grasp_open],
            "retreat": [o.lift, *past(o.retreat_via, o.lift[-1]), o.carry],
            "transport": [o.base_start, o.base_goal], "tip": [o.carry, pour],
            "place": [o.carry, *past(o.place_via, o.place[-1]), o.place],
            "clear": [o.place_open, *past(o.clear_via), ARM_HOME]}[motion]


class Recorder:
    """Times the Solve calls and keeps the returned paths, also of rejected plans."""

    def __init__(self, session, obj):
        self.session, self.client, self.obj = session, session.client, obj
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

    def trial(self, motion, mode, settings):
        # Kautham seeds its planners from the clock in whole seconds. Two trials in
        # the same second would grow the same tree and count one result twice.
        while int(time.time()) <= self.last_second:
            time.sleep(.02)
        self.solves, self.paths, note = [], [], ""
        try:
            if motion in DRIVES:
                self.session.motions.plan("return", "", settings, DRIVES[motion])
            elif (motion, mode) == ("tip", ONE):
                pour_with_all_joints(self.session.motions, OBJECTS[self.obj], settings)
            else:
                self.session.motions.plan(motion, self.obj, settings)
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
        self.session.motions.paths.clear()
        states = [state for path in self.paths for state in path]
        row = {"outcome": outcome, "note": note, "queries": len(self.solves),
               "time_s": f"{sum(t for _, t in self.solves):.4f}",
               "started_unix": f"{self.solves[0][0]:.3f}"}
        if outcome != "unsolved" and states:
            row.update(self.path_metrics(motion, states))
            row.update(self.check(motion, self.controls(motion, states)))
            if outcome == "rejected":
                row["note"] = note
        return row

    def controls(self, motion, path):
        """Normalized controls of every planned state."""
        if motion in BASE_MOTIONS:
            return [self.session.motions._base_controls(state) for state in path]
        return self.session.motions._arm_controls(path)

    def check(self, motion, controls):
        """Test a path for collisions in small steps, then restore the committed state."""
        dense = (spaced_base_controls(controls, BASE_STEP) if motion in BASE_MOTIONS else
                 spaced_arm_controls(controls, ARM_STEP))
        touching = []
        for state in dense:
            response = self.client.call("CheckCollision", CheckCollision,
                                        CheckCollision.Request(config=state))
            if not (response.response and response.collisionfree):
                touching.append(" ".join(response.msg.split()))
        self.session.motions._restore(waypoints(motion, OBJECTS.get(self.obj))[0], "restore after path check")
        row = {"collision_free": "no" if touching else "yes", "states_checked": len(dense),
               "states_touching": len(touching)}
        if touching:
            row["note"] = max(set(touching), key=touching.count)
        return row

    def path_metrics(self, motion, states):
        values = [list(state.v) for state in states]
        if motion in BASE_MOTIONS:
            points, unit = [v[:2] for v in values], "m"
        else:
            names = self.client.path_dof_names()
            arm = [names.index(f"arm_{i}_joint") for i in range(1, 8)]
            points, unit = [[v[i] for i in arm] for v in values], "rad"
        row = {"states": len(states), "travel_unit": unit,
               "travel": f"{sum(map(math.dist, points, points[1:])):.4f}",
               "path_id": hashlib.sha1(repr([[round(x, 6) for x in v] for v in values])
                                       .encode()).hexdigest()[:10]}
        if motion in BASE_MOTIONS:
            yaw = [control[2] for control in self.controls(motion, states)]  # 1 is a full turn
            row["turn_deg"] = f"{360 * sum(abs((b - a + .5) % 1. - .5) for a, b in zip(yaw, yaw[1:])):.1f}"
        if motion == "retreat" and self.obj == GLASS:
            row["max_tilt_deg"] = f"{max(tilt_and_rim(p)[0] for p in self.session.motions._object_poses(states)):.2f}"
        return row


class Benchmark:
    def __init__(self, args, writer, handle, log):
        self.args, self.writer, self.handle, self.log = args, writer, handle, log
        with redirect_stdout(log):
            self.session = StageSession(problem=args.problem, playback="fast")
        self.recorder = Recorder(self.session, args.object)
        self.remaining = set(args.motions)

    def stage(self, name, robot, obj="", source="", destination="", motion="", *settings):
        with redirect_stdout(self.log):
            self.session.execute(name, robot, obj, source, destination, motion, *settings)

    def motion(self, motion, robot, obj, source, destination):
        measured = next((drive for drive, route in DRIVES.items()
                         if not obj and route == (source, destination)), motion)
        if measured in self.remaining and (obj or HAND) == self.args.object:
            self.measure(measured)
            self.remaining.discard(measured)
        if not self.remaining:
            return False
        for settings in bt_settings(motion, obj):  # continue the task as the BT would
            try:
                self.stage("PlanMotion", robot, obj, source, destination, motion, *settings)
                return True
            except PlannerUnsolved as exc:
                print(f"  continuing after: {exc}", flush=True)
        raise RuntimeError(f"no setting of the Behavior Tree solved {motion}")

    @contextmanager
    def controlled(self, mode):
        """Plan the object with this control mode for a while. An empty hand has only one."""
        original = OBJECTS.get(self.args.object)
        if original:
            OBJECTS[self.args.object] = with_mode(original, mode)
        try:
            yield
        finally:
            if original:
                OBJECTS[self.args.object] = original

    def measure(self, motion):
        configs = [c for c in PLANS[self.args.object][motion]
                   if (c[1] in self.args.configs if self.args.configs else c[1] not in STAR)]
        print(f"{motion}: {len(configs)} configurations, {self.args.runs} runs each", flush=True)
        # Would joining the fixed poses with straight joint-space lines already do?
        for mode in dict.fromkeys(mode for mode, _ in configs):
            with self.controlled(mode), redirect_stdout(self.log):
                print(f"STRAIGHT LINE {motion} {mode}", flush=True)
                self.activate(motion)
                row = self.recorder.check(motion, waypoints(motion, OBJECTS.get(self.args.object)))
            row.update(object=self.args.object, motion=motion, config="straight_line", control_mode=mode, run=0, outcome="checked", problem=self.args.problem)
            self.writer.writerow(row)
            print(f"  straight line {mode or '':13} collision free: {row['collision_free']}", flush=True)
        for run in range(1, self.args.runs + 1):
            # One run of every configuration per round: a slow phase of the computer
            # then affects all of them, not just one.
            for mode, config in configs:
                settings = STAR.get(config) or (*PLANNERS[config], f"{self.args.limit:g}")
                planner, planner_range, limit = settings
                with self.controlled(mode), redirect_stdout(self.log):
                    print(f"TRIAL {motion} {mode} {config} run {run}", flush=True)
                    row = self.recorder.trial(motion, mode, settings)
                row.update(object=self.args.object, motion=motion, config=config, planner=planner, range=planner_range,
                           limit_s=limit, control_mode=mode, run=run,
                           problem=self.args.problem)
                self.writer.writerow(row)
                self.handle.flush()
                print(f"  run {run:2} {config:13}{mode:13} {row['outcome']:9} {float(row['time_s']):6.2f} s"
                      f"{'  PATH COLLIDES' if row.get('collision_free') == 'no' else ''}  {row['note']}", flush=True)

    def activate(self, motion):
        """Load the control file that moves every joint used by the collision check."""
        o = OBJECTS.get(self.args.object)
        self.session.client.switch(sorting_motions.EMPTY_BASE_CONTROLS if motion in DRIVES else
                                   o.base_controls if motion == "transport" else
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
    parser.add_argument("--object", choices=tuple(PLANS), default=GLASS)
    parser.add_argument("--motions", nargs="+", choices=dict.fromkeys(m for _, m in MOTIONS), help="default: all")
    parser.add_argument("--configs", nargs="+", choices=(*PLANNERS, *STAR), help="default: all but RRT*")
    parser.add_argument("--problem", type=int, choices=(2, 3, 4), help="default: the simplest with these motions")
    parser.add_argument("--runs", type=int, default=10)
    parser.add_argument("--limit", type=float, default=15., help="seconds per Kautham query")
    parser.add_argument("--output", type=Path, required=True, help="new CSV file for the trials")
    args = parser.parse_args()
    available = PLANS[args.object]
    args.motions = args.motions or list(available)
    if not set(args.motions) <= set(available):
        parser.error(f"motions of {args.object}: {', '.join(available)}")
    if PROBLEM_3 in args.motions and len(args.motions) > 1:
        parser.error(f"{PROBLEM_3} belongs to Problem 3: measure it alone")
    needed = {HAND: (3 if PROBLEM_3 in args.motions else 2,), GLASS: (2,), CAN: (2, 4), BOTTLE: (4,)}[args.object]
    args.problem = args.problem or needed[0]
    if args.problem not in needed:
        parser.error(f"{args.object}: measured in Problem {' or '.join(map(str, needed))}")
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
            if args.object == CAN or "to_can" in args.motions:
                print(f"Preparing Problem {args.problem}: other objects are sorted first (about half a minute)", flush=True)
            benchmark.run()
        finally:
            benchmark.close()
    if benchmark.remaining:
        sys.exit(f"not measured: {sorted(benchmark.remaining)}")
    print(f"BENCHMARK COMPLETED: {args.output}", flush=True)


if __name__ == "__main__":
    main()
