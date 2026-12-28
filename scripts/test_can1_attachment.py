#!/usr/bin/env python3
"""Exercise the real Kautham ROS services for the can-1 pickup and loaded route.

This is a geometric simulation test. SetRobotsConfig selects an endpoint; it does
not replay the planned path or establish a force-secure physical grasp.
"""

import argparse
import math
import sys
from pathlib import Path

import rclpy
from kautham_ros_interfaces.srv import (
    AttachObstacle2RobotLink, CheckCollision, CloseProblem, DetachObstacle,
    GetPath, ObsPos, OpenProblem, PathDofNames, RobPos, SetControlQuery,
    SetPlannerParameter, SetRobControlsNoQuery, SetRobotsConfig, Solve,
)

ROOT = Path(__file__).resolve().parents[1]
SCENE = ROOT / "scenarios/kitchen_sorting"
ARM_NAMES = ["torso_lift_joint"] + [f"arm_{i}_joint" for i in range(1, 8)] + ["gripper_finger_joint"]
GRASP = [.885714286, .5, .93, .62, .57, .825, .11, .55]
HOME = [.2, .02, .59, .69, .75, .15, .96, .5]


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def position(pose):
    p = pose.get_pose.position
    return (p.x, p.y, p.z)


def distance(a, b):
    return math.dist(a, b)


class Client:
    def __init__(self, object_id="cokecan_1"):
        rclpy.init()
        self.node = rclpy.create_node("rob3_can1_attachment_test")
        self.object_id = object_id
        self.opened = False
        self.attached = False
        self.clients = {}
        self.last_state = None

    def call(self, name, typ, request, timeout=120):
        if name not in self.clients:
            self.clients[name] = self.node.create_client(typ, "/kautham_node/" + name)
        client = self.clients[name]
        require(client.wait_for_service(timeout_sec=5), name + " service unavailable")
        future = client.call_async(request)
        rclpy.spin_until_future_complete(self.node, future, timeout_sec=timeout)
        require(future.done() and future.result() is not None,
                name + " timed out or failed: " + str(future.exception() if future.done() else "timeout"))
        return future.result()

    def obstacle_pose(self):
        response = self.call("GetObstaclePos", ObsPos, ObsPos.Request(obsname=self.object_id))
        require(response.response, self.object_id + " pose unavailable")
        return response.get_pose

    def robot_pose(self):
        response = self.call("GetRobotPos", RobPos, RobPos.Request(robot_name="tiago"))
        require(response.response and len(response.getpos) == 7, "robot base pose unavailable")
        return list(response.getpos)

    def pose(self, label):
        p = self.obstacle_pose().position
        p = (p.x, p.y, p.z)
        print(f"{label}: {self.object_id} position={p}", flush=True)
        return p

    def move(self, controls, label, quiet=False):
        response = self.call("SetRobotsConfig", SetRobotsConfig,
                             SetRobotsConfig.Request(controls=controls))
        require(response.response, label + " SetRobotsConfig failed")
        if not quiet:
            print(label + ": endpoint set", flush=True)
        self.last_state = response
        return response

    def collisionfree(self, controls, label):
        response = self.call("CheckCollision", CheckCollision,
                             CheckCollision.Request(config=controls))
        print(f"{label}: collisionfree={response.collisionfree}; {response.msg}", flush=True)
        require(response.response and response.collisionfree, label + " is in collision")
        # Kautham's collision query can update an attached object's displayed pose.
        # The caller must restore the current robot configuration afterward.
        return response

    def path_dof_names(self):
        return list(self.call("PathDofNames", PathDofNames, PathDofNames.Request()).dofnames)

    def planner_parameter(self, parameter, value):
        response = self.call("SetPlannerParameter", SetPlannerParameter,
                             SetPlannerParameter.Request(parameter=parameter, value=str(value)))
        require(response.response, f"planner rejected {parameter}={value}")
        print(f"planner parameter: {parameter}={value}", flush=True)

    def plan(self, names, start, goal, label, get_path=False,
             expected_base_start=(.3, -.03), expected_base_goal=(1.5, -1.38)):
        response = self.call("SetQueryByControlName", SetControlQuery,
                             SetControlQuery.Request(control_names=names, init=start, goal=goal))
        require(response.response, label + " query rejected")
        response = self.call("Solve", Solve, Solve.Request())
        require(response.is_solved, label + " planner failed")
        print(label + ": solved", flush=True)
        if get_path:
            path = self.call("GetPath", GetPath, GetPath.Request(only_controlled_joints=False))
            require(bool(path.response) and bool(path.response[0].v) and bool(path.response[-1].v),
                    label + " returned no full-state path")
            first = list(path.response[0].v)[:7]
            last = list(path.response[-1].v)[:7]
            print(f"{label}: {len(path.response)} path states, first base={first}, last base={last}", flush=True)
            require(abs(first[0] - expected_base_start[0]) < .01 and
                    abs(first[1] - expected_base_start[1]) < .01 and
                    abs(last[0] - expected_base_goal[0]) < .01 and
                    abs(last[1] - expected_base_goal[1]) < .01,
                    label + " path endpoints differ from expected stations")
            return path.response

    def switch(self, controls):
        response = self.call("SetRobControlsNoQuery", SetRobControlsNoQuery,
                             SetRobControlsNoQuery.Request(controls=controls))
        require(response.response, "could not load control file " + controls)
        print("control mode: " + controls, flush=True)

    def close(self):
        try:
            if self.attached:
                response = self.call("DetachObstacle", DetachObstacle,
                                     DetachObstacle.Request(obstacle_name=self.object_id))
                require(response.response, "detach failed")
                self.attached = False
                print(self.object_id + " detached", flush=True)
                self.pose("after detach")
        finally:
            try:
                if self.opened:
                    self.call("CloseProblem", CloseProblem, CloseProblem.Request())
                    print("problem closed", flush=True)
            finally:
                for client in self.clients.values():
                    self.node.destroy_client(client)
                self.node.destroy_node()
                rclpy.shutdown()


