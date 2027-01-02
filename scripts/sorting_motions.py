"""Sorting motions split into plan-only and execute steps for the Behavior Trees.

A plan step never moves the robot: it queries Kautham with the planner settings
chosen by the BT, restores the committed state and stores the path. An execute
step replays a stored path once. A failed plan can therefore be retried by a BT
Fallback, while a motion that has started is never repeated. There are two exceptions.
After a grasp that missed, the hand goes back on its own path, and may then come again.
And a drive that stopped in front of something goes on from there, with a new plan.

Kautham can call a path solved although it touches something between two of its
states. Every plan is therefore checked in small steps, and refused if it does.
"""

from dataclasses import dataclass, replace
from itertools import accumulate
import math
from pathlib import Path
import re
import time
import xml.etree.ElementTree as ET

from geometry_msgs.msg import Pose
from kautham_ros_interfaces.srv import (AddObstacle, AttachObstacle2RobotLink, CheckCollision,
                                        DetachObstacle, SetControlQuery, SetPlannerByName)

import can_transfer_runtime as can
import run_glass_transfer as glass
from arm_path_runtime import MotionPacer, replay_arm_path, spaced_arm_controls, spaced_base_controls
from can_transfer_runtime import (PlannerUnsolved, arm_path, can_upright_error,
                                  check_gripper_transform, path_controls,
                                  pose_position, pose_quaternion, replay_loaded_path)
from test_can1_attachment import ARM_NAMES, ROOT, distance, require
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
    # 20 cm behind the glass station, so that the bottle is where the arm expects the glass.
    "bottle_pickup_area": (.3, .37, 0.),
    "sponge_area": (.3, -.38, 0.),
    # Where the used glass of Problem 8 stands: the place of the bottle in the other problems.
    "used_glass_area": (.3, .37, 0.),
    "dishwasher_front": (.45, 0., math.pi / 2),  # to open and close it
    # Beside it, turned 15 degrees to the right: over the right basin, and into the rack.
    "dishwasher_rack": (.1, .42, math.radians(75)),
    "fridge_front": (.24, -1.3, math.radians(241)),  # to open and close it
    "fridge_shelf": (0., -1.25, math.radians(142)),  # beside the open door, to reach in
    "serving_area": (.3, -.38, 0.),  # the place of the sponge in the other problems
}
# The same stations as normalized base controls, for planning.
STATION_BASES = {
    "pickup_area": can.BASE_START,
    "recycling_area": can.BASE_GOAL,
    "glass_pickup_area": glass.BASE_START,
    "glass_storage": glass.BASE_GOAL,
    "bottle_pickup_area": [.55, (.37 + 3) / 6, 0.],
    "sponge_area": [.55, (-.38 + 3) / 6, 0.],
    "used_glass_area": [.55, (.37 + 3) / 6, 0.],
    "dishwasher_front": [.575, .5, .25],
    "dishwasher_rack": [3.1 / 6, 3.42 / 6, 75 / 360],
    "fridge_front": [3.24 / 6, 1.7 / 6, 241 / 360],
    "fridge_shelf": [.5, 1.75 / 6, 142 / 360],
    "serving_area": [.55, (-.38 + 3) / 6, 0.],
}

# The glass is carried upright. The same arm pose is collision-free at the pickup
# and storage stations, and from it the wrist alone can tip the glass over the sink.
GLASS_CARRY = [0.91525, 0.239836, 0.969983, 0.473227,
               0.743805, 0.699198, 0.268784, 0.61722, .2]
WRIST_POUR = [0.136703, 0.357541, 0.503061]
WRIST = slice(5, 8)  # arm_5 to arm_7 in ARM_NAMES
WRIST_CONTROLS = {"glass_storage": "controls/tiago_wrist_glass_sink.cntr",
                  "dishwasher_rack": "controls/tiago_wrist_glass_dishwasher_rack.cntr"}
REPLAY_STEP = .012  # of a joint's range, between two states of the arm in RViz
POUR_STEP = .004  # a third of the usual playback step, to tip the glass slowly
GENTLE_STEP = .006  # half of it, to put down something fragile
BOX = ROOT / "models/obstacles/kitchen_stuff/box/box.urdf"
BOX_AHEAD = .85  # m from Tiago to the box that appears on its way, centre to centre
BOX_TO_STATION = .65  # m that the box keeps at least from every station

