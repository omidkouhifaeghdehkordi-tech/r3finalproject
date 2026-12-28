#!/usr/bin/env python3
"""Run and diagnose the real Kautham wineglass transfer through ROS services."""

import argparse
import math
import time
import xml.etree.ElementTree as ET

import numpy as np
import rclpy
from kautham_ros_interfaces.srv import (AttachObstacle2RobotLink, CheckCollision,
                                        DetachObstacle, KauthamRVIZ, ObsPos, OpenProblem)
from rclpy.qos import DurabilityPolicy, QoSProfile, ReliabilityPolicy
from rclpy.time import Time
from scipy.spatial.transform import Rotation
from tf2_msgs.msg import TFMessage
from tf2_ros import Buffer, TransformListener

from arm_path_runtime import replay_arm_path
from can_transfer_runtime import (arm_path, can_upright_error, check_gripper_transform,
                                  path_controls, pose_quaternion, replay_loaded_path,
                                  PlannerUnsolved)
from test_can1_attachment import Client, HOME, ROOT, SCENE, distance, require
from tiago_gripper_fk import TiagoGripperFK, relative_error

GLASS = "glass_1"
PICKUP_BASE = (.5, .37)
STORAGE_BASE = (.4, .5)
BASE_START = [(PICKUP_BASE[0] + 3) / 6, (PICKUP_BASE[1] + 3) / 6, 0.]
BASE_GOAL = [(STORAGE_BASE[0] + 3) / 6, (STORAGE_BASE[1] + 3) / 6, .25]
CAN_RECYCLING_BASE = [.75, .27, .25]
ARM_HOME = HOME + [1.0]
GLASS_GRASP = [.80629, .387205, 1., .52541, .737351, .702328, .279447, .667385]
GLASS_OPEN = GLASS_GRASP + [1.0]
GLASS_CLOSED = GLASS_GRASP + [.2]
GLASS_LIFT = [GLASS_GRASP[0] + .014285714] + GLASS_GRASP[1:] + [.2]
GLASS_RETREAT = HOME + [.2]
GLASS_PLACE = [.846263626, .430190558, .937187549, .674251161,
               .586564572, .703472373, .109181973, .877058755, .2]
GLASS_PLACE_OPEN = GLASS_PLACE[:-1] + [1.]
GLASS_TARGET = (.75, 1.2, .904)
EVIDENCE = ROOT / "docs/evidence/kautham/milestone8b"