def run(transport):
    client = Client()
    try:
        problem = SCENE / "problem_01_can1_west_gripper_partial_close.xml"
        require(problem.is_file() and (ROOT / "models").is_dir(), "scene/models missing")
        response = client.call("OpenProblem", OpenProblem,
                               OpenProblem.Request(problem=str(problem), dir=[str(ROOT / "models")]))
        require(response.response, "OpenProblem rejected the kitchen scene")
        client.opened = True
        client.pose("initial")
        for label, controls in [("grasp open", GRASP + [1.]), ("grasp partial", GRASP + [.5])]:
            client.collisionfree(controls, label)
            client.move(controls, label)
        before = client.pose("before attach")
        response = client.call("AttachObstacle2RobotLink", AttachObstacle2RobotLink,
                               AttachObstacle2RobotLink.Request(obstacle_name="cokecan_1",
                                                                 robot_name="tiago", robot_link_name="gripper_link"))
        require(response.response, "attachment rejected")
        client.attached = True
        print("attached cokecan_1 to tiago/gripper_link", flush=True)
        require(distance(before, client.pose("after attach")) < .001, "attach jumped the can")

        current = GRASP + [.5]
        lift = [.9] + GRASP[1:] + [.5]
        client.collisionfree(current, "attached grasp")
        client.move(current, "restore grasp after collision query")
        client.collisionfree(lift, "5 mm lift goal")
        client.move(current, "restore grasp after lift query")
        client.plan(ARM_NAMES, current, lift, "attached lift")
        client.move(lift, "attached lift")
        lifted = client.pose("after lift")
        require(abs(lifted[2] - before[2] - .005) < .001 and
                math.dist(lifted[:2], before[:2]) < .001,
                "can did not follow the 5 mm gripper lift")
        print("PASS: can followed 5 mm arm lift", flush=True)
        if not transport:
            return

        retreat = HOME + [.5]
        client.collisionfree(retreat, "carry posture goal")
        client.move(lift, "restore lift after carry check")
        client.plan(ARM_NAMES, lift, retreat, "attached arm retreat")
        client.move(retreat, "attached arm retreat")
        carried = client.pose("after arm retreat")
        require(distance(carried, lifted) > .1, "can did not follow arm retreat")

        client.switch("controls/tiago_only_mobile.cntr")
        mobile_start, mobile_goal = [.55, .495, 0.], [.7, .3, .25]
        client.collisionfree(mobile_start, "loaded mobile start")
        client.collisionfree(mobile_goal, "loaded mobile goal")
        client.move(mobile_start, "restore loaded mobile start")
        client.plan(["tiago_x", "tiago_y", "tiago_rz"], mobile_start, mobile_goal,
                    "loaded base route", get_path=True)
        client.move(mobile_goal, "loaded base goal")
        arrived = client.pose("after base goal")
        expected = (1.2 - (carried[1] + .03), -1.2 + (carried[0] - .3), carried[2])
        require(distance(arrived, expected) < .003,
                f"can did not follow rigid base transform: expected {expected}")
        print("PASS: loaded route solved and can followed base endpoint", flush=True)
        print("Placement is unverified: the carried can collides with a gripper finger at the recycling arm goal.", flush=True)
    finally:
        client.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--transport", action="store_true", help="also solve attached arm retreat and base route")
    args = parser.parse_args()
    try:
        run(args.transport)
    except (RuntimeError, KeyboardInterrupt) as exc:
        print("FAIL: " + str(exc), file=sys.stderr, flush=True)
        sys.exit(1)
