"""Open and close things with a handle: the drawer of the dishwasher and the door of the fridge.

When the hand holds a handle, it can only go where the handle goes: along a line or a circle. A
planner that tries random arm poses never finds such a path, because nearly every random pose
lets go of the handle. So this path is computed: small steps along the way of the handle, and for
each step the arm pose by inverse kinematics, starting from the pose before. Kautham then checks
every state for collisions, with the drawer or door where it will be at that moment. Only the way
from arm home to the handle and back is planned with RRTConnect, like every other arm motion.

Kautham knows no joints between obstacles. So the program moves the drawer together with the
hand, and checks in every state that the handle is still between the fingers.
"""

import csv
from dataclasses import dataclass
from datetime import datetime, timezone
import math
import os
from pathlib import Path
import time

from geometry_msgs.msg import Pose
from kautham_ros_interfaces.srv import CheckCollision, ObsPos
import numpy as np
from scipy.optimize import least_squares
from scipy.spatial.transform import Rotation

from arm_path_runtime import MotionPacer, spaced_arm_controls, thinned_arm_controls
from can_transfer_runtime import ARM_HOME, PlannerUnsolved, pose_position, yaw
from sorting_motions import ARM_CHECK_STEP, REPLAY_STEP, STATIONS
from test_can1_attachment import ARM_NAMES, ROOT, distance, require
from tiago_gripper_fk import pose_matrix, values

GRIP = np.array([0., 0., -.195])  # between the finger pads, seen from gripper_link; the fingers point along -z
ARM = ARM_NAMES[:-1]  # torso and arm, without the fingers
OPEN, ON_HANDLE = 1., .2  # finger positions, as a share of their range. At .15 they would press into the bar
BASE_HEIGHT = .0055  # m, of Tiago's base link above the floor in our scenes
# m that the open hand goes straight back before the arm turns away. At the open door of the fridge
# the arm is folded, and has less room: there it goes back as far as it can.
AWAY, LEAST_AWAY = .12, .05
HAND_ERROR = .003  # m that the handle may be away from the middle of the fingers
LARGEST_STEP = .10  # of a joint's range, between two states on the way of the handle
COARSE = .02  # m that the handle moves between two arm poses that decide the whole way
EDGE = .01  # of a joint's range that stays free at both ends


@dataclass(frozen=True)
class Appliance:
    """A moving part and its handle. Positions in metres, seen from the origin of its model."""
    name: str
    part: str          # the obstacle in Kautham that moves
    closed_at: tuple   # where its origin is when it is closed
    slides: tuple      # direction of a drawer, or None
    turns: float       # a door: +1 to the left, -1 to the right, seen from above
    opening: float     # how far it is opened, in m or rad
    handle: tuple      # middle of the grip on the handle
    bar: tuple         # direction of the bar that the hand holds
    station: str       # where Tiago stands
    controls: str      # arm and fingers, with the base at the station
    open_controls: str  # the same with the fingers always open
    grasp: list        # the arm at the closed handle, found once with inverse kinematics
    evidence: Path
    open_via: tuple = ()  # arm poses on the way from the handle to arm home, while it is open

    def pose(self, opening):
        """Position and yaw of the moving part."""
        if self.slides:
            return tuple(np.add(self.closed_at, np.multiply(self.slides, opening))), 0.
        return self.closed_at, self.turns * opening

    def handle_at(self, opening):
        """The middle of the grip and the direction of the bar, in the world."""
        position, angle = self.pose(opening)
        turn = np.array([[math.cos(angle), -math.sin(angle), 0.], [math.sin(angle), math.cos(angle), 0.], [0., 0., 1.]])
        return position + turn @ self.handle, turn @ self.bar

    def way(self, opening):
        """Metres that the handle has moved."""
        return opening if self.slides else opening * math.hypot(*self.handle[:2])


