#!/usr/bin/env python3
"""Keep one Kautham ROS scene alive while BehaviorTree.CPP ticks real actions."""

import argparse
import math
import socketserver
import xml.etree.ElementTree as ET
from types import SimpleNamespace

from kautham_ros_interfaces.srv import CheckCollision, ObsPos

from can_transfer_runtime import (CAN, PICKUP, TARGET,
                                  can_upright_error, check_gripper_transform, execute_place,
                                  navigate, plan_place, prepare, pick_and_retreat, yaw)
from test_can1_attachment import Client, distance, require
from can_transfer_runtime import path_controls, pose_position, replay_loaded_path
from arm_path_runtime import MotionPacer
import run_glass_transfer as glass

from ontology_contract import PDDL, PROBLEMS, SORTING_ROUTES
from validate_pddl_plan import read_expr, sections, validate

PROBLEM_FILES = tuple(PROBLEMS.values())
PICKUP_POSES = {CAN: (1.1, 0., .905), glass.GLASS: (1.3, .4, .9)}


def require_station(client, station):
    pose = client.robot_pose()
    expected = {"pickup_area": (.3, -.03, 0.),
                "recycling_area": (1.5, -1.38, math.pi/2)}[station]
    require(distance(pose[:2], expected[:2]) < .003 and
            abs(yaw(pose[3:7]) - expected[2]) < .01,
            f"robot not at {station}: {pose}")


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
        self.client = Client()
        self.phase = "new"
        self.args = SimpleNamespace(visualize=visualize, delay=delay, playback=playback,
                                    record=None, trace_rviz=False)
        self.inject_plan_failure_once = inject_plan_failure_once
        self.action_index = 0
        self.assignments = {}
        self.sorted = {}
        self.place_path = None
        self.glass_place_planning_round = 0

    def close(self):
        self.client.close()

    def require_plan(self, *action):
        require(self.action_index < len(self.plan), "all PDDL actions already executed")
        expected = self.plan[self.action_index]
        require(action == expected, f"BT action {action} differs from saved action {expected}")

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
        self.require_pickup_station(obj, source)
        self.verify_pickup_object(obj)
        self.assignments[obj] = destination
        print(f"SORT ASSIGNED: {obj} -> {destination} ({candidate})", flush=True)

    def require_pickup_station(self, obj, source):
        if obj == CAN:
            require(source == "pickup_area", "unexpected can pickup station")
            require_station(self.client, source)
        else:
            require(source == "glass_pickup_area" and
                    distance(self.client.robot_pose()[:2], glass.PICKUP_BASE) < .003,
                    "robot not at glass pickup base")

    def verify_pickup_object(self, obj):
        require(distance(pose_position(self.object_pose(obj)), PICKUP_POSES[obj]) < .002,
                f"{obj} not at pickup")

    def require_assignment(self, obj, destination):
        require(obj in self.assignments and self.assignments[obj] == destination,
                f"no matching active sorting assignment: {obj} -> {destination}")

    def object_pose(self, name):
        result = self.client.call("GetObstaclePos", ObsPos, ObsPos.Request(obsname=name))
        require(result.response, f"{name} pose unavailable")
        return result.get_pose

    def verify_can(self, label):
        require(self.sorted.get(CAN) == "recycling_area",
                f"{label}: can release was not verified")
        pose = self.object_pose(CAN)
        p = pose_position(pose)
        require(distance(p, TARGET) < .003 and can_upright_error(pose) < .02,
                f"{label}: can moved from recycling: {p}")
        print(f"{label}: can final pose={p}; detached", flush=True)

    def return_empty(self):
        c = self.client
        self.verify_can("before empty return")
        require(not c.attached, "empty return requested with attached object")
        require_station(c, "recycling_area")
        c.switch("controls/tiago_only_mobile.cntr")
        c.planner_parameter("Range", ".1")
        c.planner_parameter("_Max Planning Time", "30")
        c.planner_parameter("_Simplify Solution", "0")
        start, goal = glass.CAN_RECYCLING_BASE, glass.BASE_START
        actual_base = c.robot_pose()
        require(distance(actual_base[:2], (1.5, -1.38)) < .003 and
                abs(yaw(actual_base[3:7]) - math.pi/2) < .01,
                "actual post-placement base differs from return start")
        c.collisionfree(start, "actual empty return start")
        c.move(start, "restore actual post-placement state", quiet=True)
        c.collisionfree(goal, "empty return goal")
        c.move(start, "restore actual state after return goal query", quiet=True)
        root = ET.parse(glass.SCENE / "problem_01_can1_west_gripper_partial_close.xml").getroot()
        limits = {e.get("name"): (float(e.get("min")), float(e.get("max")))
                  for e in root.findall("./Robot/Limits")}
        states = c.plan(["tiago_x", "tiago_y", "tiago_rz"], start, goal,
                        "Problem 2 actual empty return", get_path=True,
                        expected_base_start=(1.5, -1.38),
                        expected_base_goal=glass.PICKUP_BASE)
        controls = [path_controls(state.v, limits["X"], limits["Y"]) for state in states]
        for index, control in enumerate(controls):
            result = c.call("CheckCollision", CheckCollision,
                            CheckCollision.Request(config=control))
            require(result.response and result.collisionfree,
                    f"empty return state {index} collides: {result.msg}")
        c.move(start, "restore actual return start after preflight", quiet=True)
        pacer = MotionPacer(self.args.delay, self.args.visualize and
                            self.args.playback == "smooth")
        for index, control in enumerate(controls):
            pacer.wait()
            c.move(control, f"empty return state {index}", quiet=True)
            pacer.moved()
            self.verify_can(f"empty return state {index}")
        require(distance(c.robot_pose()[:2], glass.PICKUP_BASE) < .003,
                "empty return missed glass pickup base")
        print(f"EMPTY RETURN PASS: {len(states)} actual path states", flush=True)

    def verify_placement(self, obj):
        c = self.client
        require(not c.attached and c.object_id == obj, f"{obj} release was not verified")
        pose = self.object_pose(obj)
        p = pose_position(pose)
        target = TARGET if obj == CAN else glass.GLASS_TARGET
        require(distance(p, target) < .003 and can_upright_error(pose) < .02,
                f"{obj} detached placement invalid: {p}")
        print(f"verified {obj}: pose={p}; upright and detached", flush=True)

    def execute(self, stage, robot, obj, source, destination):
        c = self.client
        require(robot == "tiago", "unexpected PDDL robot")
        if stage == "InitializeScenario":
            require(self.phase == "new", "scenario already initialized")
            prepare(c, self.args)
            c.move(PICKUP, "initial pickup configuration")
            require_station(c, "pickup_area")
            for item in self.goals:
                self.verify_pickup_object(item)
            self.phase = "ready"
        elif stage == "VerifyGoal":
            require(self.action_index == len(self.plan) and self.phase == "placed" and
                    not c.attached and not self.assignments and self.sorted == self.goals,
                    "sorting goals incomplete, active assignment or attached payload remains")
            if CAN in self.goals:
                self.verify_can("independent final can verification")
            if glass.GLASS in self.goals:
                self.verify_placement(glass.GLASS)
            self.phase = "done"
        elif stage == "ClassifyForSorting":
            self.classify(robot, obj, source, destination)
            self.action_index += 1
        elif stage in ("CheckPick", "PickForSorting"):
            self.require_plan("pick_for_sorting", robot, obj, source, destination)
            self.require_assignment(obj, destination)
            require(self.phase == "ready" and not c.attached, "pick precondition failed")
            self.verify_pickup_object(obj)
            self.require_pickup_station(obj, source)
            if stage == "PickForSorting":
                c.object_id = obj
                c.grasp_relative = None
                if obj == CAN:
                    pick_and_retreat(c, "retreat", delay=self.args.delay)
                else:
                    c.switch("controls/tiago_torso_arm_gripper_glass_pickup.cntr")
                    glass.pick(c, self.args)
                self.phase = "picked"
                self.action_index += 1
        elif stage in ("CheckTransport", "TransportObject"):
            self.require_plan("transport_object", robot, obj, source, destination)
            self.require_assignment(obj, destination)
            require(self.phase == "picked" and c.attached and c.object_id == obj,
                    "transport requires the assigned payload")
            if stage == "CheckTransport":
                check_gripper_transform(c, c.last_state, c.obstacle_pose(), "transport precondition")
            else:
                if obj == CAN:
                    navigate(c, self.args, replay=True)
                else:
                    glass.move_to_storage(c, self.args)
                    self.verify_can("after glass loaded move")
                self.phase = "moved"
                self.action_index += 1
        elif stage == "ReturnEmpty":
            self.require_plan("return_empty", robot, source, destination)
            require((source, destination) == ("recycling_area", "glass_pickup_area") and
                    self.phase == "placed" and not c.attached, "unsupported empty return")
            self.return_empty()
            self.phase = "ready"
            self.action_index += 1
        elif stage in ("CheckPlace", "PlanPlace", "RecycleCan", "StoreGlass"):
            placement = "RecycleCan" if obj == CAN else "StoreGlass"
            self.require_plan("recycle_can" if obj == CAN else "store_glass",
                              robot, obj, destination)
            self.require_assignment(obj, destination)
            require(self.phase == "moved" and c.attached and c.object_id == obj,
                    "placement requires the assigned payload at destination")
            if stage == "CheckPlace":
                if obj == CAN:
                    require_station(c, "recycling_area")
                else:
                    require(distance(c.robot_pose()[:2], glass.STORAGE_BASE) < .003,
                            "robot not at glass storage base")
                check_gripper_transform(c, c.last_state, c.obstacle_pose(), "place precondition")
            elif stage == "PlanPlace":
                if self.inject_plan_failure_once:
                    self.inject_plan_failure_once = False
                    raise RuntimeError("controlled pre-motion PLACE planning failure injected")
                if obj == CAN:
                    plan_place(c)
                else:
                    schedules = (((".1", "30"), (".05", "60")), ((".1", "90"),))
                    require(self.glass_place_planning_round < len(schedules),
                            "glass place planning budget exhausted")
                    schedule = schedules[self.glass_place_planning_round]
                    self.glass_place_planning_round += 1
                    self.place_path = glass.plan_place(c, schedule)
            else:
                require(stage == placement, f"{stage} cannot execute {obj}'s placement")
                if obj == CAN:
                    execute_place(c, delay=self.args.delay)
                else:
                    require(self.place_path is not None, "glass placement not planned")
                    glass.place(c, self.args, self.place_path)
                    self.verify_can("after glass placement")
                self.verify_placement(obj)
                self.sorted[obj] = self.assignments.pop(obj)
                self.phase = "placed"
                self.action_index += 1
                print(f"SORT COMPLETE: {obj} -> {destination}", flush=True)
        else:
            raise ValueError("unknown BT stage " + stage)
        print(f"BT stage {stage}: PASS; action={self.action_index}/{len(self.plan)}; "
              f"phase={self.phase}", flush=True)
        return self.phase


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
            try:
                fields = line.split("\t")
                require(len(fields) == 5, "BT request needs stage, robot, object, source, destination")
                result = session.execute(*fields)
                response = f"PASS\t{result}\n"
            except Exception as exc:
                print(f"BT request failed: {type(exc).__name__}: {exc}", flush=True)
                response = f"FAIL\t{type(exc).__name__}: {exc}\n"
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
