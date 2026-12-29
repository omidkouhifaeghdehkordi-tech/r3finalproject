"""Sorting motions split into plan-only and execute steps for the Behavior Trees.

A plan step never moves the robot: it queries Kautham with the planner settings
chosen by the BT, restores the committed state and stores the path. An execute
step replays a stored path once. A failed plan can therefore be retried by a BT
Fallback, while a motion that has started is never repeated.
"""

from dataclasses import dataclass
import math
from pathlib import Path
import time
import xml.etree.ElementTree as ET

from geometry_msgs.msg import Pose
from kautham_ros_interfaces.srv import (AttachObstacle2RobotLink, CheckCollision,
                                        DetachObstacle, SetControlQuery, SetPlannerByName)

import can_transfer_runtime as can
import run_glass_transfer as glass
from arm_path_runtime import MotionPacer, replay_arm_path
from can_transfer_runtime import (PlannerUnsolved, arm_path, can_upright_error,
                                  check_gripper_transform, path_controls,
                                  pose_position, pose_quaternion, replay_loaded_path)
from test_can1_attachment import ARM_NAMES, ROOT, SCENE, distance, require
from tiago_gripper_fk import pose_matrix

ARM_HOME = can.ARM_HOME
EMPTY_BASE_CONTROLS = "controls/tiago_only_mobile.cntr"  # arm fixed at home
BASE_NAMES = ["tiago_x", "tiago_y", "tiago_rz"]
# Base stations as (x, y, yaw), shared by the RobotAt condition and the checks.
STATIONS = {
    "pickup_area": (.3, -.03, 0.),
    "recycling_area": (1.5, -1.38, math.pi / 2),
    "glass_pickup_area": (*glass.PICKUP_BASE, 0.),
    "glass_storage": (*glass.STORAGE_BASE, math.pi / 2),
}

# The glass is carried upright. The same arm pose is collision-free at the pickup
# and storage stations, and from it the wrist alone can tip the glass over the sink.
GLASS_CARRY = [0.91525, 0.239836, 0.969983, 0.473227,
               0.743805, 0.699198, 0.268784, 0.61722, .2]
WRIST_POUR = [0.136703, 0.357541, 0.503061]
WRIST = slice(5, 8)  # arm_5 to arm_7 in ARM_NAMES
WRIST_CONTROLS = "controls/tiago_wrist_glass_sink.cntr"

# Arm poses that lead around the counter, between arm home and the glass. A single
# search from home took up to 46 s, because the way past the counter is narrow.
UNFOLD_AT_COUNTER = [.792, .1087, .9391, .7743, .472, .4441, .3821, .6214]
FOLD_AT_SINK = [GLASS_CARRY[:8],
                [0.836, 0.956, 0.377, 0.221, 0.436, 0.348, 0.59, 0.715],
                [0.454, 0.5, 0.121, 0.533, 0.739, 0.283, 0.835, 0.641]]

# Measured on glass.stl and on the right basin of kitchen_simple.dae, in metres.
RIM_HEIGHT, RIM_RADIUS = .2559, .048
BASIN_X, BASIN_Y = (.20, .48), (1.07, 1.25)
# Chosen limits, in degrees. A straight glass a third full starts to pour at about 60.
UPRIGHT_LIMIT, POURING, POUR_GOAL = 5., 60., 110.


def tilt_and_rim(glass_pose):
    """Tilt from vertical in degrees, and the lowest point of the rim."""
    axis, origin = glass_pose[:3, 2], glass_pose[:3, 3]
    tilt = math.degrees(math.acos(max(-1., min(1., axis[2]))))
    down = axis * axis[2] - (0., 0., 1.)  # steepest descent within the rim plane
    length = math.sqrt(sum(down * down))
    rim = origin + RIM_HEIGHT * axis + (RIM_RADIUS / length * down if length > 1e-6 else 0.)
    return tilt, rim