APPLIANCES = {
    "dishwasher": Appliance(
        name="dishwasher", part="dishwasher", closed_at=(.734, .932, 0.), slides=(0., -1., 0.), turns=0.,
        # 28 cm: then the rack is in front of the counter, and Tiago can still pass.
        opening=.28, handle=(0., -.045, .74), bar=(1., 0., 0.), station="dishwasher_front",
        controls="controls/tiago_torso_arm_gripper_dishwasher_front.cntr",
        open_controls="controls/tiago_torso_arm_open_gripper_dishwasher_front.cntr",
        grasp=[.81103, .26552, .61452, .56509, .57943, .66528, .725, .84657],
        evidence=ROOT / "docs/evidence/kautham/dishwasher"),
    "fridge": Appliance(
        name="fridge", part="fridge_door", closed_at=(-.735, -1.553, 0.), slides=None, turns=-1.,
        opening=math.radians(80), handle=(.0575, .586, .9), bar=(0., 0., 1.), station="fridge_front",
        controls="controls/tiago_torso_arm_gripper_fridge_front.cntr",
        open_controls="controls/tiago_torso_arm_open_gripper_fridge_front.cntr",
        grasp=[.50231, .09059, .66154, .88959, .36778, .83581, .62881, .77105],
        evidence=ROOT / "docs/evidence/kautham/fridge",
        open_via=([.3458, .5372, .4059, .5944, .5241, .7071, .3304, .644],
                  [.1551, .1789, .0327, .3204, .5822, .415, .6428, .5642])),
}


class ArmReach:
    """Inverse kinematics of Tiago's torso and arm, from a known arm pose to one nearby."""

    def __init__(self, fk, station):
        base = Pose()
        x, y, angle = STATIONS[station]
        base.position.x, base.position.y, base.position.z = x, y, BASE_HEIGHT
        base.orientation.z, base.orientation.w = math.sin(angle / 2), math.cos(angle / 2)
        self.low, self.high = np.array([fk.limits[name] for name in ARM]).T
        # The same chain as in TiagoGripperFK, with everything that never changes computed once:
        # the solver needs the hand position about a hundred times for every state.
        self.start, self.joints = pose_matrix(base), []
        for joint in fk.chain:
            fixed = np.eye(4)
            if (origin := joint.find("origin")) is not None:
                fixed[:3, :3] = Rotation.from_euler("xyz", values(origin, "rpy", "0 0 0")).as_matrix()
                fixed[:3, 3] = values(origin, "xyz", "0 0 0")
            moves = joint.get("name") in ARM
            axis = np.array(values(joint.find("axis"), "xyz", "1 0 0")) if moves else None
            cross = np.cross(np.eye(3), axis) if moves else None
            self.joints.append((fixed, joint.get("type") if moves else "fixed", axis, cross))

    def hand(self, controls):
        """Position of the grip point and the axes of the hand."""
        positions, matrix = iter(self.low + np.asarray(controls) * (self.high - self.low)), self.start
        for fixed, kind, axis, cross in self.joints:
            matrix = matrix @ fixed
            if kind == "prismatic":
                matrix = matrix.copy()
                matrix[:3, 3] += matrix[:3, :3] @ axis * next(positions)
            elif kind != "fixed":  # Rodrigues' formula; the axes of Tiago have length 1
                angle = next(positions)
                turn = np.eye(3) + math.sin(angle) * cross + (1 - math.cos(angle)) * cross @ cross
                matrix = matrix.copy()
                matrix[:3, :3] = matrix[:3, :3] @ turn
        return matrix[:3, 3] + matrix[:3, :3] @ GRIP, matrix[:3, :3]

    def solve(self, start, point, bar, fingers=None):
        """The arm pose near `start` with `point` between the fingers and the bar across the hand.

        The hand may still turn around the bar, unless the direction of the fingers is given.
        Without other needs the joints stay where they are, and away from their limits.
        """
        start = np.asarray(start)

        def errors(controls):
            position, axes = self.hand(controls)
            parts = [10 * (position - point), 3 * np.cross(axes[:, 1], bar),
                     .05 * (controls - start), .005 * (2 * controls - 1) ** 3]
            return np.concatenate(parts + ([3 * (-axes[:, 2] - fingers)] if fingers is not None else []))

        found = least_squares(errors, np.clip(start, EDGE + 1e-4, 1 - EDGE - 1e-4), bounds=(EDGE, 1 - EDGE)).x
        position, axes = self.hand(found)
        if distance(position, point) > .002 or np.linalg.norm(np.cross(axes[:, 1], bar)) > .02:
            raise PlannerUnsolved(f"the hand does not reach ({', '.join(f'{x:.2f}' for x in point)})")
        if max(abs(found - start)) > LARGEST_STEP:
            raise PlannerUnsolved("the arm would have to jump to follow the handle")
        return found.tolist()