# Arm poses on the way between arm home and an object. The way past the counter and the
# last centimetres next to the object are narrow: a single search took up to 46 s, or
# its path touched something. The straight line between neighbouring poses is free.
# The open hand moves 16 cm straight up from the can, at the counter and at the tray.
ABOVE_CAN = [.8351, .5169, .968, .6374, .4464, .8169, .2272, .4581]
UNFOLD_TO_CAN = [.6259, .3122, .8564, .8525, .4669, .5753, .4726, .2576]
UNFOLD_AT_COUNTER = [.792, .1087, .9391, .7743, .472, .4441, .3821, .6214]
# The grasp pose moved back by 15 cm against the direction of the fingers, so that the
# open hand reaches the glass in a straight line, with the glass between the fingers.
IN_FRONT_OF_GLASS = [.8858, .2444, .999, .3898, .7422, .6619, .1526, .7094]
# The held glass comes down from here, 12 cm above and 7 cm beside its place in the tray.
# After the release the open hand leaves sideways, 14 cm away from the glass.
ABOVE_GLASS_TRAY = [.8598, .3975, .987, .5947, .5579, .6183, .1012, .9224]
BESIDE_STORED_GLASS = [.869, .4946, .9882, .6612, .6135, .6979, .1303, .8218]
# The held bottle passes the can on the counter with more room here than at UNFOLD_AT_COUNTER.
BOTTLE_PAST_CAN = [.777, .0951, .9439, .5967, .5193, .4358, .2096, .7429]
# The bottle is held like the glass and stands 13 cm beside the can in the tray. It comes
# down from 12 cm above, and the open hand leaves it backwards by 15 cm.
BOTTLE_PLACE = [.826572, .293273, .970021, .510558, .716944, .726769, .281827, .594167]
ABOVE_BOTTLE_PLACE = [.897179, .286955, .99, .491185, .634335, .751545, .186336, .570384]
BEHIND_PLACED_BOTTLE = [.874829, .159551, .99, .397655, .716945, .703178, .171413, .622169]
# Wiping: two strokes of 20 cm across the place where the object stood, 8 cm apart. The
# hand keeps its grasp of the sponge and stays 2 to 5 mm above the height of that grasp.
# Found with inverse kinematics. The can and the glass stand at the same spot in front of
# Tiago, so the same poses work at both stations.
WIPING = [[.9096, .3529, .9900, .5659, .6968, .8090, .1526, .5335],
          [.9111, .3938, .9900, .5448, .7117, .7822, .1542, .5970],
          [.9083, .4614, .9831, .5451, .7013, .7681, .1463, .6446],
          [.9445, .5077, .8970, .5710, .5680, .7638, .1089, .6159],
          [.9425, .4482, .9041, .5706, .5793, .7750, .1144, .5764],
          [.9493, .3993, .8924, .5750, .5594, .7860, .1078, .5317]]
COUNTER_HEIGHT = .9023
WIPING_GAP = .010  # the sponge must stay this close to the counter
# The used glass on the rack of the open dishwasher, 30 cm above it, and the open hand 15 cm away.
# On its way from the basin it must first go over the edge of the counter.
OVER_COUNTER_EDGE = [.9108, .1803, .9566, .5899, .6597, .7163, .2726, .6859]
RACK_PLACE = [0.37412, 0.33101, 0.88123, 0.73287, 0.73207, 0.72258, 0.43094, 0.78525]
ABOVE_RACK = [0.99, 0.30216, 0.9513, 0.70551, 0.72683, 0.73803, 0.35847, 0.75096]
BESIDE_GLASS_IN_RACK = [0.65212, 0.40948, 0.94899, 0.77383, 0.84379, 0.72559, 0.46975, 0.79852]
# From there the arm folds between the open drawer and the edge of the counter.
FOLD_AT_RACK = [[.5588, .459, .98, .8545, .7075, .7738, .4679, .7673],
                [.4848, .0933, .98, .8322, .6655, .496, .7145, .8796]]
