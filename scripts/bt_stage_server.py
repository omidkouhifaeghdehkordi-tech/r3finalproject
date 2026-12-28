#!/usr/bin/env python3
"""Keep one Kautham ROS scene alive while BehaviorTree.CPP ticks real actions.

The Behavior Tree decides what happens next, with which planner settings, and
what to try after a failure. This server answers its conditions from measured
state, runs one stage at a time and checks each PDDL action against the saved plan.
"""

import argparse
import socketserver
from types import SimpleNamespace

from kautham_ros_interfaces.srv import ObsPos

from can_transfer_runtime import can_upright_error, pose_position, prepare, yaw
from ontology_contract import PDDL, PROBLEMS, SORTING_ROUTES
from sorting_motions import ARM_HOME, OBJECTS, STATIONS, SortingMotions
from test_can1_attachment import Client, distance, require
from validate_pddl_plan import read_expr, sections, validate

PROBLEM_FILES = tuple(PROBLEMS.values())
# motion: (session phase in which it may be planned, PDDL action it belongs to)
MOTIONS = {
    "approach": ("ready", "pick_for_sorting"),
    "retreat": ("grasped", "pick_for_sorting"),
    "transport": ("picked", "transport_object"),
    "tip": ("moved", "empty_glass"),
    "place": ("moved", "placement"),
    "clear": ("released", "placement"),
    "return": ("placed", "return_empty"),
}
PLACEMENTS = {"cokecan_1": ("RecycleCan", "recycle_can"),
              "glass_1": ("StoreGlass", "store_glass")}


