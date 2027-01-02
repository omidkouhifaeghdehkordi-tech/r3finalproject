#!/usr/bin/env python3
"""Run the source-style Kautham can transfer through real ROS services.

The gripper remains open while the can is kinematically attached, as in the
course Tiago example. This is geometric simulation, not a force-secure grasp.
"""

import argparse
import csv
from datetime import datetime, timezone
import math
import os
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

from kautham_ros_interfaces.srv import (
    AttachObstacle2RobotLink, CheckCollision, DetachObstacle, GetPath,
    KauthamRVIZ, OpenProblem, SetControlQuery, Solve,
)

from arm_path_runtime import MotionPacer, replay_arm_path
from test_can1_attachment import ARM_NAMES, Client, GRASP, HOME, ROOT, SCENE, distance, require
from tiago_gripper_fk import TiagoGripperFK, relative_error

SCENE_FILE = SCENE / "kitchen_sorting_kautham_problem.xml"
CAN = "cokecan_1"
ARM_HOME = HOME + [1.0]
PICKUP = GRASP + [1.0]
LIFT = [.9] + GRASP[1:] + [1.0]
BASE_START = [.55, .495, 0.]
BASE_GOAL = [.75, .27, .25]
PLACE = [.9, .5, .93, .62, .57, .825, .11, .55, 1.0]
TARGET = (1.47, -.58, .91)


class Blocked(RuntimeError):
    pass


class PlannerUnsolved(RuntimeError):
    """A valid query exhausted its planning attempt without a solution."""


def yaw(quaternion):
    x, y, z, w = quaternion
    require(abs(x) < 1e-4 and abs(y) < 1e-4, "path base has unexpected roll/pitch")
    require(abs(x*x + y*y + z*z + w*w - 1) < 1e-3, "path base quaternion not normalized")
    return 2 * math.atan2(z, w)


def quaternion_multiply(a, b):
    x, y, z, w = a
    X, Y, Z, W = b
    return (w*X + x*W + y*Z - z*Y,
            w*Y - x*Z + y*W + z*X,
            w*Z + x*Y - y*X + z*W,
            w*W - x*X - y*Y - z*Z)


def quaternion_inverse(q):
    x, y, z, w = q
    return (-x, -y, -z, w)


def pose_quaternion(pose):
    q = pose.orientation
    return (q.x, q.y, q.z, q.w)


def pose_position(pose):
    p = pose.position
    return (p.x, p.y, p.z)


def can_upright_error(pose):
    # The can is rotationally symmetric around its local Z axis. Check tilt,
    # while reporting (but not constraining) its azimuthal yaw.
    x, y, z, w = pose_quaternion(pose)
    norm = math.sqrt(x*x + y*y + z*z + w*w)
    require(abs(norm - 1) < 1e-3, "can orientation quaternion is not normalized")
    vertical_dot = max(-1., min(1., 1 - 2*(x*x + y*y)))
    return math.acos(vertical_dot)


def pause(args, next_phase):
    if args.pause:
        require(sys.stdin.isatty(), "--pause needs an interactive terminal")
        input(f"Press Enter to start {next_phase} (Kautham scene remains open)... ")


def check_gripper_transform(c, robot_state, can_pose, label):
    relative = c.fk.can_in_gripper(robot_state.config[0], c.joint_names, can_pose)
    if c.grasp_relative is None:
        c.grasp_relative = relative
        print(f"{c.object_id}-to-gripper 6D reference captured at attachment", flush=True)
        return 0.0, 0.0
    translation, angle = relative_error(c.grasp_relative, relative)
    if translation >= .005 or angle >= .02:
        raise Blocked(
            f"{label}: {c.object_id}-to-gripper transform changed by {translation:.5f} m, {angle:.5f} rad; "
            f"initial local XYZ={c.grasp_relative[:3, 3].tolist()}, "
            f"current local XYZ={relative[:3, 3].tolist()}")
    return translation, angle