# The drink is held from the side, with the fingers 26 degrees downwards. The open hand comes in
# beside it, 12 cm away. Then the drink goes up 5 mm and straight out of the fridge. At arm home it
# would touch Tiago, so it is carried upright in front of the robot. Found with inverse kinematics.
INTO_FRIDGE = [.13879, .20154, .85404, .23685, .76269, .81079, .15601, .40487]
BESIDE_DRINK = [.57016, .49475, .74827, .37302, .53626, .75603, .16988, .31002]
DRINK_GRASP = [.71738, .58911, .71497, .39366, .4731, .74226, .20045, .30538]
DRINK_LIFT = [.73055, .58921, .71519, .39362, .4728, .74229, .20017, .30543]
DRINK_OUT = [.10928, .26104, .91769, .23133, .73489, .79371, .1833, .45544]
DRINK_CARRY = [.28942, .09852, .76016, .19111, .84585, .69696, .13056, .52511]
ABOVE_SERVED_DRINK = [.72016, .25388, .76145, .31374, .70346, .49837, .18436, .62142]  # 12 cm
DRINK_SERVED = [.39001, .25369, .7567, .31359, .70763, .49433, .18424, .62342]
BEHIND_SERVED_DRINK = [.29195, .1413, .77303, .26612, .80093, .53019, .15546, .63396]  # 14 cm
FOLD_AT_SINK = [GLASS_CARRY[:8],
                [.98, .98, .3114, .1082, .5765, .4839, .4062, .6886],
                [0.836, 0.956, 0.377, 0.221, 0.436, 0.348, 0.59, 0.715],
                [0.454, 0.5, 0.121, 0.533, 0.739, 0.283, 0.835, 0.641]]

# Largest step between two checked states of a plan, as a share of each control's
# range. Kautham leaves up to .027 between the states of an arm path.
ARM_CHECK_STEP, BASE_CHECK_STEP = .005, .001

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
    # Control files that keep the fingers open, at the pickup and at the place station,
    # and the poses to pass on the way. Without poses a motion is planned in one search.
    open_pickup_controls: str = None
    open_place_controls: str = None
    approach_via: tuple = ()
    retreat_via: tuple = ()
    place_via: tuple = ()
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
        carried_to=(1.6083019, -1.2177403, .3974075),
        open_pickup_controls="controls/tiago_torso_arm_open_gripper_can1_west_source.cntr",
        open_place_controls="controls/tiago_torso_arm_open_gripper_recycling.cntr",
        approach_via=(UNFOLD_TO_CAN, ABOVE_CAN), retreat_via=(ABOVE_CAN, UNFOLD_TO_CAN),
        # The straight way from home to the pose above the can passes the bottle in the long tray.
        place_via=(UNFOLD_AT_COUNTER, ABOVE_CAN), clear_via=(ABOVE_CAN, UNFOLD_AT_COUNTER)),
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
        open_pickup_controls="controls/tiago_torso_arm_open_gripper_glass_pickup.cntr",
        open_place_controls="controls/tiago_torso_arm_open_gripper_glass_storage.cntr",
        approach_via=(UNFOLD_AT_COUNTER, IN_FRONT_OF_GLASS),
        place_via=(ABOVE_GLASS_TRAY,), clear_via=(BESIDE_STORED_GLASS, *FOLD_AT_SINK)),
    "bottle_1": SortingObject(
        name="bottle_1", source=(1.1, .4, .905), target=(1.6, -.58, .91),
        pickup_station="bottle_pickup_area", place_station="recycling_area",
        pickup_controls="controls/tiago_torso_arm_gripper_bottle_pickup.cntr",
        place_controls="controls/tiago_torso_arm_gripper_recycling.cntr",
        base_controls=EMPTY_BASE_CONTROLS,
        base_start=STATION_BASES["bottle_pickup_area"], base_goal=can.BASE_GOAL,
        # An empty bottle need not stay upright, so it is carried like the can.
        grasp_open=glass.GLASS_OPEN, finger_check=glass.GLASS_GRASP + [.95],
        grasp_attached=glass.GLASS_OPEN,
        lift=glass.GLASS_LIFT[:8] + [1.], carry=can.ARM_HOME,
        place=BOTTLE_PLACE + [1.], place_open=BOTTLE_PLACE + [1.],
        evidence=ROOT / "docs/evidence/kautham/bottle",
        open_pickup_controls="controls/tiago_torso_arm_open_gripper_bottle_pickup.cntr",
        open_place_controls="controls/tiago_torso_arm_open_gripper_recycling.cntr",
        approach_via=(UNFOLD_AT_COUNTER, IN_FRONT_OF_GLASS),
        retreat_via=(IN_FRONT_OF_GLASS, BOTTLE_PAST_CAN),
        place_via=(ABOVE_BOTTLE_PLACE,), clear_via=(BEHIND_PLACED_BOTTLE,)),
}
# The sponge is held like the can, and always goes back to where it was.
OBJECTS["sponge_1"] = replace(
    OBJECTS[can.CAN], name="sponge_1", source=(1.1, -.35, .905), target=(1.1, -.35, .905),
    pickup_station="sponge_area", place_station="sponge_area", carried_to=None,
    pickup_controls="controls/tiago_torso_arm_gripper_sponge.cntr",
    place_controls="controls/tiago_torso_arm_gripper_sponge.cntr",
    open_pickup_controls="controls/tiago_torso_arm_open_gripper_sponge.cntr",
    open_place_controls="controls/tiago_torso_arm_open_gripper_sponge.cntr",
    base_start=None, base_goal=None,  # a tool is carried between any two stations
    place=can.PICKUP, place_open=can.PICKUP, evidence=ROOT / "docs/evidence/kautham/sponge")