def pour_error(glass_pose):
    """Explain why liquid could miss the basin in this pose, or return None."""
    tilt, rim = tilt_and_rim(glass_pose)
    if tilt > POURING and not (BASIN_X[0] < rim[0] < BASIN_X[1] and
                               BASIN_Y[0] < rim[1] < BASIN_Y[1]):
        return f"glass tilted {tilt:.0f} deg with its rim at ({rim[0]:.3f}, {rim[1]:.3f}), outside the basin"
    return None


@dataclass(frozen=True)
class SortingObject:
    """Verified geometry of one object. Arm vectors are normalized controls."""
    name: str
    source: tuple
    target: tuple
    pickup_station: str
    place_station: str
    pickup_controls: str
    place_controls: str
    base_controls: str    # must fix the arm at the carry pose
    base_start: list
    base_goal: list
    grasp_open: list      # end of the approach
    finger_check: list    # partial closure that must visibly move the fingers
    grasp_attached: list  # finger state used while the object is attached
    lift: list
    carry: list
    place: list
    place_open: list      # finger state after release
    evidence: Path
    carried_to: tuple = None
    # Empty-handed motions of an object with narrow surroundings: control files that keep
    # the fingers open, and the poses to pass on the way.
    approach_controls: str = None
    approach_via: tuple = ()
    clear_controls: str = None
    clear_via: tuple = ()


OBJECTS = {
    can.CAN: SortingObject(
        name=can.CAN, source=(1.1, 0., .905), target=can.TARGET,
        pickup_station="pickup_area", place_station="recycling_area",
        pickup_controls="controls/tiago_torso_arm_gripper_can1_west_source.cntr",
        place_controls="controls/tiago_torso_arm_gripper_recycling.cntr",
        base_controls=EMPTY_BASE_CONTROLS,
        base_start=can.BASE_START, base_goal=can.BASE_GOAL,
        grasp_open=can.PICKUP, finger_check=can.GRASP + [.95],
        # The can is attached with open fingers, as in the course Tiago example.
        grasp_attached=can.PICKUP,
        lift=can.LIFT, carry=can.ARM_HOME, place=can.PLACE, place_open=can.PLACE,
        evidence=ROOT / "docs/evidence/kautham/milestone6b",
        carried_to=(1.6083019, -1.2177403, .3974075)),
    glass.GLASS: SortingObject(
        name=glass.GLASS, source=(1.3, .4, .9), target=glass.GLASS_TARGET,
        pickup_station="glass_pickup_area", place_station="glass_storage",
        pickup_controls="controls/tiago_torso_arm_gripper_glass_pickup.cntr",
        place_controls="controls/tiago_torso_arm_gripper_glass_storage.cntr",
        base_controls="controls/tiago_only_mobile_glass_upright.cntr",
        base_start=glass.BASE_START, base_goal=glass.BASE_GOAL,
        grasp_open=glass.GLASS_OPEN, finger_check=glass.GLASS_CLOSED,
        grasp_attached=glass.GLASS_CLOSED,
        lift=glass.GLASS_LIFT, carry=GLASS_CARRY,
        place=glass.GLASS_PLACE, place_open=glass.GLASS_PLACE_OPEN,
        evidence=glass.EVIDENCE,
        approach_controls="controls/tiago_torso_arm_open_gripper_glass_pickup.cntr",
        approach_via=(UNFOLD_AT_COUNTER,),
        clear_controls="controls/tiago_torso_arm_open_gripper_glass_storage.cntr",
        clear_via=tuple(FOLD_AT_SINK)),
}