class GlassTFProbe:
    """Compare Kautham's current object pose with its actual RViz root TF."""

    def __init__(self, client):
        self.latest = None
        self.buffer = Buffer()
        self.listener = TransformListener(self.buffer, client.node, spin_thread=False)
        qos = QoSProfile(depth=100, reliability=ReliabilityPolicy.RELIABLE,
                         durability=DurabilityPolicy.TRANSIENT_LOCAL)
        self.subscription = client.node.create_subscription(
            TFMessage, "/tf_static", self._on_tf, qos)

    def _on_tf(self, message):
        for transform in message.transforms:
            if transform.child_frame_id == "kthm_glass_1_base":
                self.latest = transform

    def snapshot(self, client, label):
        # The course wrapper publishes the root frame on /tf_static at 20 Hz.
        # Wait for a sample *stamped* after the last Kautham service operation;
        # a newly received transient-local sample can still be old.
        started = time.monotonic()
        started_ns = client.node.get_clock().now().nanoseconds
        tf_ns = -1
        gripper = None
        gripper_ns = -1
        while time.monotonic() - started < 1.5:
            rclpy.spin_once(client.node, timeout_sec=.06)
            if self.latest is not None:
                stamp = self.latest.header.stamp
                tf_ns = stamp.sec * 1_000_000_000 + stamp.nanosec
            if client.attached and client.grasp_relative is not None:
                try:
                    gripper = self.buffer.lookup_transform(
                        "kthm_world", "kthm_robot0_gripper_link", Time())
                except Exception:
                    gripper = None
                if gripper is not None:
                    stamp = gripper.header.stamp
                    gripper_ns = stamp.sec * 1_000_000_000 + stamp.nanosec
            if tf_ns >= started_ns and (not client.attached or
                                        gripper_ns >= started_ns):
                break
        require(self.latest is not None and tf_ns >= started_ns,
                f"no fresh glass RViz TF at {label}")
        actual = client.obstacle_pose()
        tf = self.latest.transform
        actual_p = (actual.position.x, actual.position.y, actual.position.z)
        tf_p = (tf.translation.x, tf.translation.y, tf.translation.z)
        actual_q = pose_quaternion(actual)
        tf_q = (tf.rotation.x, tf.rotation.y, tf.rotation.z, tf.rotation.w)
        dot = min(1., abs(sum(a*b for a, b in zip(actual_q, tf_q))))
        error_p, error_q = distance(actual_p, tf_p), 2 * math.acos(dot)
        print(f"TF_COMPARE {label}: parent={self.latest.header.frame_id} "
              f"child={self.latest.child_frame_id} "
              f"Kautham={actual_p} RVizTF={tf_p} "
              f"world_quaternion_xyzw={actual_q} "
              f"upright_tilt_rad={can_upright_error(actual):.8f} "
              f"tf_stamp_ns={tf_ns} "
              f"position_error={error_p:.8f}m rotation_error={error_q:.8f}rad",
              flush=True)
        if client.attached and client.grasp_relative is not None:
            if gripper is None or gripper_ns < started_ns:
                print(f"TF_RELATIVE {label}: gripper TF stale or unavailable "
                      f"(gripper_stamp_ns={gripper_ns}, sample_start_ns={started_ns})",
                      flush=True)
            else:
                def matrix(translation, rotation):
                    result = np.eye(4)
                    result[:3, :3] = Rotation.from_quat(
                        [rotation.x, rotation.y, rotation.z, rotation.w]).as_matrix()
                    result[:3, 3] = [translation.x, translation.y, translation.z]
                    return result
                relative = np.linalg.inv(matrix(gripper.transform.translation,
                                                gripper.transform.rotation)) @ matrix(
                                                    tf.translation, tf.rotation)
                drift_p, drift_q = relative_error(client.grasp_relative, relative)
                print(f"TF_RELATIVE {label}: gripper_parent={gripper.header.frame_id} "
                      f"gripper_stamp_ns={gripper_ns} "
                      f"relative_translation_error={drift_p:.8f}m "
                      f"relative_rotation_error={drift_q:.8f}rad", flush=True)
        require(self.latest.header.frame_id == "kthm_world",
                "glass RViz root TF has unexpected parent")
        return actual_p, error_p, error_q


def tf_snapshot(client, label):
    if getattr(client, "tf_probe", None) is not None:
        return client.tf_probe.snapshot(client, label)
    return None


def plan_arm_from_committed(client, start, goal, label):
    """Restore the verified robot state after Kautham's query-only Solve call.

    The installed planner can leave its last sampled configuration active,
    including an attached object's world pose, even when Solve fails.
    """
    try:
        return arm_path(client, start, goal, label)
    finally:
        restored = client.move(start, f"restore {label} start after planner query", quiet=True)
        if client.attached:
            check_gripper_transform(client, restored, client.obstacle_pose(),
                                    f"{label} restored start")
        tf_snapshot(client, f"restored {label} start after planner query")


def prepare(c, args):
    problem = SCENE / "problem_01_can1_west_gripper_partial_close.xml"
    response = c.call("OpenProblem", OpenProblem,
                      OpenProblem.Request(problem=str(problem), dir=[str(ROOT / "models")]))
    require(response.response, "Kautham rejected active glass scene")
    c.opened = True
    c.visualize = args.visualize
    c.playback_mode = getattr(args, "playback", "smooth")
    c.switch("controls/tiago_torso_arm_gripper_glass_pickup.cntr")
    c.fk = TiagoGripperFK()
    c.joint_names = c.path_dof_names()[7:]
    c.grasp_relative = None
    require(distance(c.pose("initial glass"), (1.3, .4, .9)) < .002,
            "glass source pose changed")
    c.planner_parameter("Range", ".1")
    c.planner_parameter("_Max Planning Time", "30")
    c.planner_parameter("_Simplify Solution", "0")
    if args.visualize:
        config = SCENE / "rviz/kautham_tiago_kitchen.rviz"
        response = c.call("visualizeRVIZ", KauthamRVIZ,
                          KauthamRVIZ.Request(rviz_config_file_path=str(config), rviz_freq=20),
                          timeout=120)
        require(response.entities_loaded_successfully,
                "Kautham RViz visualization could not load glass scene")
        print("RViz glass scene loaded through Kautham service", flush=True)
        if args.trace_rviz:
            c.tf_probe = GlassTFProbe(c)
            tf_snapshot(c, "initial scene")