TOOLS = {"sponge_1"}
# As wide as the bottle, so the fingers close in the same way.
OBJECTS["drink_1"] = replace(
    OBJECTS["bottle_1"], name="drink_1", source=(-.89, -1.25, .927), target=(1.1, -.35, .905),
    pickup_station="fridge_shelf", place_station="serving_area",
    pickup_controls="controls/tiago_torso_arm_gripper_fridge_shelf.cntr",
    open_pickup_controls="controls/tiago_torso_arm_open_gripper_fridge_shelf.cntr",
    place_controls="controls/tiago_torso_arm_gripper_sponge.cntr",
    open_place_controls="controls/tiago_torso_arm_open_gripper_sponge.cntr",
    base_controls="controls/tiago_only_mobile_drink_upright.cntr",
    base_start=STATION_BASES["fridge_shelf"], base_goal=STATION_BASES["serving_area"],
    grasp_open=DRINK_GRASP + [1.], finger_check=DRINK_GRASP + [.95], grasp_attached=DRINK_GRASP + [1.],
    lift=DRINK_LIFT + [1.], carry=DRINK_CARRY + [1.], place=DRINK_SERVED + [1.], place_open=DRINK_SERVED + [1.],
    approach_via=(INTO_FRIDGE, BESIDE_DRINK), retreat_via=(DRINK_OUT,),
    place_via=(ABOVE_SERVED_DRINK,), clear_via=(BEHIND_SERVED_DRINK, DRINK_CARRY),
    evidence=ROOT / "docs/evidence/kautham/fridge")
# The way of an object depends on where it belongs, and HermiT finds that. OBJECTS has the ways of
# Problems 1 to 7. A used glass stands 20 cm nearer to the edge, and goes into the open dishwasher:
# the hand comes from the left, puts the foot on the upper rack and leaves backwards.
OTHER_WAYS = {(glass.GLASS, "dishwasher_rack"): replace(
    OBJECTS[glass.GLASS], source=(1.1, .4, .9), target=(.771, .828, .562),
    pickup_station="used_glass_area", place_station="dishwasher_rack",
    pickup_controls="controls/tiago_torso_arm_gripper_bottle_pickup.cntr",
    open_pickup_controls="controls/tiago_torso_arm_open_gripper_bottle_pickup.cntr",
    place_controls="controls/tiago_torso_arm_gripper_dishwasher_rack.cntr",
    open_place_controls="controls/tiago_torso_arm_open_gripper_dishwasher_rack.cntr",
    base_start=STATION_BASES["used_glass_area"], base_goal=STATION_BASES["dishwasher_rack"],
    place=RACK_PLACE + [.2], place_open=RACK_PLACE + [1.],
    place_via=(OVER_COUNTER_EDGE, ABOVE_RACK), clear_via=(BESIDE_GLASS_IN_RACK, *FOLD_AT_RACK),
    evidence=ROOT / "docs/evidence/kautham/dishwasher")}
