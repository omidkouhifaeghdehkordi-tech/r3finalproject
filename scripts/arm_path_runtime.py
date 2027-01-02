#!/usr/bin/env python3
"""Convert and replay Kautham's actual full-state arm path through ROS services."""

import csv
from datetime import datetime, timezone
import math
import os
import statistics
import time

from kautham_ros_interfaces.srv import CheckCollision

from test_can1_attachment import ARM_NAMES, ROOT, require


class MotionPacer:
    """Keep visible state changes near a fixed period, including ROS call time."""

    def __init__(self, delay, visualize=False):
        self.period = max(delay, .05) if visualize else delay
        self.previous = None

    def wait(self):
        if self.previous is not None and self.period:
            remaining = self.previous + self.period - time.perf_counter()
            if remaining > 0:
                time.sleep(remaining)

    def moved(self):
        self.previous = time.perf_counter()


def spaced_arm_controls(controls, max_step=.012):
    """Interpolate the planner polyline without moving its start or goal."""
    result = [controls[0]]
    for previous, current in zip(controls, controls[1:]):
        divisions = max(1, math.ceil(max(abs(a-b) for a, b in zip(previous, current)) / max_step))
        for index in range(1, divisions + 1):
            fraction = index / divisions
            result.append([a + fraction * (b-a) for a, b in zip(previous, current)])
    result[-1] = controls[-1]
    return result


def thinned_arm_controls(controls, step):
    """Drop states nearer than step to the last kept one. Start and goal stay.

    With a small Range the planner returns states only .001 apart, and showing all of
    them would make a short motion slow.
    """
    kept = [controls[0]]
    for previous, current in zip(controls, controls[1:]):
        if previous is not kept[-1] and max(abs(a-b) for a, b in zip(current, kept[-1])) > step:
            kept.append(previous)
    return kept + [controls[-1]]


def spaced_base_controls(controls, max_step):
    """The same for (x, y, yaw). Yaw 0 equals yaw 1, and the base turns the short way."""
    unwrapped = [list(controls[0])]
    for x, y, yaw in controls[1:]:
        previous = unwrapped[-1][2]
        unwrapped.append([x, y, previous + (yaw - previous + .5) % 1. - .5])
    return [[x, y, yaw % 1.] for x, y, yaw in spaced_arm_controls(unwrapped, max_step)]


def validated_arm_controls(client, controls, label, verify):
    candidate = spaced_arm_controls(controls)
    if len(candidate) == len(controls):
        return controls
    valid = True
    try:
        for index, control in enumerate(candidate):
            response = client.call("CheckCollision", CheckCollision,
                                   CheckCollision.Request(config=control))
            if not response.response or not response.collisionfree:
                print(f"MOTION FALLBACK {label}: interpolated state {index}/{len(candidate)} "
                      f"collides: {response.msg}", flush=True)
                valid = False
                break
    finally:
        restored = client.move(controls[0], f"restore {label} after interpolation preflight", quiet=True)
        if verify is not None:
            verify(client, restored, client.obstacle_pose(), f"{label} restored start")
    if not valid:
        return controls
    print(f"MOTION SPACING {label}: {len(controls)} planner states -> "
          f"{len(candidate)} validated replay states; max normalized joint step .012", flush=True)
    return candidate