def pick(c, args):
    before = c.pose("before approach")
    c.collisionfree(ARM_HOME, "glass home")
    c.collisionfree(GLASS_OPEN, "glass open grasp")
    c.collisionfree(GLASS_CLOSED, "glass partial closure")
    c.move(ARM_HOME, "set glass home")
    for attempt in range(1, 4):
        try:
            path = plan_arm_from_committed(c, ARM_HOME, GLASS_OPEN, "glass approach")
            print(f"glass approach planning succeeded on attempt {attempt}/3", flush=True)
            break
        except PlannerUnsolved as exc:
            print(f"glass approach planning attempt {attempt}/3 failed: {exc}", flush=True)
    else:
        raise RuntimeError("glass approach failed after three pre-motion plans")
    replay_arm_path(c, path, ARM_HOME, GLASS_OPEN, "glass approach",
                    allowed_stations=(PICKUP_BASE,), evidence_dir=EVIDENCE,
                    delay=args.delay)
    require(distance(c.pose("after approach"), before) < .001,
            "glass moved before attachment")
    open_state = c.move(GLASS_OPEN, "confirm open glass grasp", quiet=True)
    closed_state = c.move(GLASS_CLOSED, "partial glass closure")
    require(open_state.config[0].joints[-2] - closed_state.config[0].joints[-2] > .025,
            "glass finger closure was not applied")
    response = c.call("AttachObstacle2RobotLink", AttachObstacle2RobotLink,
                      AttachObstacle2RobotLink.Request(obstacle_name=GLASS,
                                                        robot_name="tiago",
                                                        robot_link_name="gripper_link"))
    require(response.response, "glass attachment rejected")
    c.attached = True
    require(distance(c.pose("after attach"), before) < .001,
            "glass jumped during attachment")
    check_gripper_transform(c, closed_state, c.obstacle_pose(), "glass attachment")
    tf_snapshot(c, "after attachment")
    c.collisionfree(GLASS_LIFT, "glass loaded lift goal")
    c.move(GLASS_CLOSED, "restore glass grasp after collision query")
    path = plan_arm_from_committed(c, GLASS_CLOSED, GLASS_LIFT, "glass loaded lift")
    replay_arm_path(c, path, GLASS_CLOSED, GLASS_LIFT, "glass loaded lift",
                    verify=check_gripper_transform,
                    allowed_stations=(PICKUP_BASE,), evidence_dir=EVIDENCE,
                    delay=args.delay)
    c.collisionfree(GLASS_RETREAT, "glass loaded retreat goal")
    c.move(GLASS_LIFT, "restore glass lift after collision query")
    for attempt, (planner_range, time_limit) in enumerate((('.1', '30'),
                                                          ('.05', '60'),
                                                          ('.1', '90')), start=1):
        c.planner_parameter("Range", planner_range)
        c.planner_parameter("_Max Planning Time", time_limit)
        try:
            path = plan_arm_from_committed(c, GLASS_LIFT, GLASS_RETREAT,
                                           "glass loaded retreat")
            print(f"glass loaded retreat plan succeeded on attempt {attempt}/3 "
                  f"(Range={planner_range}, time={time_limit}s)", flush=True)
            break
        except PlannerUnsolved as exc:
            print(f"glass loaded retreat plan attempt {attempt}/3 failed "
                  f"(Range={planner_range}, time={time_limit}s): {exc}", flush=True)
    else:
        raise RuntimeError("glass loaded retreat failed after three pre-motion plans")
    replay_arm_path(c, path, GLASS_LIFT, GLASS_RETREAT, "glass loaded retreat",
                    verify=check_gripper_transform,
                    allowed_stations=(PICKUP_BASE,), evidence_dir=EVIDENCE,
                    delay=args.delay)
    print("PICK GLASS PASS: approach, attachment, lift and full rigid retreat", flush=True)
    tf_snapshot(c, "after loaded arm retreat")