class SortingMotions:
    def __init__(self, client, args):
        self.c = client
        self.args = args
        self.paths = {}
        self.released = None
        self.liquid = set()  # objects that must stay upright until emptied
        self.planner = "omplRRTConnect"  # set by the opened Kautham problem
        root = ET.parse(SCENE / "problem_01_can1_west_gripper_partial_close.xml").getroot()
        self.limits = {e.get("name"): (float(e.get("min")), float(e.get("max")))
                       for e in root.findall("./Robot/Limits")}

    # --- planning -----------------------------------------------------------

    def configure_planner(self, planner, planner_range, max_time, query=None):
        require(planner and max_time, "the BT must name a planner and a time limit")
        if planner != self.planner:
            if query:
                # Kautham crashes if the planner changes while the query still belongs
                # to the previous control file.
                names, start, goal = query
                response = self.c.call("SetQueryByControlName", SetControlQuery,
                                       SetControlQuery.Request(control_names=names, init=start, goal=goal))
                require(response.response, "Kautham rejected the query for the new planner")
            response = self.c.call("SetPlannerByName", SetPlannerByName,
                                   SetPlannerByName.Request(name=planner))
            require(response.response, f"Kautham rejected planner {planner}")
            self.planner = planner
        if planner_range:
            self.c.planner_parameter("Range", planner_range)
        self.c.planner_parameter("_Max Planning Time", max_time)
        # Simplified paths have collided with an attached object in earlier tests.
        self.c.planner_parameter("_Simplify Solution", "0")

    def plan(self, motion, obj, settings):
        """Plan one motion from the committed state. The robot does not move."""
        self.paths.pop(motion, None)
        planners = {"approach": self._plan_approach, "retreat": self._plan_retreat,
                    "transport": self._plan_transport, "place": self._plan_place,
                    "clear": self._plan_clear, "return": self._plan_return,
                    "tip": self._plan_tip}
        require(motion in planners, f"unknown motion {motion}")
        path = planners[motion](OBJECTS.get(obj), settings)
        self.paths[motion] = path
        print(f"PLAN PASS {motion}: {len(path)} states; planner={settings[0]} "
              f"range={settings[1]} max_time={settings[2]}s", flush=True)

    def take_path(self, motion):
        path = self.paths.pop(motion, None)
        require(path is not None, f"{motion} has no successful plan")
        return path

    def _plan_arm(self, start, goal, label, settings, also_check=(), names=ARM_NAMES):
        c = self.c
        for controls, name in ((start, "start"), *also_check, (goal, "goal")):
            c.collisionfree(controls, f"{label} {name}")
        self._restore(start, f"restore {label} start before planning")
        self.configure_planner(*settings, query=(names, start, goal))
        try:
            return arm_path(c, start, goal, label, names)
        finally:
            # A Kautham query can leave the robot at its last sampled state.
            self._restore(start, f"restore {label} start after planning")

    def _plan_open_handed(self, start, goal, via, label, settings, controls, full_controls):
        """Plan an empty-handed motion leg by leg, with the fingers kept open.

        If the planner may also move the fingers, nearly every sample next to the glass
        closes them onto it and is rejected.
        """
        poses = [start[:-1], *via, goal[:-1]]
        path = []
        self.c.switch(controls)
        try:
            for leg, (a, b) in enumerate(zip(poses, poses[1:]), 1):
                states = self._plan_arm(list(a), list(b), f"{label} leg {leg}/{len(poses) - 1}",
                                        settings, names=ARM_NAMES[:-1])
                path += states[1:] if path else states
        finally:
            self.c.switch(full_controls)
            self._restore(start, f"restore {label} start after planning")
        return path

    def _restore(self, controls, label):
        state = self.c.move(controls, label, quiet=True)
        if self.c.attached:
            check_gripper_transform(self.c, state, self.c.obstacle_pose(), label)
        return state

    def _plan_approach(self, o, settings):
        self.c.switch(o.pickup_controls)
        if o.approach_controls:
            self.c.collisionfree(o.finger_check, f"{o.name} approach finger closure")
            return self._plan_open_handed(ARM_HOME, o.grasp_open, o.approach_via,
                                          f"{o.name} approach", settings,
                                          o.approach_controls, o.pickup_controls)
        return self._plan_arm(ARM_HOME, o.grasp_open, f"{o.name} approach", settings,
                              also_check=((o.finger_check, "finger closure"),))

    def _plan_retreat(self, o, settings):
        path = self._plan_arm(o.lift, o.carry, f"{o.name} loaded retreat", settings)
        self._require_upright(o, path, "loaded retreat")
        return path

    def _require_upright(self, o, path, label):
        """Reject a planned path that would spill. The robot has not moved yet."""
        if o.name in self.liquid:
            worst = max(tilt_and_rim(pose)[0] for pose in self._object_poses(path))
            if worst > UPRIGHT_LIMIT:
                raise PlannerUnsolved(f"{o.name} {label} would tilt {worst:.1f} deg and spill")
            print(f"{o.name} stays upright: largest tilt in {label} plan {worst:.1f} deg", flush=True)

    def _object_poses(self, path):
        """Pose of the grasped object in every planned state, from the forward kinematics."""
        names = self.c.path_dof_names()
        for state in path:
            base = Pose()
            base.position.x, base.position.y, base.position.z = state.v[:3]
            (base.orientation.x, base.orientation.y,
             base.orientation.z, base.orientation.w) = state.v[3:7]
            joints = dict(zip(names[7:], state.v[7:]))
            yield self.c.fk.gripper_matrix(base, joints) @ self.c.grasp_relative

    def _plan_tip(self, o, settings):
        """Plan the pour with the wrist joints only, starting from the carry pose."""
        c = self.c
        c.switch(WRIST_CONTROLS)
        try:
            path = self._plan_arm(o.carry[WRIST], WRIST_POUR, f"{o.name} tip over sink",
                                  settings, names=ARM_NAMES[WRIST])
        finally:
            c.switch(o.place_controls)
            self._restore(o.carry, "restore full arm control after the wrist query")
        poses = list(self._object_poses(path))
        errors = [error for error in map(pour_error, poses) if error]
        if errors:
            raise PlannerUnsolved(errors[0])
        final = tilt_and_rim(poses[-1])[0]
        require(final > POUR_GOAL, f"pour pose tilts the glass only {final:.0f} deg")
        return path

    def _plan_place(self, o, settings):
        self.c.switch(o.place_controls)
        return self._plan_arm(o.carry, o.place, f"{o.name} loaded placement", settings)

    def _plan_clear(self, o, settings):
        if o.clear_controls:
            return self._plan_open_handed(o.place_open, ARM_HOME, o.clear_via,
                                          f"{o.name} postrelease retreat", settings,
                                          o.clear_controls, o.place_controls)
        return self._plan_arm(o.place_open, ARM_HOME, f"{o.name} postrelease retreat", settings)

    def _plan_base(self, start, goal, start_station, goal_station, label, settings,
                   controls=EMPTY_BASE_CONTROLS):
        c = self.c
        before = c.obstacle_pose()
        c.switch(controls)
        c.collisionfree(start, f"{label} start")
        c.collisionfree(goal, f"{label} goal")
        self._restore(start, f"restore {label} start before planning")
        # A base control file also fixes the arm. A wrong one would move the object.
        require(distance(pose_position(c.obstacle_pose()), pose_position(before)) < .002,
                f"{label}: switching to {controls} moved {c.object_id}")
        self.configure_planner(*settings, query=(BASE_NAMES, start, goal))
        try:
            states = c.plan(BASE_NAMES, start, goal, label, get_path=True,
                            expected_base_start=STATIONS[start_station][:2],
                            expected_base_goal=STATIONS[goal_station][:2])
            for index, state in enumerate(states):
                result = c.call("CheckCollision", CheckCollision,
                                CheckCollision.Request(config=self._base_controls(state)))
                if not result.response or not result.collisionfree:
                    raise PlannerUnsolved(f"{label} state {index}/{len(states)} collides: {result.msg}")
        finally:
            self._restore(start, f"restore {label} start after planning")
        return states

    def _base_controls(self, state):
        return path_controls(list(state.v), self.limits["X"], self.limits["Y"])

    def _plan_transport(self, o, settings):
        return self._plan_base(o.base_start, o.base_goal, o.pickup_station,
                               o.place_station, f"{o.name} loaded route", settings,
                               controls=o.base_controls)

    def _plan_return(self, _, settings):
        return self._plan_base(glass.CAN_RECYCLING_BASE, glass.BASE_START,
                               "recycling_area", "glass_pickup_area", "empty return", settings)

    # --- execution ----------------------------------------------------------

    def _verify_upright(self, c, state, pose, label):
        tilt = math.degrees(can_upright_error(pose))
        require(tilt < UPRIGHT_LIMIT, f"{label}: {c.object_id} tilted {tilt:.1f} deg with liquid in it")
        return check_gripper_transform(c, state, pose, label)

    @staticmethod
    def _verify_pour(c, state, pose, label):
        error = pour_error(pose_matrix(pose))
        require(error is None, f"{label}: {error}")
        return check_gripper_transform(c, state, pose, label)

    def _replay_arm(self, path, start, goal, label, o, station, loaded=False, verify=None):
        if loaded and verify is None:
            verify = self._verify_upright if o.name in self.liquid else check_gripper_transform
        replay_arm_path(self.c, path, start, goal, label,
                        verify=verify,
                        delay=self.args.delay, allowed_stations=(STATIONS[station][:2],),
                        evidence_dir=o.evidence)

    def grasp(self, obj):
        """Follow the approach, close the fingers, attach the object and lift it 5 mm."""
        c, o = self.c, OBJECTS[obj]
        path = self.take_path("approach")
        c.object_id, c.grasp_relative = obj, None
        before = c.pose("before approach")
        self._replay_arm(path, ARM_HOME, o.grasp_open, f"{obj} approach", o, o.pickup_station)
        require(distance(c.pose("after approach"), before) < .001,
                "object moved before attachment")
        opened = c.move(o.grasp_open, "confirm open grasp", quiet=True)
        closed = c.move(o.finger_check, "partial finger closure")
        for joint in (-2, -1):
            require(opened.config[0].joints[joint] - closed.config[0].joints[joint] > .002,
                    "gripper joint values did not change")
        state = c.move(o.grasp_attached, "finger state for attachment", quiet=True)
        response = c.call("AttachObstacle2RobotLink", AttachObstacle2RobotLink,
                          AttachObstacle2RobotLink.Request(obstacle_name=obj, robot_name="tiago",
                                                            robot_link_name="gripper_link"))
        require(response.response, f"{obj} attachment rejected")
        c.attached = True
        require(distance(c.pose("after attach"), before) < .001, "object jumped during attachment")
        check_gripper_transform(c, state, c.obstacle_pose(), f"{obj} attachment")
        c.collisionfree(o.lift, f"{obj} lift goal")
        self._restore(o.grasp_attached, "restore grasp after lift check")
        # A detour grows with Range, so keep it tiny for this 5 mm motion.
        self.configure_planner(self.planner, "0.01", "10")
        path = arm_path(c, o.grasp_attached, o.lift, f"{obj} lift")
        self._require_upright(o, path, "lift")
        self._restore(o.grasp_attached, "restore grasp after lift planning")
        self._replay_arm(path, o.grasp_attached, o.lift, f"{obj} lift", o,
                         o.pickup_station, loaded=True)
        require(abs(c.pose("after lift")[2] - before[2] - .005) < .001,
                "object did not follow the 5 mm lift")
        print(f"PASS GRASP {obj}", flush=True)

    def retreat(self, obj):
        c, o = self.c, OBJECTS[obj]
        path = self.take_path("retreat")
        lifted = c.pose("before loaded retreat")
        self._replay_arm(path, o.lift, o.carry, f"{obj} loaded retreat", o,
                         o.pickup_station, loaded=True)
        require(distance(c.pose("after loaded retreat"), lifted) > .1,
                "object did not follow the arm")
        print(f"PASS RETREAT {obj}", flush=True)

    def transport(self, obj):
        o = OBJECTS[obj]
        replay_loaded_path(self.c, self.take_path("transport"), self.args,
                           start_controls=o.base_start, goal_controls=o.base_goal,
                           expected_object_end=o.carried_to, evidence_dir=o.evidence)
        if obj in self.liquid:
            tilt = math.degrees(can_upright_error(self.c.obstacle_pose()))
            require(tilt < UPRIGHT_LIMIT, f"{obj} arrived tilted {tilt:.1f} deg with liquid in it")
        print(f"PASS TRANSPORT {obj}", flush=True)

    def empty(self, obj):
        """Tip the glass over the basin, hold it, and turn it back along the same path."""
        c, o = self.c, OBJECTS[obj]
        path, pour = self.take_path("tip"), list(o.carry)
        pour[WRIST] = WRIST_POUR
        self._replay_arm(path, o.carry, pour, f"{obj} tip over sink", o, o.place_station,
                         loaded=True, verify=self._verify_pour)
        tilt, rim = tilt_and_rim(pose_matrix(c.obstacle_pose()))
        require(tilt > POUR_GOAL, f"{obj} tilted only {tilt:.0f} deg")
        print(f"POURED {obj}: tilt {tilt:.1f} deg, rim at ({rim[0]:.3f}, {rim[1]:.3f}, "
              f"{rim[2]:.3f}) m over the basin", flush=True)
        if self.args.visualize:
            time.sleep(1.5)  # keep the pour visible
        self._replay_arm(path[::-1], pour, o.carry, f"{obj} turn back upright", o,
                         o.place_station, loaded=True, verify=self._verify_pour)
        require(math.degrees(can_upright_error(c.obstacle_pose())) < UPRIGHT_LIMIT,
                f"{obj} is not upright after emptying")
        self.liquid.discard(obj)
        print(f"PASS EMPTY {obj}", flush=True)

    def place(self, obj):
        """Follow the placement path, check the pose, detach and open the fingers."""
        c, o = self.c, OBJECTS[obj]
        self._replay_arm(self.take_path("place"), o.carry, o.place, f"{obj} loaded placement",
                         o, o.place_station, loaded=True)
        state = c.move(o.place, "confirm placement", quiet=True)
        check_gripper_transform(c, state, c.obstacle_pose(), f"{obj} placement goal")
        before = c.pose("before detach")
        require(distance(before, o.target) < .003,
                f"{obj} misses its target by {distance(before, o.target):.4f} m")
        require(can_upright_error(c.obstacle_pose()) < .02, f"{obj} is not upright")
        response = c.call("DetachObstacle", DetachObstacle,
                          DetachObstacle.Request(obstacle_name=obj))
        require(response.response, f"{obj} detach rejected")
        c.attached = False
        require(distance(c.pose("after detach"), before) < .001, "object jumped on detach")
        self.released = c.obstacle_pose()
        if o.place_open != o.place:
            c.collisionfree(o.place_open, "open fingers after release")
            c.move(o.place_open, "open fingers after release")
        print(f"PASS RELEASE {obj}", flush=True)

    def clear(self, obj):
        c, o = self.c, OBJECTS[obj]
        self._replay_arm(self.take_path("clear"), o.place_open, ARM_HOME,
                         f"{obj} postrelease retreat", o, o.place_station)
        final = c.obstacle_pose()
        dot = min(1., abs(sum(a * b for a, b in zip(pose_quaternion(final),
                                                    pose_quaternion(self.released)))))
        require(distance(pose_position(final), pose_position(self.released)) < .001 and
                2 * math.acos(dot) < .02, f"{obj} moved during the retreat")
        print(f"PASS CLEAR {obj}", flush=True)

    def return_empty(self, verify):
        """Replay the empty-gripper route, calling verify after every state."""
        c = self.c
        states = self.take_path("return")
        pacer = MotionPacer(self.args.delay, self.args.visualize and
                            self.args.playback == "smooth")
        for index, state in enumerate(states):
            pacer.wait()
            c.move(self._base_controls(state), f"empty return state {index}", quiet=True)
            pacer.moved()
            verify(f"empty return state {index}")
        print(f"PASS EMPTY RETURN: {len(states)} states", flush=True)