class ApplianceMotions:
    """The same split as in SortingMotions: a plan step never moves the robot."""

    def __init__(self, motions):
        self.m, self.c, self.args = motions, motions.c, motions.args
        self.opening = dict.fromkeys(APPLIANCES, 0.)
        self.inside = {}  # {object that stands in a drawer and moves with it: (drawer, opening when it came in)}
        self.held = None  # the appliance whose handle is in the hand
        self.arm = None  # where the arm is, while it is at a handle
        self.paths = {}

    # --- state ---------------------------------------------------------------

    def measured(self, name):
        """How far it is open, from the pose of the moving part in Kautham."""
        a = APPLIANCES[name]
        result = self.c.call("GetObstaclePos", ObsPos, ObsPos.Request(obsname=a.part))
        require(result.response, f"{a.part} pose unavailable")
        if a.slides:
            return float(np.dot(np.subtract(pose_position(result.get_pose), a.closed_at), a.slides))
        turn = result.get_pose.orientation
        return a.turns * yaw((turn.x, turn.y, turn.z, turn.w))

    def is_open(self, name):
        return abs(self.measured(name) - APPLIANCES[name].opening) < .005

    def is_closed(self, name):
        return abs(self.measured(name)) < .005

    def shift(self, obj):
        """How far an object has moved with its drawer since it was put there."""
        if obj not in self.inside:
            return (0., 0., 0.)
        name, then = self.inside[obj]
        return tuple(np.multiply(APPLIANCES[name].slides, self.opening[name] - then))

    def set(self, name, opening):
        """Move the drawer or door, and what stands in it, to an opening."""
        a, before = APPLIANCES[name], self.opening[name]
        position, angle = a.pose(opening)
        request = ObsPos.Request(obsname=a.part)
        self._send(request, position, (0., 0., math.sin(angle / 2), math.cos(angle / 2)))
        for obj in (obj for obj, (drawer, _) in self.inside.items() if drawer == name):
            pose = self.c.call("GetObstaclePos", ObsPos, ObsPos.Request(obsname=obj)).get_pose
            self._send(ObsPos.Request(obsname=obj, set_pose=pose),
                       np.add(pose_position(pose), np.multiply(a.slides, opening - before)))
        self.opening[name] = opening

    def _send(self, request, position, turn=None):
        pose = request.set_pose
        pose.position.x, pose.position.y, pose.position.z = map(float, position)
        if turn:
            pose.orientation.x, pose.orientation.y, pose.orientation.z, pose.orientation.w = turn
        require(self.c.call("SetObstaclePos", ObsPos, request).response, f"could not move {request.obsname}")

    def holds(self, name):
        """Is the handle between the closed fingers? Measured from the joints and the moving part."""
        return self.held == name and self._error(name, self.arm) < HAND_ERROR

    def _error(self, name, arm):
        a = APPLIANCES[name]
        return distance(ArmReach(self.c.fk, a.station).hand(arm)[0], a.handle_at(self.opening[name])[0])

    # --- planning ------------------------------------------------------------

    def _way_of_handle(self, a, step):
        """[(opening, arm pose)] from closed to open, in steps of the given length. Closing is the way back.

        First in steps of 2 cm, each from the pose before, and the first from the known one. The
        finer steps lie between these poses. So the arm always moves in the same way.
        """
        reach, length, arm = ArmReach(self.c.fk, a.station), a.way(a.opening), a.grasp
        openings, coarse = np.linspace(0., a.opening, math.ceil(length / COARSE) + 1), []
        for opening in openings:
            arm = reach.solve(arm, *a.handle_at(opening))
            coarse.append(arm)
        way = []
        for place in np.linspace(0, len(coarse) - 1, math.ceil(length / step) + 1):
            before = min(int(place), max(0, len(coarse) - 2))
            nearby = coarse[before] + (place - before) * np.subtract(coarse[min(before + 1, len(coarse) - 1)], coarse[before])
            opening = float(np.interp(place, range(len(coarse)), openings))
            way.append((opening, reach.solve(nearby, *a.handle_at(opening))))
        return way

    def _away(self, a, arm, opening, label):
        """The open hand goes straight back from the handle, against the direction of its fingers."""
        reach = ArmReach(self.c.fk, a.station)
        fingers, (point, bar) = -reach.hand(arm)[1][:, 2], a.handle_at(opening)
        parts, trouble = [[[*arm, OPEN]]], None  # the start, then the states of every centimetre
        for back in np.arange(.01, AWAY + .001, .01):
            try:
                there = [*reach.solve(parts[-1][-1][:-1], point - back * fingers, bar, fingers), OPEN]
                parts.append(spaced_arm_controls([parts[-1][-1], there], ARM_CHECK_STEP)[1:])
                trouble = next(filter(None, map(self._touches, parts[-1])), None)
            except PlannerUnsolved as error:
                trouble = str(error)
            if trouble:
                break
        if trouble:  # leave a centimetre of room before it
            parts = parts[:round(100 * back) - 1]
        room = len(parts) - 1
        if room < round(100 * LEAST_AWAY):
            raise PlannerUnsolved(f"{label}: only {room} cm are free; {trouble}")
        print(f"{label}: {room} cm straight, touching nothing{f'; then {trouble}' if trouble else ''}", flush=True)
        return [state for part in parts for state in part]

    def _touches(self, controls):
        """What Tiago would touch in this pose, or None."""
        result = self.c.call("CheckCollision", CheckCollision, CheckCollision.Request(config=controls))
        return None if result.response and result.collisionfree else " ".join(result.msg.split()) or "no answer"

    def _free(self, a, start, goal, label, settings, via=()):
        """An ordinary arm motion with the open hand, past `via`, as the states that are shown."""
        poses, states = [start[:-1], *via, goal[:-1]], []
        self.c.switch(a.open_controls)
        try:
            for leg, (here, there) in enumerate(zip(poses, poses[1:]), 1):
                path = self.m._plan_arm(list(here), list(there), f"{label} leg {leg}/{len(poses) - 1}" if via else label,
                                        settings, names=ARM)
                part = spaced_arm_controls(self.m._arm_controls(path))
                states += part[1:] if states else part
            return states
        finally:
            self.c.switch(a.controls)
            self.m._restore(start, f"restore {label} start after planning")

    def plan(self, motion, name, settings):
        """`settings`: planner, range and time limit. For the way of the handle the range is its step."""
        a = APPLIANCES[name]
        self.paths.pop(motion, None)
        self.c.switch(a.controls)
        path = {"reach_handle": self._plan_reach, "move_handle": self._plan_move,
                "leave_handle": self._plan_leave}[motion](a, settings)
        self.paths[motion] = path
        print(f"PLAN PASS {motion}: {len(path)} states; planner={settings[0]} range={settings[1]} "
              f"max_time={settings[2]}s", flush=True)

    def _plan_reach(self, a, settings):
        opening = self.opening[a.name]
        arm = self._way_of_handle(a, COARSE)[-1 if opening else 0][1]
        away = self._away(a, arm, opening, f"{a.name} last centimetres to the handle")
        self.c.collisionfree([*arm, ON_HANDLE], f"{a.name} fingers on the handle")
        self.m._restore(ARM_HOME, "restore arm home")
        free = self._free(a, ARM_HOME, away[-1], f"{a.name} way to the handle", settings,
                          a.open_via[::-1] if opening else ())
        return free + away[::-1][1:]

    def _plan_move(self, a, settings):
        require(self.held == a.name, f"the handle of {a.name} is not in the hand")
        opening, here = self.opening[a.name], self.arm
        way = self._way_of_handle(a, float(settings[1]))[::-1 if opening else 1]
        require(max(map(abs, np.subtract(way[0][1], here))) < .002, "the way does not start at the hand")
        try:
            for index, (at, arm) in enumerate(way):
                self.set(a.name, at)
                touched = self._touches([*arm, ON_HANDLE])
                if touched:
                    raise PlannerUnsolved(f"moving the {a.name} touches something at state {index}/{len(way)}: {touched}")
        finally:
            self.set(a.name, opening)
            self.m._restore([*here, ON_HANDLE], "restore the hand on the handle")
        print(f"{a.name}: the hand follows the handle {a.way(a.opening):.2f} m in {len(way)} states, "
              "and touches nothing else", flush=True)
        return way

    def _plan_leave(self, a, settings):
        away = self._away(a, self.arm, self.opening[a.name], f"{a.name} first centimetres from the handle")
        try:
            return away + self._free(a, away[-1], ARM_HOME, f"{a.name} way home", settings,
                                     a.open_via if self.opening[a.name] else ())[1:]
        finally:
            self.m._restore([*self.arm, ON_HANDLE], "restore the hand on the handle")

    # --- execution -----------------------------------------------------------

    def _take(self, motion):
        path = self.paths.pop(motion, None)
        require(path is not None, f"{motion} has no successful plan")
        return path

    def _follow(self, states, label, step=REPLAY_STEP):
        """Show an arm motion whose states were all checked."""
        states = thinned_arm_controls(states, step) if self.args.playback == "smooth" else states[::5] + [states[-1]]
        pacer = MotionPacer(self.args.delay, self.args.visualize and self.args.playback == "smooth")
        for index, controls in enumerate(states):
            pacer.wait()
            self.c.collisionfree(controls, f"{label} state {index}/{len(states)}") if index % 100 == 0 else \
                self._require_free(controls, f"{label} state {index}/{len(states)}")
            self.c.move(controls, label, quiet=True)
            pacer.moved()
        print(f"PASS {label}: {len(states)} states", flush=True)

    def _require_free(self, controls, label):
        touched = self._touches(controls)
        require(not touched, f"{label} collides: {touched}")

    def grasp(self, name, slips=False):
        """Go to the handle and close the fingers. `slips`: they close beside it."""
        a, path = APPLIANCES[name], self._take("reach_handle")
        self.c.switch(a.controls)
        self._follow(path, f"{name} way to the handle")
        self.arm = path[-1][:-1]
        opened = self.c.move(path[-1], "open hand at the handle", quiet=True)
        closed = self.c.move([*self.arm, ON_HANDLE], "fingers on the handle")
        for joint in (-2, -1):
            require(opened.config[0].joints[joint] - closed.config[0].joints[joint] > .002,
                    "gripper joint values did not change")
        self.missed = path if slips else None
        self.held = None if slips else name
        if slips:
            if self.args.visualize:
                time.sleep(1.5)
            print(f"MISSED {name}: the fingers closed, but the handle is not in the hand", flush=True)
            return
        print(f"PASS HANDLE {name}: {1000 * self._error(name, self.arm):.1f} mm from the middle of the fingers", flush=True)

    def step_back(self, name):
        """After a miss: open the hand, go home on the same path, and keep it for the next try."""
        path, self.missed = self.missed, None
        require(path is not None, f"no missed handle of {name} to step back from")
        self.c.move(path[-1], "open the hand again")
        self._follow(path[::-1], f"{name} step back")
        self.arm = None
        self.paths["reach_handle"] = path
        print(f"PASS STEP BACK {name}", flush=True)

    def move(self, name):
        """Pull or push the handle. The drawer or door goes with the hand."""
        a, way = APPLIANCES[name], self._take("move_handle")
        a.evidence.mkdir(parents=True, exist_ok=True)
        does = "open" if way[-1][0] else "close"
        log = a.evidence / f"{name}_{does}_{datetime.now(timezone.utc):%Y%m%dT%H%M%S.%fZ}_{os.getpid()}.csv"
        pacer, worst = MotionPacer(self.args.delay, self.args.visualize and self.args.playback == "smooth"), 0.
        with log.open("x", newline="") as handle:
            writer = csv.writer(handle, lineterminator="\n")
            writer.writerow(["index", "opening", "handle_x", "handle_y", "handle_z", "hand_to_handle_m", "collisionfree"])
            for index, (opening, arm) in enumerate(way):
                pacer.wait()
                self.set(name, opening)
                self._require_free([*arm, ON_HANDLE], f"{name} {does} state {index}/{len(way)}")
                state = self.c.move([*arm, ON_HANDLE], f"{name} {does} state {index}", quiet=True)
                pacer.moved()
                # Measured: the arm that Kautham reports, and the place of the handle.
                joints = dict(zip(self.c.joint_names, state.config[0].joints))
                matrix = self.c.fk.gripper_matrix(state.config[0].base, joints)
                handle_now = a.handle_at(self.measured(name))[0]
                error = distance(matrix[:3, 3] + matrix[:3, :3] @ GRIP, handle_now)
                require(error < HAND_ERROR, f"{name} {does} state {index}: the handle is {1000 * error:.1f} mm "
                                            "away from the fingers")
                worst, self.arm = max(worst, error), arm
                writer.writerow([index, f"{opening:.5f}", *(f"{x:.5f}" for x in handle_now), f"{error:.6f}", 1])
        size = f"{100 * a.opening:.0f} cm" if a.slides else f"{math.degrees(a.opening):.0f} deg"
        print(f"PASS {does.upper()} {name}: {size} in {len(way)} states; the handle stayed within "
              f"{1000 * worst:.1f} mm of the middle of the fingers; evidence {log}", flush=True)

    def leave(self, name):
        path = self._take("leave_handle")
        self.held = None
        self.c.move(path[0], "open the fingers")
        self._follow(path, f"{name} way home from the handle")
        self.arm = None