def move_to_storage(c, args):
    c.switch("controls/tiago_only_mobile.cntr")
    tf_snapshot(c, "after mobile control switch")
    c.planner_parameter("Range", ".1")
    c.planner_parameter("_Max Planning Time", "30")
    c.planner_parameter("_Simplify Solution", "0")
    c.collisionfree(BASE_START, "glass loaded base start")
    c.collisionfree(BASE_GOAL, "glass loaded base goal")
    c.move(BASE_START, "restore glass pickup base")
    root = ET.parse(SCENE / "problem_01_can1_west_gripper_partial_close.xml").getroot()
    limits = {e.get("name"): (float(e.get("min")), float(e.get("max")))
              for e in root.findall("./Robot/Limits")}
    names = ["tiago_x", "tiago_y", "tiago_rz"]
    for attempt in range(1, 4):
        states = c.plan(names, BASE_START, BASE_GOAL, "glass loaded route", get_path=True,
                        expected_base_start=PICKUP_BASE, expected_base_goal=STORAGE_BASE)
        invalid = None
        for i, state in enumerate(states):
            control = path_controls(state.v, limits["X"], limits["Y"])
            result = c.call("CheckCollision", CheckCollision,
                            CheckCollision.Request(config=control))
            if not result.response or not result.collisionfree:
                invalid = (i, result.msg)
                break
        c.move(BASE_START, "restore glass start after route preflight", quiet=True)
        if invalid is None:
            print(f"glass loaded path preflight PASS: {len(states)} states, attempt {attempt}/3",
                  flush=True)
            break
        print(f"glass loaded path rejected at state {invalid[0]}: {invalid[1]}", flush=True)
    else:
        raise RuntimeError("all three glass loaded routes contained a colliding state")
    replay_loaded_path(c, states, args, start_controls=BASE_START,
                       goal_controls=BASE_GOAL, evidence_dir=EVIDENCE)
    base = c.robot_pose()
    require(abs(base[0] - STORAGE_BASE[0]) < .003 and
            abs(base[1] - STORAGE_BASE[1]) < .003,
            "glass loaded base missed sink-side station")
    print("MOVE GLASS PASS: loaded path replayed to sink-side station", flush=True)
    tf_snapshot(c, "after loaded base replay")


def plan_place(c, attempts=((".1", "30"), (".05", "60"), (".1", "90"))):
    """Plan from the checked storage-home state; never retry after motion."""
    c.switch("controls/tiago_torso_arm_gripper_glass_storage.cntr")
    tf_snapshot(c, "after storage arm control switch")
    c.planner_parameter("Range", ".1")
    c.planner_parameter("_Max Planning Time", "30")
    c.planner_parameter("_Simplify Solution", "0")
    c.collisionfree(GLASS_RETREAT, "glass place arm home")
    tf_snapshot(c, "after arm-home collision query")
    c.collisionfree(GLASS_PLACE, "glass attached place goal")
    tf_snapshot(c, "after attached goal collision query")
    restored = c.move(GLASS_RETREAT, "restore glass place home")
    check_gripper_transform(c, restored, c.obstacle_pose(), "glass place planning start")
    tf_snapshot(c, "after restoring arm home")
    for attempt, (planner_range, time_limit) in enumerate(attempts, start=1):
        c.planner_parameter("Range", planner_range)
        c.planner_parameter("_Max Planning Time", time_limit)
        try:
            path = plan_arm_from_committed(c, GLASS_RETREAT, GLASS_PLACE,
                                           "glass attached placement")
            print(f"glass placement plan succeeded on attempt {attempt}/{len(attempts)} "
                  f"(Range={planner_range}, time={time_limit}s)", flush=True)
            break
        except PlannerUnsolved as exc:
            print(f"glass placement plan attempt {attempt}/{len(attempts)} failed "
                  f"(Range={planner_range}, time={time_limit}s): {exc}", flush=True)
    else:
        raise RuntimeError(f"glass placement failed after {len(attempts)} pre-motion plans")
    return path