def arm_path(c, start, goal, label, names=ARM_NAMES):
    response = c.call("SetQueryByControlName", SetControlQuery,
                      SetControlQuery.Request(control_names=names, init=start, goal=goal))
    require(response.response, label + " query rejected")
    response = c.call("Solve", Solve, Solve.Request())
    if not response.is_solved:
        raise PlannerUnsolved(label + " planner failed")
    path = c.call("GetPath", GetPath, GetPath.Request(only_controlled_joints=False)).response
    require(len(path) >= 2, label + " returned no full-state path")
    print(f"{label}: solved; {len(path)} actual path states", flush=True)
    return path


def prepare(c, args):
    """Open a scene: the main one, or the one named in args, with its RViz layout."""
    scene = getattr(args, "scene", SCENE_FILE)
    response = c.call("OpenProblem", OpenProblem,
                      OpenProblem.Request(problem=str(scene), dir=[str(ROOT / "models")]))
    require(response.response, "OpenProblem rejected the kitchen scene")
    c.opened = True
    c.visualize = args.visualize
    c.playback_mode = getattr(args, "playback", "smooth")
    c.switch("controls/tiago_torso_arm_gripper_can1_west_source.cntr")
    c.fk = TiagoGripperFK()
    c.joint_names = c.path_dof_names()[7:]
    c.grasp_relative = None
    if args.visualize:
        config = getattr(args, "rviz", SCENE / "rviz/kautham_tiago_kitchen.rviz")
        require(config.is_file(), "RViz configuration missing")
        response = c.call("visualizeRVIZ", KauthamRVIZ,
                          KauthamRVIZ.Request(rviz_config_file_path=str(config), rviz_freq=20),
                          timeout=120)
        require(response.entities_loaded_successfully, "Kautham RViz service failed")
        print("RViz scene loaded through Kautham service", flush=True)


def pick_and_retreat(c, stage, delay=0.0):
    c.pose("initial can")
    c.collisionfree(PICKUP, "open gripper pickup")
    opened = c.move(PICKUP, "open gripper pickup")
    c.collisionfree(GRASP + [.95], "small finger closure diagnostic")
    partial = c.move(GRASP + [.95], "small finger closure diagnostic")
    left_open, right_open = opened.config[0].joints[-2:]
    left_partial, right_partial = partial.config[0].joints[-2:]
    print(f"finger joints open=({left_open:.5f},{right_open:.5f}) m, "
          f"partial=({left_partial:.5f},{right_partial:.5f}) m", flush=True)
    require(left_open - left_partial > .002 and right_open - right_partial > .002,
            "gripper joint values did not change")
    c.move(PICKUP, "reopen for source-style attachment")
    before = c.pose("before attach")
    response = c.call("AttachObstacle2RobotLink", AttachObstacle2RobotLink,
                      AttachObstacle2RobotLink.Request(obstacle_name=CAN,
                                                        robot_name="tiago", robot_link_name="gripper_link"))
    require(response.response, "AttachObstacle2RobotLink rejected can")
    c.attached = True
    require(distance(before, c.pose("after attach")) < .001, "can jumped during attachment")
    robot_state = c.move(PICKUP, "confirm attached robot state", quiet=True)
    check_gripper_transform(c, robot_state, c.obstacle_pose(), "attachment")
    print("PASS PICK attach: source-style open-finger kinematic attachment", flush=True)
    if stage == "attach":
        return

    c.planner_parameter("_Simplify Solution", "0")
    c.collisionfree(LIFT, "attached lift goal")
    c.move(PICKUP, "restore pickup after lift collision check")
    path = arm_path(c, PICKUP, LIFT, "attached lift")
    replay_arm_path(c, path, PICKUP, LIFT, "attached lift", verify=check_gripper_transform, delay=delay)
    robot_state = c.move(LIFT, "confirm attached lift", quiet=True)
    check_gripper_transform(c, robot_state, c.obstacle_pose(), "attached lift")
    lifted = c.pose("after lift")
    require(abs(lifted[2] - before[2] - .005) < .001, "can did not follow 5 mm lift")
    c.collisionfree(ARM_HOME, "attached retreat goal")
    c.move(LIFT, "restore lift after retreat collision check")
    path = arm_path(c, LIFT, ARM_HOME, "attached arm retreat")
    replay_arm_path(c, path, LIFT, ARM_HOME, "attached arm retreat",
                    verify=check_gripper_transform, delay=delay)
    robot_state = c.move(ARM_HOME, "confirm attached arm retreat", quiet=True)
    check_gripper_transform(c, robot_state, c.obstacle_pose(), "attached arm retreat")
    require(distance(c.pose("after arm retreat"), lifted) > .1,
            "can did not follow arm retreat")
    print("PASS PICK retreat: attached can followed collision-checked arm", flush=True)