class StageSession:
    """One scene, with assignments and completions committed by successful ticks."""

    def __init__(self, problem, visualize=False, delay=0.0, playback="smooth",
                 inject_plan_failure_once=False):
        problem_path = PDDL / PROBLEM_FILES[problem - 1]
        plan_path = PDDL / "solutions" / f"problem_{problem:02}_plan.txt"
        self.plan = [tuple(step[1:-1].split()) for step in
                     validate(PDDL / "domain.pddl", problem_path, plan_path)]
        data = sections(read_expr(problem_path))
        self.permissions = {tuple(fact) for fact in data[":init"]}
        goal = data[":goal"][0]
        goal_atoms = goal[1:] if goal[0] == "and" else [goal]
        require(all(fact[0] == "sorted_at" for fact in goal_atoms),
                "geometric BT only supports sorting goals")
        self.goals = {obj: destination for _, obj, destination in goal_atoms}
        self.args = SimpleNamespace(visualize=visualize, delay=delay, playback=playback,
                                    record=None, trace_rviz=False)
        self.client = Client()
        self.motions = SortingMotions(self.client, self.args)
        # Kautham has no liquid: this state starts from the PDDL facts, not a sensor.
        self.liquid = self.motions.liquid
        self.liquid.update(fact[1] for fact in self.permissions if fact[0] == "contains_liquid")
        self.empty = {fact[1] for fact in self.permissions if fact[0] == "is_empty"}
        self.phase = "new"
        self.inject_plan_failure_once = inject_plan_failure_once
        self.action_index = 0
        self.assignments = {}
        self.sorted = {}

    def close(self):
        self.client.close()

    # --- measured state -----------------------------------------------------

    def robot_at(self, station):
        require(station in STATIONS, f"unknown station {station}")
        pose = self.client.robot_pose()
        x, y, angle = STATIONS[station]
        return distance(pose[:2], (x, y)) < .003 and abs(yaw(pose[3:7]) - angle) < .01

    def object_pose(self, name):
        result = self.client.call("GetObstaclePos", ObsPos, ObsPos.Request(obsname=name))
        require(result.response, f"{name} pose unavailable")
        return result.get_pose

    def object_at_target(self, obj):
        pose = self.object_pose(obj)
        return (distance(pose_position(pose), OBJECTS[obj].target) < .003 and
                can_upright_error(pose) < .02)

    def verify_sorted(self, label):
        """Every object sorted so far must still be upright at its target."""
        for obj in self.sorted:
            require(self.object_at_target(obj),
                    f"{label}: {obj} moved to {pose_position(self.object_pose(obj))}")

    # --- BT conditions ------------------------------------------------------

    def condition(self, name, robot, obj, location):
        require(self.phase != "new", "scenario is not initialized")
        c = self.client
        if name == "IsHolding":
            return c.attached and c.object_id == obj
        if name == "HandEmpty":
            return not c.attached
        if name == "RobotAt":
            return self.robot_at(location)
        if name == "IsAssigned":
            return self.assignments.get(obj) == location
        if name == "ContainsLiquid":
            return obj in self.liquid
        if name == "IsEmpty":
            return obj in self.empty
        if name == "IsSorted":
            return self.sorted.get(obj) == location and self.object_at_target(obj)
        raise ValueError("unknown BT condition " + name)

    # --- plan bookkeeping ---------------------------------------------------

    def require_plan(self, *action):
        require(self.action_index < len(self.plan), "all PDDL actions already executed")
        expected = self.plan[self.action_index]
        require(action == expected, f"BT action {action} differs from saved action {expected}")

    def require_action(self, action, robot, obj, source, destination):
        """Match the current saved PDDL action, its assignment and its payload."""
        if action == "return_empty":
            self.require_plan(action, robot, source, destination)
            require((source, destination) == ("recycling_area", "glass_pickup_area"),
                    "unsupported empty return")
            require(not self.client.attached, "empty return requested with attached object")
            return
        require(obj in OBJECTS, f"unknown object {obj}")
        if action == "placement":
            self.require_plan(PLACEMENTS[obj][1], robot, obj, destination)
        elif action == "empty_glass":
            self.require_plan(action, robot, obj, destination)
            require(("sink_station", destination) in self.permissions, f"no sink at {destination}")
            require(obj in self.liquid, f"{obj} holds no liquid")
        else:
            self.require_plan(action, robot, obj, source, destination)
        require(self.assignments.get(obj) == destination,
                f"no matching active sorting assignment: {obj} -> {destination}")

    def enter(self, action, phase, robot, obj, source, destination):
        self.require_action(action, robot, obj, source, destination)
        require(self.phase == phase, f"{action} step needs phase {phase}, not {self.phase}")

    def complete(self, phase):
        self.phase = phase
        self.action_index += 1

    def classify(self, robot, obj, source, destination):
        route = SORTING_ROUTES.get(obj)
        require(route is not None and destination == route[0],
                f"invalid sorting assignment: {obj} -> {destination}")
        _, candidate, station = route
        require({("valid_destination", obj, destination), (candidate, obj),
                 (station, destination), ("connected", source, destination),
                 ("awaiting_classification", obj)} <= self.permissions,
                f"sorting assignment not permitted in this problem: {obj} -> {destination}")
        self.require_plan("classify_for_sorting", robot, obj, source, destination)
        require(self.phase == "ready" and not self.client.attached and
                obj not in self.assignments and obj not in self.sorted,
                "classification requires a pending object and empty gripper at pickup")
        require(source == OBJECTS[obj].pickup_station and self.robot_at(source),
                f"robot not at the pickup station of {obj}")
        self.verify_source(obj)
        self.assignments[obj] = destination
        self.action_index += 1
        print(f"SORT ASSIGNED: {obj} -> {destination} ({candidate})", flush=True)

    def verify_source(self, obj):
        require(distance(pose_position(self.object_pose(obj)), OBJECTS[obj].source) < .002,
                f"{obj} not at pickup")

    # --- BT actions ---------------------------------------------------------

    def plan_motion(self, robot, obj, source, destination, motion, settings):
        require(motion in MOTIONS, f"unknown motion {motion}")
        phase, action = MOTIONS[motion]
        self.enter(action, phase, robot, obj, source, destination)
        if motion == "place" and self.inject_plan_failure_once:
            self.inject_plan_failure_once = False
            raise RuntimeError("controlled pre-motion placement planning failure injected")
        self.motions.plan(motion, obj, settings)

    def execute(self, stage, robot, obj, source, destination, motion="", *settings):
        c = self.client
        require(robot == "tiago", "unexpected PDDL robot")
        action = (robot, obj, source, destination)
        if stage == "InitializeScenario":
            require(self.phase == "new", "scenario already initialized")
            prepare(c, self.args)
            c.collisionfree(ARM_HOME, "initial arm home")
            c.move(ARM_HOME, "initial arm home")
            require(self.robot_at("pickup_area"), "robot does not start at pickup_area")
            for item in self.goals:
                self.verify_source(item)
            self.phase = "ready"
        elif stage == "ClassifyForSorting":
            self.classify(*action)
        elif stage == "PlanMotion":
            self.plan_motion(*action, motion, settings)
        elif stage == "GraspObject":
            self.enter("pick_for_sorting", "ready", *action)
            self.verify_source(obj)
            self.motions.grasp(obj)
            self.phase = "grasped"
        elif stage == "RetreatWithObject":
            self.enter("pick_for_sorting", "grasped", *action)
            self.motions.retreat(obj)
            self.complete("picked")
        elif stage == "TransportObject":
            self.enter("transport_object", "picked", *action)
            self.motions.transport(obj)
            require(self.robot_at(destination), f"transport missed {destination}")
            self.verify_sorted("after loaded transport")
            self.complete("moved")
        elif stage == "EmptyGlass":
            self.enter("empty_glass", "moved", *action)
            self.motions.empty(obj)
            self.empty.add(obj)
            self.verify_sorted("after emptying")
            self.complete("moved")
        elif stage in ("RecycleCan", "StoreGlass"):
            self.enter("placement", "moved", *action)
            require(stage == PLACEMENTS[obj][0], f"{stage} cannot place {obj}")
            require(obj not in self.liquid, f"{obj} still holds liquid")
            self.motions.place(obj)
            self.phase = "released"
        elif stage == "ClearPlacement":
            self.enter("placement", "released", *action)
            self.motions.clear(obj)
            require(self.object_at_target(obj), f"{obj} moved after release")
            self.sorted[obj] = self.assignments.pop(obj)
            self.verify_sorted("after placement")
            self.complete("placed")
            print(f"SORT COMPLETE: {obj} -> {destination}; "
                  f"pose={pose_position(self.object_pose(obj))}; upright and detached", flush=True)
        elif stage == "ReturnEmpty":
            self.enter("return_empty", "placed", *action)
            self.motions.return_empty(self.verify_sorted)
            require(self.robot_at(destination), f"empty return missed {destination}")
            self.complete("ready")
        elif stage == "VerifyGoal":
            require(self.action_index == len(self.plan) and self.phase == "placed" and
                    not c.attached and not self.assignments and self.sorted == self.goals,
                    "sorting goals incomplete, active assignment or attached payload remains")
            self.verify_sorted("final goal")
            self.phase = "done"
        else:
            raise ValueError("unknown BT stage " + stage)
        print(f"BT stage {stage}{' ' + motion if motion else ''}: PASS; "
              f"action={self.action_index}/{len(self.plan)}; phase={self.phase}", flush=True)
        return self.phase

    def handle(self, line):
        """Answer one tab-separated BT request."""
        fields = line.split("\t")
        try:
            if fields[0] == "CONDITION":
                require(len(fields) == 5, "BT condition needs name, robot, object, location")
                result = self.condition(*fields[1:])
                print(f"BT condition {' '.join(f for f in fields[1:] if f)}: {result}", flush=True)
                return "TRUE" if result else "FALSE"
            require(len(fields) == 9, "BT request needs stage, robot, object, source, "
                                      "destination, motion, planner, range, max_time")
            return "PASS\t" + self.execute(*fields)
        except Exception as exc:
            print(f"BT request failed: {fields[0]}: {type(exc).__name__}: {exc}", flush=True)
            return f"FAIL\t{type(exc).__name__}: {exc}"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--socket", required=True)
    parser.add_argument("--visualize", action="store_true")
    parser.add_argument("--delay", type=float, default=0.0)
    parser.add_argument("--playback", choices=("fast", "smooth"), default="smooth")
    parser.add_argument("--inject-place-plan-failure-once", action="store_true",
                        help="controlled BT retry test; fails before planning or movement")
    parser.add_argument("--problem", choices=("1", "2"), default="1")
    args = parser.parse_args()
    if args.delay < 0:
        parser.error("--delay must be nonnegative")
    session = StageSession(problem=int(args.problem), visualize=args.visualize,
                           delay=args.delay, playback=args.playback,
                           inject_plan_failure_once=args.inject_place_plan_failure_once)

    class Handler(socketserver.StreamRequestHandler):
        def handle(self):
            line = self.rfile.readline(4096).decode("utf-8").rstrip("\r\n")
            if line == "SHUTDOWN":
                self.wfile.write(b"PASS\tshutdown\n")
                self.server.shutdown_requested = True
                return
            response = " ".join(session.handle(line).splitlines()) + "\n"
            self.wfile.write(response.encode("utf-8"))

    with socketserver.UnixStreamServer(args.socket, Handler) as server:
        server.shutdown_requested = False
        print(f"BT stage server ready: {args.socket}", flush=True)
        try:
            while not server.shutdown_requested:
                server.handle_request()
        finally:
            session.close()


if __name__ == "__main__":
    main()