def place(c, args, planned_path=None):
    path = planned_path if planned_path is not None else plan_place(c)
    replay_arm_path(c, path, GLASS_RETREAT, GLASS_PLACE, "glass attached placement",
                    verify=check_gripper_transform,
                    allowed_stations=(STORAGE_BASE,), evidence_dir=EVIDENCE,
                    delay=args.delay)
    state = c.move(GLASS_PLACE, "confirm glass placement", quiet=True)
    check_gripper_transform(c, state, c.obstacle_pose(), "glass placement goal")
    before = c.pose("glass before detach")
    require(distance(before, GLASS_TARGET) < .003,
            f"glass misses sink tray target by {distance(before, GLASS_TARGET):.4f} m")
    original_pose = c.obstacle_pose()
    tilt = can_upright_error(original_pose)
    require(tilt < .02, "glass is not upright at storage")
    original_q = pose_quaternion(original_pose)
    print(f"glass placement quaternion={original_q}; upright tilt={tilt:.8f} rad",
          flush=True)
    response = c.call("DetachObstacle", DetachObstacle,
                      DetachObstacle.Request(obstacle_name=GLASS))
    require(response.response, "glass detach rejected")
    c.attached = False
    after = c.pose("glass after detach")
    require(distance(before, after) < .001, "glass jumped on detach")
    tf_snapshot(c, "after detachment")
    c.collisionfree(GLASS_PLACE_OPEN, "glass release open fingers")
    c.move(GLASS_PLACE_OPEN, "open fingers after glass detach")
    c.collisionfree(ARM_HOME, "glass postrelease retreat goal")
    c.move(GLASS_PLACE_OPEN, "restore glass release before retreat")
    for attempt in range(1, 3):
        try:
            path = plan_arm_from_committed(c, GLASS_PLACE_OPEN, ARM_HOME,
                                           "glass postrelease retreat")
            print(f"glass retreat plan succeeded on attempt {attempt}/2", flush=True)
            break
        except PlannerUnsolved as exc:
            print(f"glass retreat plan attempt {attempt}/2 failed: {exc}", flush=True)
    else:
        raise RuntimeError("glass postrelease retreat failed after two plans")
    replay_arm_path(c, path, GLASS_PLACE_OPEN, ARM_HOME, "glass postrelease retreat",
                    allowed_stations=(STORAGE_BASE,), evidence_dir=EVIDENCE,
                    delay=args.delay)
    final = c.pose("glass final")
    require(distance(final, GLASS_TARGET) < .003 and distance(final, after) < .001,
            "glass moved after release or missed sink tray target")
    final_pose = c.obstacle_pose()
    require(can_upright_error(final_pose) < .02, "stored glass tilted after retreat")
    final_q = pose_quaternion(final_pose)
    dot = min(1., abs(sum(a*b for a, b in zip(original_q, final_q))))
    require(2 * math.acos(dot) < .02, "glass orientation changed after release")
    print(f"glass final quaternion={final_q}; upright tilt="
          f"{can_upright_error(final_pose):.8f} rad", flush=True)
    print("GLASS TRANSFER PASS: detached upright in blue sink tray, arm retreated", flush=True)
    tf_snapshot(c, "after postrelease retreat")