def path_controls(state, x_limits, y_limits):
    x, y, z, qx, qy, qz, qw = state[:7]
    require(abs(z - .0055) < .001, "unexpected base height in path")
    angle = yaw((qx, qy, qz, qw))
    rz = (angle / (2 * math.pi)) % 1.0
    controls = [(x - x_limits[0]) / (x_limits[1] - x_limits[0]),
                (y - y_limits[0]) / (y_limits[1] - y_limits[0]), rz]
    require(all(-1e-4 <= value <= 1.0001 for value in controls),
            f"path control outside normalized bounds: {controls}")
    return controls


def replay_loaded_path(c, states, args, start_controls=BASE_START,
                       goal_controls=BASE_GOAL, expected_object_end=None,
                       evidence_dir=None, watch=lambda index: None):
    """Follow a planned drive. watch is called before every state, and can stop the drive."""
    names = c.path_dof_names()
    require(names[:7] == ["x", "y", "z", "qx", "qy", "qz", "qw"],
            "unexpected path base DOF ordering")
    require(all(len(state.v) == len(names) for state in states), "path state width mismatch")
    root = ET.parse(SCENE_FILE).getroot()
    limits = {item.get("name"): (float(item.get("min")), float(item.get("max")))
              for item in root.findall("./Robot/Limits")}
    require("X" in limits and "Y" in limits, "base bounds missing from scene")
    controls = [path_controls(list(state.v), limits["X"], limits["Y"]) for state in states]
    require(max(abs(a-b) for a, b in zip(controls[0], start_controls)) < .002,
            "path start differs from pickup controls")
    require(max(abs(a-b) for a, b in zip(controls[-1], goal_controls)) < .002,
            "path goal differs from recycling controls")
    fixed_joints = (["torso_lift_joint"] + [f"arm_{i}_joint" for i in range(1, 8)] +
                    ["gripper_left_finger_joint", "gripper_right_finger_joint"])
    for joint in fixed_joints:
        index = names.index(joint)
        first = states[0].v[index]
        require(max(abs(state.v[index] - first) for state in states) < 1e-4,
                f"arm/gripper joint {joint} changes in mobile-only path")

    start_pose = c.obstacle_pose()
    can0 = pose_position(start_pose)
    base0 = list(states[0].v)[:7]
    yaw0 = yaw(base0[3:7])
    dx, dy = can0[0] - base0[0], can0[1] - base0[1]
    relative = (math.cos(yaw0)*dx + math.sin(yaw0)*dy,
                -math.sin(yaw0)*dx + math.cos(yaw0)*dy,
                can0[2] - base0[2])
    object_q_relative = quaternion_multiply(quaternion_inverse(base0[3:7]),
                                             pose_quaternion(start_pose))
    evidence = evidence_dir or ROOT / "docs/evidence/kautham/milestone6b"
    evidence.mkdir(parents=True, exist_ok=True)
    path = args.record or evidence / ("loaded_path_" + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") +
                                     f"_{os.getpid()}.csv")
    max_position_error = 0.0
    max_angle_error = 0.0
    max_gripper_position_error = 0.0
    max_gripper_angle_error = 0.0
    pacer = MotionPacer(args.delay, getattr(c, "visualize", False) and
                        getattr(c, "playback_mode", "smooth") == "smooth")
    last_good = start_controls
    with path.open("x", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(["index", "base_x", "base_y", "base_yaw_rad", "object_x", "object_y", "object_z",
                         "position_error_m", "orientation_error_rad", "gripper_position_error_m",
                         "gripper_orientation_error_rad", "collisionfree"])
        for index, (state, control) in enumerate(zip(states, controls)):
            pacer.wait()
            watch(index)
            collision = c.call("CheckCollision", CheckCollision,
                               CheckCollision.Request(config=control))
            if not collision.response or not collision.collisionfree:
                c.move(last_good, "restore last valid base", quiet=True)
                writer.writerow([index, state.v[0], state.v[1], yaw(state.v[3:7]), "", "", "", "", "", "", "", 0])
                raise Blocked(f"loaded path state {index}/{len(states)} collides: {collision.msg}")
            moved = c.move(control, f"loaded path state {index}", quiet=True)
            pacer.moved()
            robot = moved.config[0].base.position
            require(abs(robot.x - state.v[0]) < .003 and abs(robot.y - state.v[1]) < .003,
                    f"robot did not reach planner state {index}")
            actual = c.obstacle_pose()
            gripper_position_error, gripper_angle_error = check_gripper_transform(
                c, moved, actual, f"loaded path state {index}")
            angle = yaw(state.v[3:7])
            expected = (state.v[0] + math.cos(angle)*relative[0] - math.sin(angle)*relative[1],
                        state.v[1] + math.sin(angle)*relative[0] + math.cos(angle)*relative[1],
                        state.v[2] + relative[2])
            error = distance(pose_position(actual), expected)
            expected_q = quaternion_multiply(state.v[3:7], object_q_relative)
            observed_q = pose_quaternion(actual)
            dot = min(1.0, abs(sum(a*b for a, b in zip(expected_q, observed_q))))
            angle_error = 2 * math.acos(dot)
            writer.writerow([index, robot.x, robot.y, angle, *pose_position(actual),
                             error, angle_error, gripper_position_error, gripper_angle_error, 1])
            require(error < .005 and angle_error < .02,
                    f"attached can transform changed at path state {index}: {error:.4f} m, {angle_error:.4f} rad")
            max_position_error = max(max_position_error, error)
            max_angle_error = max(max_angle_error, angle_error)
            max_gripper_position_error = max(max_gripper_position_error, gripper_position_error)
            max_gripper_angle_error = max(max_gripper_angle_error, gripper_angle_error)
            last_good = control
            if index % 100 == 0 or index == len(states)-1:
                print(f"loaded replay {index+1}/{len(states)}; {c.object_id} error {error:.5f} m", flush=True)
    print(f"PASS MOVE replay: {len(states)} real planner states; max object/base error "
          f"{max_position_error:.6f} m / {max_angle_error:.6f} rad; max object/gripper error "
          f"{max_gripper_position_error:.6f} m / {max_gripper_angle_error:.6f} rad; evidence {path}", flush=True)
    if expected_object_end is not None:
        require(distance(c.pose("after loaded replay"), expected_object_end) < .01,
                "loaded object did not reach expected station carry pose")


def navigate(c, args, replay):
    c.switch("controls/tiago_only_mobile.cntr")
    c.planner_parameter("Range", "0.1")
    c.planner_parameter("_Simplify Solution", "0")
    c.collisionfree(BASE_START, "loaded mobile start")
    c.collisionfree(BASE_GOAL, "loaded mobile goal")
    c.move(BASE_START, "restore loaded mobile start")
    names = ["tiago_x", "tiago_y", "tiago_rz"]
    root = ET.parse(SCENE_FILE).getroot()
    limits = {item.get("name"): (float(item.get("min")), float(item.get("max")))
              for item in root.findall("./Robot/Limits")}
    for attempt in (1, 2, 3):
        states = c.plan(names, BASE_START, BASE_GOAL, "loaded mobile route", get_path=True)
        invalid = None
        for index, state in enumerate(states):
            control = path_controls(list(state.v), limits["X"], limits["Y"])
            result = c.call("CheckCollision", CheckCollision,
                            CheckCollision.Request(config=control))
            if not result.response or not result.collisionfree:
                invalid = (index, result.msg)
                break
        c.move(BASE_START, "restore pickup before loaded replay", quiet=True)
        if invalid is None:
            print(f"loaded path preflight PASS: {len(states)} states, attempt {attempt}/3", flush=True)
            break
        print(f"loaded path preflight rejected attempt {attempt}/3 at "
              f"state {invalid[0]}: {invalid[1]}", flush=True)
    else:
        raise Blocked("all three loaded planner paths contained a colliding state")
    if replay:
        replay_loaded_path(c, states, args,
                           expected_object_end=(1.6083019, -1.2177403, .3974075))
    else:
        c.move(BASE_GOAL, "loaded mobile endpoint for isolated PLACE test")
        print("MOVE endpoint set; planner path was not replayed in isolated PLACE mode", flush=True)


def plan_place(c):
    """Plan only; safe to retry because no placement path has been executed."""
    c.place_path = None
    c.switch("controls/tiago_torso_arm_gripper_recycling.cntr")
    c.planner_parameter("Range", "0.1")
    c.planner_parameter("_Max Planning Time", "30")
    c.planner_parameter("_Simplify Solution", "0")
    c.collisionfree(ARM_HOME, "place arm home")
    c.collisionfree(PLACE, "place arm goal")
    c.move(ARM_HOME, "restore place home")
    response = c.call("SetQueryByControlName", SetControlQuery,
                      SetControlQuery.Request(control_names=ARM_NAMES, init=ARM_HOME, goal=PLACE))
    require(response.response, "place query rejected")
    solved = c.call("Solve", Solve, Solve.Request())
    if not solved.is_solved:
        c.move(ARM_HOME, "restore place home after failed planner query", quiet=True)
        raise Blocked("PLACE RRTConnect did not solve within 30 s; robot remains at arm home")
    c.place_path = c.call("GetPath", GetPath,
                          GetPath.Request(only_controlled_joints=False)).response
    require(len(c.place_path) >= 2, "PLACE returned no full-state path")
    c.move(ARM_HOME, "restore place home after planner query", quiet=True)
    print(f"PLACE planned {len(c.place_path)} states before any placement movement", flush=True)


def execute_place(c, delay=0.0):
    """Execute one validated plan; never retry after motion or detachment begins."""
    path = getattr(c, "place_path", None)
    require(path is not None, "PLACE has no successful planned path")
    c.place_path = None
    replay_arm_path(c, path, ARM_HOME, PLACE, "attached placement approach",
                    verify=check_gripper_transform, delay=delay)
    robot_state = c.move(PLACE, "confirm attached placement goal", quiet=True)
    check_gripper_transform(c, robot_state, c.obstacle_pose(), "placement goal")
    before = c.pose("can before detach")
    require(distance(before, TARGET) < .003,
            f"can misses recycling target by {distance(before, TARGET):.4f} m")
    placed_pose = c.obstacle_pose()
    orientation = pose_quaternion(placed_pose)
    tilt = can_upright_error(placed_pose)
    require(tilt < .02, f"can is tilted by {tilt:.5f} rad at placement")
    print(f"can placement quaternion={orientation}; upright tilt={tilt:.6f} rad", flush=True)
    response = c.call("DetachObstacle", DetachObstacle, DetachObstacle.Request(obstacle_name=CAN))
    require(response.response, "DetachObstacle rejected can")
    c.attached = False
    after = c.pose("can after detach")
    require(distance(after, before) < .001, "can jumped on detach")
    c.collisionfree(ARM_HOME, "released-can retreat goal")
    c.move(PLACE, "restore placement after retreat check")
    for attempt in (1, 2):
        response = c.call("SetQueryByControlName", SetControlQuery,
                          SetControlQuery.Request(control_names=ARM_NAMES, init=PLACE, goal=ARM_HOME))
        require(response.response, "release retreat query rejected")
        solved = c.call("Solve", Solve, Solve.Request())
        c.move(PLACE, "restore release posture after planner query", quiet=True)
        print(f"release retreat attempt {attempt}/2: solved={solved.is_solved}", flush=True)
        if solved.is_solved:
            break
    else:
        raise Blocked("post-release arm retreat failed after two 30-second attempts")
    path = c.call("GetPath", GetPath, GetPath.Request(only_controlled_joints=False)).response
    replay_arm_path(c, path, PLACE, ARM_HOME, "post-release arm retreat", delay=delay)
    c.move(ARM_HOME, "confirm post-release arm retreat", quiet=True)
    final = c.pose("final can after arm retreat")
    require(distance(final, TARGET) < .003 and distance(final, after) < .001,
            "released can moved or missed recycling target")
    final_pose = c.obstacle_pose()
    require(can_upright_error(final_pose) < .02, "released can tilted after retreat")
    final_orientation = pose_quaternion(final_pose)
    dot = min(1.0, abs(sum(a*b for a, b in zip(final_orientation, orientation))))
    require(2 * math.acos(dot) < .02, "released can orientation changed after retreat")
    print("PASS PLACE: can at recycling target, detached, arm retreated", flush=True)


def place(c, delay=0.0):
    for attempt in (1, 2):
        try:
            plan_place(c)
            print(f"PLACE planning attempt {attempt}/2 succeeded", flush=True)
            break
        except Blocked as exc:
            print(f"PLACE planning attempt {attempt}/2 failed: {exc}", flush=True)
    else:
        raise Blocked("PLACE RRTConnect failed after two planning attempts")
    execute_place(c, delay=delay)


def run(args):
    c = Client()
    try:
        prepare(c, args)
        pick_and_retreat(c, args.stage, delay=args.delay)
        if args.stage == "attach":
            return
        if args.stage == "retreat":
            return
        pause(args, "MOVE")
        navigate(c, args, replay=args.stage != "place")
        if args.stage == "navigate":
            return
        pause(args, "PLACE")
        place(c, delay=args.delay)
        print("PASS FULL TRANSFER" if args.stage == "full" else "PASS ISOLATED PLACE", flush=True)
    finally:
        c.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage", choices=("attach", "retreat", "navigate", "place", "full"),
                        default="full")
    parser.add_argument("--pause", action="store_true", help="wait for Enter between PICK, MOVE and PLACE")
    parser.add_argument("--visualize", action="store_true", help="start course Kautham RViz through the ROS service")
    parser.add_argument("--delay", type=float, default=0.0, help="seconds between real mobile path states")
    parser.add_argument("--playback", choices=("fast", "smooth"), default="smooth")
    parser.add_argument("--record", type=Path, help="exclusive CSV output path for loaded replay")
    options = parser.parse_args()
    if options.delay < 0:
        parser.error("--delay must be nonnegative")
    try:
        run(options)
    except Blocked as exc:
        print("BLOCKED: " + str(exc), file=sys.stderr, flush=True)
        sys.exit(2)
    except (RuntimeError, KeyboardInterrupt) as exc:
        print("FAIL: " + str(exc), file=sys.stderr, flush=True)
        sys.exit(1)