# motion: (start, poses on the way, goal). The arm comes from home and returns there.
WIPING_MOTIONS = {"reach_counter": (ARM_HOME, [UNFOLD_AT_COUNTER, ABOVE_CAN], WIPING[0]),
                  "wipe": (WIPING[0], WIPING[1:-1], WIPING[-1]),
                  "leave_counter": (WIPING[-1], [ABOVE_CAN, UNFOLD_AT_COUNTER], ARM_HOME)}


def choose_way(obj, destination):
    """Take the way of an object to its destination."""
    if OBJECTS[obj].place_station != destination:
        require((obj, destination) in OTHER_WAYS, f"no arm poses are known to bring {obj} to {destination}")
        OBJECTS[obj] = OTHER_WAYS[obj, destination]


def object_at(station):
    """The object that is picked up at a station. Its control files fix the base there."""
    return next(o for o in OBJECTS.values() if o.pickup_station == station)


class Stopped(RuntimeError):
    """Tiago stopped on the way, because something stands there. Another way may exist."""


class SortingMotions:
    def __init__(self, client, args):
        self.c = client
        self.args = args
        self.paths = {}
        self.released = None
        self.missed = None  # the approach path of a grasp that missed
        self.liquid = set()  # objects that must stay upright until emptied
        self.fragile = set()  # objects to put down slowly
        self.box_apart_from = set()  # a box will appear on a long drive, away from these stations
        self.show_box = lambda x, y: None  # draws it in RViz
        self.stopped = None  # base controls of the place where a drive stopped
        self.planner = "omplRRTConnect"  # set by the opened Kautham problem
        root = ET.parse(can.SCENE_FILE).getroot()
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

    def plan(self, motion, obj, settings, route=None):
        """Plan one motion from the committed state. The robot does not move.

        An empty drive belongs to no object: it needs the route (from, to) instead.
        """
        if motion in WIPING_MOTIONS:
            self._store(motion, self._plan_wiping(motion, obj, route[1], settings), settings)
            return
        self.paths.pop(motion, None)
        planners = {"approach": self._plan_approach, "retreat": self._plan_retreat,
                    "transport": self._plan_transport, "place": self._plan_place,
                    "clear": self._plan_clear, "return": self._plan_return,
                    "tip": self._plan_tip}
        require(motion in planners, f"unknown motion {motion}")
        path = planners[motion](route if motion == "return" else self._on_route(obj, route), settings)
        self._store(motion, path, settings)

    def _on_route(self, obj, route):
        """The object. A tool has no route of its own, so the drive gives it one."""
        o = OBJECTS.get(obj)
        if obj in TOOLS and route and all(route):
            start, goal = route
            return replace(o, pickup_station=start, place_station=goal,
                           base_start=STATION_BASES[start], base_goal=STATION_BASES[goal])
        return o

    def _store(self, motion, path, settings):
        self.paths[motion] = path
        print(f"PLAN PASS {motion}: {len(path)} states; planner={settings[0]} "
              f"range={settings[1]} max_time={settings[2]}s", flush=True)

    def take_path(self, motion):
        path = self.paths.pop(motion, None)
        require(path is not None, f"{motion} has no successful plan")
        return path

    def _plan_arm(self, start, goal, label, settings, names=ARM_NAMES):
        c = self.c
        for controls, name in ((start, "start"), (goal, "goal")):
            c.collisionfree(controls, f"{label} {name}")
        self._restore(start, f"restore {label} start before planning")
        self.configure_planner(*settings, query=(names, start, goal))
        try:
            path = arm_path(c, start, goal, label, names)
            # The first spacing is the one used in playback, so every replayed state is checked.
            playback = spaced_arm_controls(self._arm_controls(path, names))
            self._require_touch_free(spaced_arm_controls(playback, ARM_CHECK_STEP), label)
            return path
        finally:
            # A Kautham query can leave the robot at its last sampled state.
            self._restore(start, f"restore {label} start after planning")

    def _arm_controls(self, path, names=ARM_NAMES):
        """Normalized controls of every planned state."""
        dofs = self.c.path_dof_names()
        columns = []
        for name in names:
            joint = "gripper_left_finger_joint" if name == "gripper_finger_joint" else name
            columns.append((dofs.index(joint), *self.c.fk.limits[joint]))
        return [[min(1., max(0., (state.v[index] - low) / (high - low)))
                 for index, low, high in columns] for state in path]

    def _require_touch_free(self, states, label):
        """Refuse a planned path that touches something. The caller restores the robot."""
        for index, state in enumerate(states):
            result = self.c.call("CheckCollision", CheckCollision, CheckCollision.Request(config=state))
            if not result.response or not result.collisionfree:
                raise PlannerUnsolved(f"{label} path touches something at state {index}/{len(states)}: "
                                      f"{' '.join(result.msg.split())}")
        print(f"{label}: touches nothing in {len(states)} states", flush=True)

    def _plan_by_poses(self, start, goal, via, label, settings, controls, open_controls):
        """Plan a motion leg by leg past fixed arm poses, or in one search without them.

        With an open hand the fingers stay open. If the planner may also move them, nearly
        every sample next to an object closes them onto it and is rejected.
        """
        if not via:
            return self._plan_arm(start, goal, label, settings)
        fingers = start[-1:]
        require(goal[-1:] == fingers, f"{label} must not move the fingers")
        open_handed = fingers == [1.]
        if open_handed:
            poses, names = [start[:-1], *via, goal[:-1]], ARM_NAMES[:-1]
            self.c.switch(open_controls)
        else:
            poses, names = [start, *([*pose, *fingers] for pose in via), goal], ARM_NAMES
        path = []
        try:
            for leg, (a, b) in enumerate(zip(poses, poses[1:]), 1):
                states = self._plan_arm(list(a), list(b), f"{label} leg {leg}/{len(poses) - 1}",
                                        settings, names=names)
                path += states[1:] if path else states
        finally:
            if open_handed:
                self.c.switch(controls)
            self._restore(start, f"restore {label} start after planning")
        return path

    def _restore(self, controls, label):
        state = self.c.move(controls, label, quiet=True)
        if self.c.attached:
            check_gripper_transform(self.c, state, self.c.obstacle_pose(), label)
        return state

    def _plan_approach(self, o, settings):
        self.c.switch(o.pickup_controls)
        self.c.collisionfree(o.finger_check, f"{o.name} approach finger closure")
        return self._plan_by_poses(ARM_HOME, o.grasp_open, o.approach_via, f"{o.name} approach",
                                   settings, o.pickup_controls, o.open_pickup_controls)

    def _plan_retreat(self, o, settings):
        path = self._plan_by_poses(o.lift, o.carry, o.retreat_via, f"{o.name} loaded retreat",
                                   settings, o.pickup_controls, o.open_pickup_controls)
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
        c.switch(WRIST_CONTROLS[o.place_station])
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

    def _plan_wiping(self, motion, obj, station, settings):
        """Plan one part of wiping. The sponge must touch the counter, but not dig into it."""
        there = object_at(station)
        start, via, goal = WIPING_MOTIONS[motion]
        self.c.switch(there.pickup_controls)
        try:
            path = self._plan_by_poses([*start[:8], 1.], [*goal[:8], 1.], via, f"{obj} {motion}", settings,
                                       there.pickup_controls, there.open_pickup_controls)
        finally:
            self._restore(ARM_HOME, "restore arm home after planning to wipe")
        if motion == "wipe":
            gaps = [pose[2, 3] - COUNTER_HEIGHT for pose in self._object_poses(path)]
            if not 0 < min(gaps) <= max(gaps) < WIPING_GAP:
                raise PlannerUnsolved(f"the sponge would be {1000 * min(gaps):.0f} to {1000 * max(gaps):.0f} mm "
                                      "above the counter")
            print(f"{obj} stays {1000 * min(gaps):.1f} to {1000 * max(gaps):.1f} mm above the counter", flush=True)
        return path

    def _plan_place(self, o, settings):
        self.c.switch(o.place_controls)
        return self._plan_by_poses(o.carry, o.place, o.place_via, f"{o.name} loaded placement",
                                   settings, o.place_controls, o.open_place_controls)

    def _plan_clear(self, o, settings):
        return self._plan_by_poses(o.place_open, ARM_HOME, o.clear_via,
                                   f"{o.name} postrelease retreat", settings,
                                   o.place_controls, o.open_place_controls)

    def _plan_base(self, start, goal, start_station, goal_station, label, settings,
                   controls=EMPTY_BASE_CONTROLS):
        c = self.c
        before = c.obstacle_pose()
        start = self.stopped or start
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
                            expected_base_start=self._position(start) if self.stopped else
                            STATIONS[start_station][:2],
                            expected_base_goal=STATIONS[goal_station][:2])
            self._require_touch_free(spaced_base_controls(
                [self._base_controls(state) for state in states], BASE_CHECK_STEP), label)
        finally:
            self._restore(start, f"restore {label} start after planning")
        return states

    def _position(self, controls):
        """Where the base stands, in metres."""
        return [low + value * (high - low) for value, (low, high) in
                zip(controls, (self.limits["X"], self.limits["Y"]))]

    def _base_controls(self, state):
        return path_controls(list(state.v), self.limits["X"], self.limits["Y"])

    def _plan_transport(self, o, settings):
        return self._plan_base(o.base_start, o.base_goal, o.pickup_station,
                               o.place_station, f"{o.name} loaded route", settings,
                               controls=o.base_controls)

    def _plan_return(self, route, settings):
        start, goal = route
        return self._plan_base(STATION_BASES[start], STATION_BASES[goal], start, goal,
                               f"empty drive from {start} to {goal}", settings)

    def blocker(self, obj):
        """The thing that the open hand would touch while it grasps the object, or None.

        Kautham only checks the pose. The robot does not move, and nothing is planned.
        """
        o = OBJECTS[obj]
        self.c.switch(o.pickup_controls)
        result = self.c.call("CheckCollision", CheckCollision, CheckCollision.Request(config=o.grasp_open))
        self._restore(ARM_HOME, "restore arm home after the reach check")
        message = " ".join(result.msg.split())
        print(f"reach check {obj}: collisionfree={result.collisionfree}; {message}", flush=True)
        if result.response and result.collisionfree:
            return None
        touched = re.search(r"in collision with obstacle \d+ \((\w+)\)", message)
        require(touched, f"reach check of {obj} failed: {message}")
        return touched[1]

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

    def _replay_arm(self, path, start, goal, label, o, station, loaded=False, verify=None,
                    checked=True, step=REPLAY_STEP):
        if loaded and verify is None:
            verify = self._verify_upright if o.name in self.liquid else check_gripper_transform
        replay_arm_path(self.c, path, start, goal, label,
                        verify=verify,
                        delay=self.args.delay, allowed_stations=(STATIONS[station][:2],),
                        evidence_dir=o.evidence, checked=checked, step=step)

    def grasp(self, obj, slips=False):
        """Follow the approach, close the fingers, attach the object and lift it 5 mm.

        Kautham knows no friction, so it cannot tell that a grasp misses. `slips` says so:
        the fingers close, and the object stays where it is.
        """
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
        if slips:
            self.missed = path
            if self.args.visualize:
                time.sleep(1.5)  # keep the closed fingers visible
            print(f"MISSED {obj}: the fingers closed, but it is not in the hand", flush=True)
            return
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
                         o.pickup_station, loaded=True, checked=False)
        require(abs(c.pose("after lift")[2] - before[2] - .005) < .001,
                "object did not follow the 5 mm lift")
        print(f"PASS GRASP {obj}", flush=True)

    def step_back(self, obj):
        """After a grasp that missed: open the hand and take the same path back home.

        The path was already checked and nothing has moved, so it also serves the next try.
        """
        c, o = self.c, OBJECTS[obj]
        require(self.missed is not None and not c.attached, f"no missed grasp of {obj} to step back from")
        path, self.missed = self.missed, None
        before = c.pose("before stepping back")
        c.move(o.grasp_open, "open the hand again")
        self._replay_arm(path[::-1], o.grasp_open, ARM_HOME, f"{obj} step back", o, o.pickup_station)
        require(distance(c.pose("after stepping back"), before) < .001, f"{obj} moved without being held")
        self.paths["approach"] = path
        print(f"PASS STEP BACK {obj}", flush=True)

    def retreat(self, obj):
        c, o = self.c, OBJECTS[obj]
        path = self.take_path("retreat")
        lifted = c.pose("before loaded retreat")
        self._replay_arm(path, o.lift, o.carry, f"{obj} loaded retreat", o,
                         o.pickup_station, loaded=True)
        require(distance(c.pose("after loaded retreat"), lifted) > .1,
                "object did not follow the arm")
        print(f"PASS RETREAT {obj}", flush=True)

    def wipe(self, obj, station):
        """Reach the counter, follow the strokes, and come back. All three are planned before."""
        paths = [(motion, self.take_path(motion)) for motion in WIPING_MOTIONS]
        self.c.switch(object_at(station).pickup_controls)
        for motion, path in paths:
            start, _, goal = WIPING_MOTIONS[motion]
            self._replay_arm(path, [*start[:8], 1.], [*goal[:8], 1.], f"{obj} {motion}", OBJECTS[obj],
                             station, loaded=True)
        print(f"PASS WIPE at {station}", flush=True)

    def _put_box(self, x, y):
        """Leave a box on the floor. Nobody tells Tiago; the next collision check finds it."""
        response = self.c.call("AddObstacle", AddObstacle,
                               AddObstacle.Request(obsname=str(BOX), scale=1., home=[x, y, 0., 0., 0., 1., 0.]))
        require(response.response >= 0, "Kautham did not add the box")
        self.show_box(x, y)
        print(f"BOX: someone leaves a box at ({x:.2f}, {y:.2f}) m", flush=True)

    def _watch(self, states):
        """For every state of a drive: stop if something new stands on the rest of the way.

        Kautham has no sensors, so the program itself puts the box there, and looks once at that
        moment. The box is far enough from Tiago and from the stations of this problem.
        """
        points = [list(state.v)[:2] for state in states]
        driven = [0., *accumulate(map(math.dist, points, points[1:]))]
        there = next((i for i, point in enumerate(points) if driven[i] > BOX_AHEAD + .2 and
                      all(math.dist(point, STATIONS[name][:2]) > BOX_TO_STATION for name in self.box_apart_from)), None)
        here = there and next(i for i, way in enumerate(driven) if way > driven[there] - BOX_AHEAD)

        def watch(index):
            if not self.box_apart_from or index != here:
                return
            self.box_apart_from = set()
            self._put_box(*points[there])
            controls = [self._base_controls(state) for state in states[index - 1:]]
            try:
                self._require_touch_free(controls, "the rest of the way")
            except PlannerUnsolved as error:
                self.stopped = controls[0]
                raise Stopped(str(error)) from error
            finally:
                self._restore(controls[0], "stand still after looking ahead")
        return watch

    def transport(self, obj, route=None):
        o = self._on_route(obj, route)
        states = self.take_path("transport")
        replay_loaded_path(self.c, states, self.args,
                           start_controls=self.stopped or o.base_start, goal_controls=o.base_goal,
                           expected_object_end=o.carried_to, evidence_dir=o.evidence,
                           watch=self._watch(states))
        self.stopped = None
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
                         loaded=True, verify=self._verify_pour, step=POUR_STEP)
        tilt, rim = tilt_and_rim(pose_matrix(c.obstacle_pose()))
        require(tilt > POUR_GOAL, f"{obj} tilted only {tilt:.0f} deg")
        print(f"POURED {obj}: tilt {tilt:.1f} deg, rim at ({rim[0]:.3f}, {rim[1]:.3f}, "
              f"{rim[2]:.3f}) m over the basin", flush=True)
        if self.args.visualize:
            time.sleep(1.5)  # keep the pour visible
        self._replay_arm(path[::-1], pour, o.carry, f"{obj} turn back upright", o,
                         o.place_station, loaded=True, verify=self._verify_pour, step=POUR_STEP)
        require(math.degrees(can_upright_error(c.obstacle_pose())) < UPRIGHT_LIMIT,
                f"{obj} is not upright after emptying")
        self.liquid.discard(obj)
        print(f"PASS EMPTY {obj}", flush=True)

    def place(self, obj):
        """Follow the placement path, check the pose, detach and open the fingers."""
        c, o = self.c, OBJECTS[obj]
        self._replay_arm(self.take_path("place"), o.carry, o.place, f"{obj} loaded placement",
                         o, o.place_station, loaded=True,
                         step=GENTLE_STEP if obj in self.fragile else REPLAY_STEP)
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
        watch = self._watch(states)
        pacer = MotionPacer(self.args.delay, self.args.visualize and
                            self.args.playback == "smooth")
        for index, state in enumerate(states):
            pacer.wait()
            watch(index)
            c.move(self._base_controls(state), f"empty return state {index}", quiet=True)
            pacer.moved()
            verify(f"empty return state {index}")
        self.stopped = None
        print(f"PASS EMPTY RETURN: {len(states)} states", flush=True)