def probe_problem2_return(c):
    """Test the empty-hand return leg from a clearly seeded post-can state."""
    c.switch("controls/tiago_torso_arm_gripper_recycling.cntr")
    c.collisionfree(ARM_HOME, "seeded can-task final arm")
    c.move(ARM_HOME, "seeded can-task final robot")
    request = ObsPos.Request(obsname="cokecan_1")
    request.set_pose.position.x = 1.47
    request.set_pose.position.y = -.58
    request.set_pose.position.z = .91
    request.set_pose.orientation.z = math.sqrt(.5)
    request.set_pose.orientation.w = math.sqrt(.5)
    result = c.call("SetObstaclePos", ObsPos, request)
    require(result.response, "could not seed final can obstacle for transition probe")
    initial_can = c.call("GetObstaclePos", ObsPos,
                         ObsPos.Request(obsname="cokecan_1")).get_pose.position
    require(distance((initial_can.x, initial_can.y, initial_can.z),
                     (1.47, -.58, .91)) < .002, "seeded can pose rejected")
    c.switch("controls/tiago_only_mobile.cntr")
    c.planner_parameter("Range", ".1")
    c.planner_parameter("_Simplify Solution", "0")
    c.collisionfree(CAN_RECYCLING_BASE, "return start")
    c.collisionfree(BASE_START, "glass pickup base goal")
    c.move(CAN_RECYCLING_BASE, "restore return start")
    names = ["tiago_x", "tiago_y", "tiago_rz"]
    root = ET.parse(SCENE / "problem_01_can1_west_gripper_partial_close.xml").getroot()
    limits = {e.get("name"): (float(e.get("min")), float(e.get("max")))
              for e in root.findall("./Robot/Limits")}
    states = c.plan(names, CAN_RECYCLING_BASE, BASE_START, "Problem 2 empty return",
                    get_path=True, expected_base_start=(1.5, -1.38),
                    expected_base_goal=PICKUP_BASE)
    controls = [path_controls(state.v, limits["X"], limits["Y"]) for state in states]
    for index, control in enumerate(controls):
        result = c.call("CheckCollision", CheckCollision,
                        CheckCollision.Request(config=control))
        require(result.response and result.collisionfree,
                f"Problem 2 return waypoint {index} collides: {result.msg}")
    c.move(CAN_RECYCLING_BASE, "restore seeded return start", quiet=True)
    for index, control in enumerate(controls):
        c.move(control, f"Problem 2 return state {index}", quiet=True)
        pose = c.call("GetObstaclePos", ObsPos,
                      ObsPos.Request(obsname="cokecan_1")).get_pose.position
        require(distance((pose.x, pose.y, pose.z), (1.47, -.58, .91)) < .002,
                f"seeded can moved during empty return state {index}")
    base = c.robot_pose()
    require(abs(base[0] - PICKUP_BASE[0]) < .003 and
            abs(base[1] - PICKUP_BASE[1]) < .003,
            "Problem 2 return missed glass pickup station")
    print(f"SEEDED PROBLEM 2 RETURN PASS: {len(states)} empty-hand states; "
          "can remained at recycling. This starts from a seeded post-can state, "
          "not a combined seven-action execution.", flush=True)


def probe_collision_visualization(c):
    """Show whether a collision query moves attached geometry and its RViz TF."""
    c.move(GLASS_OPEN, "diagnostic grasp robot state")
    closed = c.move(GLASS_CLOSED, "diagnostic partial finger closure")
    response = c.call("AttachObstacle2RobotLink", AttachObstacle2RobotLink,
                      AttachObstacle2RobotLink.Request(obstacle_name=GLASS,
                                                        robot_name="tiago",
                                                        robot_link_name="gripper_link"))
    require(response.response, "diagnostic glass attachment rejected")
    c.attached = True
    check_gripper_transform(c, closed, c.obstacle_pose(), "diagnostic attachment")
    before, _, _ = tf_snapshot(c, "diagnostic attached grasp")
    c.collisionfree(GLASS_RETREAT, "diagnostic future retreat query")
    during, _, _ = tf_snapshot(c, "diagnostic after collision query")
    restored = c.move(GLASS_CLOSED, "restore diagnostic grasp")
    check_gripper_transform(c, restored, c.obstacle_pose(), "diagnostic restoration")
    after, _, _ = tf_snapshot(c, "diagnostic restored grasp")
    print(f"POSE_PROBE query displacement={distance(before, during):.6f}m; "
          f"restoration error={distance(before, after):.6f}m. "
          "The robot was set directly to a grasp state for this diagnostic only; "
          "this is not a task-execution result.", flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--stage", choices=["pick", "move", "full", "transition", "pose-probe"],
                        default="pick")
    parser.add_argument("--delay", type=float, default=0.)
    parser.add_argument("--playback", choices=("fast", "smooth"), default="smooth")
    parser.add_argument("--visualize", action="store_true")
    parser.add_argument("--trace-rviz", action="store_true",
                        help="compare Kautham glass world pose with published RViz TF at stage boundaries")
    parser.set_defaults(record=None)
    args = parser.parse_args()
    if args.trace_rviz and not args.visualize:
        parser.error("--trace-rviz requires --visualize")
    if args.stage == "pose-probe" and not args.trace_rviz:
        parser.error("pose-probe requires --visualize --trace-rviz")
    c = Client(object_id=GLASS)
    try:
        prepare(c, args)
        if args.stage == "pose-probe":
            probe_collision_visualization(c)
        elif args.stage == "transition":
            probe_problem2_return(c)
        else:
            pick(c, args)
            if args.stage in ("move", "full"):
                move_to_storage(c, args)
            if args.stage == "full":
                place(c, args)
    finally:
        c.close()


if __name__ == "__main__":
    main()