def replay_arm_path(client, path, start, goal, label, verify=None, delay=0.0,
                    allowed_stations=None, evidence_dir=None, checked=False, step=.012):
    """Follow a path. With checked=True its interpolated states passed a check when planned.

    A checked path is then shown in steps of about the given size.
    """
    names = client.path_dof_names()
    require(names[:7] == ["x", "y", "z", "qx", "qy", "qz", "qw"],
            "unexpected full-state path DOF ordering")
    require(len(path) >= 2 and all(len(state.v) == len(names) for state in path),
            label + " has empty or malformed full-state path")
    controls = []
    for state in path:
        values = dict(zip(names, state.v))
        base = (values["x"], values["y"])
        stations = allowed_stations or ((.3, -.03), (1.5, -1.38))
        require(min(abs(base[0] - x) + abs(base[1] - y)
                    for x, y in stations) < .004,
                label + " path left its fixed base station")
        require(abs(values["gripper_left_finger_joint"] - values["gripper_right_finger_joint"]) < 1e-5,
                label + " path has uncoupled gripper fingers")
        row = []
        for name in ARM_NAMES:
            joint = "gripper_left_finger_joint" if name == "gripper_finger_joint" else name
            low, high = client.fk.limits[joint]
            normalized = (values[joint] - low) / (high - low)
            require(-1e-4 <= normalized <= 1.0001, f"{label}: {name} outside limits")
            row.append(normalized)
        controls.append(row)
    require(max(abs(a-b) for a, b in zip(controls[0], start)) < .002,
            label + " path start differs from query")
    require(max(abs(a-b) for a, b in zip(controls[-1], goal)) < .002,
            label + " path goal differs from query")

    increments = [max(abs(a-b) for a, b in zip(previous, current))
                  for previous, current in zip(controls, controls[1:])]
    print(f"MOTION PLANNER {label}: {len(controls)} arm states; normalized joint "
          f"step median={statistics.median(increments):.6f} "
          f"max={max(increments):.6f} sum={sum(increments):.6f}", flush=True)
    smooth = getattr(client, "playback_mode", "smooth") == "smooth"
    if checked:
        playback = thinned_arm_controls(spaced_arm_controls(controls) if smooth else controls, step)
    else:
        playback = validated_arm_controls(client, controls, label, verify) if smooth else controls
    replay_increments = [max(abs(a-b) for a, b in zip(previous, current))
                         for previous, current in zip(playback, playback[1:])]
    print(f"MOTION REPLAY {label}: {len(playback)} states; normalized joint "
          f"step median={statistics.median(replay_increments):.6f} "
          f"max={max(replay_increments):.6f} sum={sum(replay_increments):.6f}", flush=True)

    evidence = evidence_dir or ROOT / "docs/evidence/kautham/milestone6b"
    evidence.mkdir(parents=True, exist_ok=True)
    out = evidence / (label.replace(" ", "_") + "_" +
                      datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S.%fZ") +
                      f"_{os.getpid()}.csv")
    max_translation = max_angle = 0.0
    pacer = MotionPacer(delay, getattr(client, "visualize", False) and smooth)
    intervals = []
    previous_move_time = None
    started = time.perf_counter()
    with out.open("x", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(["index", "object_x", "object_y", "object_z", "local_translation_error_m",
                         "local_rotation_error_rad", "collisionfree"])
        for index, control in enumerate(playback):
            pacer.wait()
            collision = client.call("CheckCollision", CheckCollision,
                                    CheckCollision.Request(config=control))
            require(collision.response and collision.collisionfree,
                    f"{label} state {index}/{len(playback)} collides: {collision.msg}")
            state = client.move(control, f"{label} state {index}", quiet=True)
            pacer.moved()
            now = time.perf_counter()
            if previous_move_time is not None:
                intervals.append(now - previous_move_time)
            previous_move_time = now
            observed = dict(zip(client.joint_names, state.config[0].joints))
            required_joints = ["torso_lift_joint"] + [f"arm_{i}_joint" for i in range(1, 8)]
            expected = {name: client.fk.limits[name][0] + control[ARM_NAMES.index(name)] *
                        (client.fk.limits[name][1] - client.fk.limits[name][0])
                        for name in required_joints}
            require(all(abs(observed[name] - expected[name]) < 2e-4 for name in required_joints),
                    f"{label} state {index} differs from planner joints")
            pose = client.obstacle_pose()
            translation = angle = 0.0
            if verify is not None:
                translation, angle = verify(
                    client, state, pose, f"{label} state {index}/{len(playback)}")
            writer.writerow([index, pose.position.x, pose.position.y, pose.position.z,
                             translation, angle, 1])
            max_translation = max(max_translation, translation)
            max_angle = max(max_angle, angle)
            if index % 100 == 0 or index == len(playback) - 1:
                print(f"{label}: replay {index+1}/{len(playback)}; local error "
                      f"{translation:.6f} m / {angle:.6f} rad", flush=True)
    print(f"PASS {label}: {len(playback)} validated replay states; max local error "
          f"{max_translation:.6f} m / {max_angle:.6f} rad; evidence {out}", flush=True)
    print(f"MOTION TIMING {label}: elapsed={time.perf_counter()-started:.3f}s "
          f"move interval median={statistics.median(intervals):.4f}s "
          f"max={max(intervals):.4f}s", flush=True)
    return out
