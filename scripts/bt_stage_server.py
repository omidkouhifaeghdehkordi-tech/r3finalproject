#!/usr/bin/env python3
"""Keep one Kautham ROS scene alive while BehaviorTree.CPP ticks real actions.

The Behavior Tree decides what happens next, with which planner settings, and
what to try after a failure. This server answers its conditions from measured
state, runs one stage at a time and checks each PDDL action against the saved plan.
"""

import argparse
from dataclasses import replace
from pathlib import Path
import socketserver
import time
from types import SimpleNamespace

from kautham_ros_interfaces.srv import ObsPos

from appliances import APPLIANCES, ApplianceMotions
from build_tree import plan_and_build, robot_work
from can_transfer_runtime import PlannerUnsolved, can_upright_error, pose_position, prepare, yaw
from finding_out import Findings, Kitchen, read_slips
from kitchen_memory import Memory, in_words
from live_events import Recorder, WatchedClient
from ontology_contract import inferred_facts, sorting_reasons, sorting_routes, spoken_name
from robot_speech import DirtySpots, FloorBox, SpeechBubble
from sorting_motions import (ARM_HOME, BOX, EMPTY_BASE_CONTROLS, OBJECTS, STATION_BASES, STATIONS, TOOLS,
                             SortingMotions, Stopped, choose_way, object_at)
from tamp_config import load, number_or_path
from test_can1_attachment import distance, require
from validate_pddl_plan import read_expr, run_steps, sections, validate

NEW_PLANS = Path(__file__).resolve().parents[1] / "build/new_plans"  # made while the robot works
PLAN_ORDER = ("robot", "object_id", "source", "destination")
# motion: (session phase in which it may be planned, PDDL action it belongs to)
# "ready" means an empty hand and no unfinished object.
MOTIONS = {
    "approach": ("ready", "pick_for_sorting"),
    "retreat": ("grasped", "pick_for_sorting"),
    "transport": ("picked", "transport_object"),
    "tip": ("moved", "empty_glass"),
    "place": ("moved", "placement"),
    "clear": ("released", "placement"),
    "return": ("ready", "return_empty"),
    "reach_counter": ("moved", "wipe_place"),
    "wipe": ("moved", "wipe_place"),
    "leave_counter": ("moved", "wipe_place"),
}
# The same for the handle of an appliance. The PDDL action is to open or to close it.
HANDLE_MOTIONS = {"reach_handle": "ready", "move_handle": "handle", "leave_handle": "handle_moved"}
# Where an object is put down: (stage of the tree, PDDL action)
PLACEMENTS = {"recycling_area": ("RecycleCan", "recycle_can"),
              "glass_storage": ("StoreGlass", "store_glass"),
              "dishwasher_rack": ("LoadDishwasher", "load_dishwasher"),
              "serving_area": ("ServeDrink", "serve_drink"),
              "sponge_area": ("PutBackSponge", "put_back_sponge")}
# A tool has its own PDDL actions for the same work, and no destination to be assigned.
TOOL_ACTIONS = {"pick_for_sorting": "take_sponge", "transport_object": "carry_sponge",
                "placement": "put_back_sponge", "wipe_place": "wipe_place"}


class StageSession:
    """One scene, with assignments and completions committed by successful ticks."""

    def __init__(self, problem, visualize=False, delay=0.0, playback="smooth",
                 inject_plan_failure_once=False, kitchen=None, slips="", box=False, events=None, memory=None,
                 introduction=""):
        config = load(problem)
        self.events = Recorder(events)
        require(config.kitchen or not kitchen, "this problem has no hidden kitchen")
        # What is really there. Tiago gets an answer only when it looks at a thing.
        self.kitchen = Kitchen(kitchen or config.kitchen) if config.kitchen else None
        require(self.kitchen or not memory, "in this problem there is nothing to find out and to remember")
        self.memory = Memory(memory) if memory else None
        # What Tiago found in earlier visits. The first plan already counts on it.
        self.remembered = set(self.memory.expected()) if memory else set()
        self.introduction = introduction  # said first
        self.follow(config)
        # The appliances of this problem, and whether each is open at the start.
        self.opened = {fact[1]: fact[0] == "open" for fact in self.permissions if fact[0] in ("open", "closed")}
        # Found by HermiT from material, use and condition, and the same results in words.
        self.routes = sorting_routes(config.ontology.name)
        self.reasons = sorting_reasons(config.ontology.name)
        known = inferred_facts(config.ontology.name)
        for obj in {fact[1] for fact in self.permissions if fact[0] == "object_at"}:
            require(("liftable", obj) in known, f"the {spoken_name(obj)} may be too heavy for Tiago")
            if obj in self.routes:
                choose_way(obj, self.routes[obj][0])
        self.start_station = next(fact[2] for fact in self.permissions if fact[0] == "robot_at")
        self.sorted = {fact[1]: fact[2] for fact in self.permissions if fact[0] == "sorted_at"}
        # Kautham knows no dirt. Which places are dirty comes from the PDDL facts.
        self.dirty = {fact[1] for fact in self.permissions if fact[0] == "dirty"}
        self.clean = {fact[1] for fact in self.permissions if fact[0] == "clean"}
        self.tools = {fact[1]: fact[2] for fact in self.permissions if fact[0] == "tool_at"}
        self.check_start_places()
        self.args = SimpleNamespace(visualize=visualize, delay=delay, playback=playback,
                                    record=None, trace_rviz=False, scene=config.scene,
                                    rviz=config.rviz)
        self.client = WatchedClient()
        self.motions = SortingMotions(self.client, self.args)
        self.appliances = ApplianceMotions(self.motions)
        self.motions.fragile.update(fact[1] for fact in known if fact[0] == "fragile")
        if box:
            self.motions.box_apart_from = {name for fact in self.permissions for name in fact} & STATIONS.keys()
            floor_box = FloorBox(self.client.node, BOX) if visualize else None
            self.motions.show_box = lambda x, y: (self.events.write("box", at=[x, y]),
                                                  floor_box and floor_box.show(x, y))
        self.bubble = SpeechBubble(self.client.node) if visualize else None
        self.spots = DirtySpots(self.client.node) if visualize else None
        # Kautham has no liquid: this state starts from the PDDL facts, not a sensor.
        self.liquid = self.motions.liquid
        self.liquid.update(fact[1] for fact in self.permissions if fact[0] == "contains_liquid")
        self.empty = {fact[1] for fact in self.permissions if fact[0] == "is_empty"}
        self.phase = "new"
        self.inject_plan_failure_once = inject_plan_failure_once
        self.assignments = {}
        self.seen = set()  # the glass and the places that Tiago has looked at
        self.findings = Findings()  # since the last plan
        self.new_plans = 0
        self.slips = read_slips(slips, {spoken_name(obj).split()[-1]: obj for obj in (*OBJECTS, *APPLIANCES)})
        self.tries = {}  # {object: grasps that missed}
        self.no_way = set()  # objects to which the last search found no path for the arm
        self.left = set()  # objects that Tiago cannot sort in this run
        self.remark = ""  # said during the current request
        # For the live view: who watches Tiago, and what it knows at the start.
        self.things = {fact[1] for fact in self.permissions if fact[0] in ("object_at", "tool_at")}
        self.client.moved = lambda state: self.events.robot(
            self.client, state, {name: self.appliances.opening[name] / APPLIANCES[name].opening for name in self.opened})
        self.events.start(self, {"slips": slips, "box": box, "kitchen": kitchen or ""})
        self.events.plan(0, config, self.steps)

    def follow(self, config):
        """Take over the plan, the facts and the goals of a settings file, from the first step."""
        self.config = config
        self.steps = validate(config.domain, config.problem, config.plan)
        self.plan = [(action, *(values[port] for port in PLAN_ORDER if port in values))
                     for action, values in robot_work(config.domain, self.steps)]
        self.permissions = {tuple(fact) for fact in sections(read_expr(config.problem))[":init"]
                            if fact[0] != "="}
        self.action_index = 0
        goal = sections(read_expr(config.problem))[":goal"][0]
        goal_atoms = goal[1:] if goal[0] == "and" else [goal]
        require(all(fact[0] in ("sorted_at", "robot_at", "clean", "tool_at", "place_seen", "closed", "hand_empty")
                    for fact in goal_atoms),
                "the robot can only check goals about sorted objects, places, tools, appliances, its hand and its place")
        self.goals = {fact[1]: fact[2] for fact in goal_atoms if fact[0] == "sorted_at"}
        self.goal_clean = {fact[1] for fact in goal_atoms if fact[0] == "clean"}
        self.goal_seen = {fact[1] for fact in goal_atoms if fact[0] == "place_seen"}
        self.goal_closed = {fact[1] for fact in goal_atoms if fact[0] == "closed"}
        self.goal_tools = {fact[1]: fact[2] for fact in goal_atoms if fact[0] == "tool_at"}
        self.final_station = next((fact[2] for fact in goal_atoms if fact[0] == "robot_at"), None)

    def check_start_places(self):
        """The arm poses are known for one pickup place and one target per object."""
        for _, obj, place in (fact for fact in self.permissions if fact[0] == "object_at"):
            require(obj in OBJECTS, f"{obj} is not in the kitchen scene")
            expected = OBJECTS[obj].place_station if obj in self.sorted else OBJECTS[obj].pickup_station
            require(place == expected, f"{obj} cannot start at {place}, only at its pickup station "
                                       f"{OBJECTS[obj].pickup_station} or already sorted in its tray")
        for name in self.opened:
            require(name in APPLIANCES and ("handle_at", name, APPLIANCES[name].station) in self.permissions,
                    f"the handle of {name} is not where Tiago knows it")
        for tool, place in self.tools.items():
            require(tool in TOOLS and place == OBJECTS[tool].pickup_station, f"{tool} cannot start at {place}")
        for place in self.dirty | (self.kitchen.names("Place") if self.kitchen else set()):
            require(place in (OBJECTS["cokecan_1"].pickup_station, OBJECTS["glass_1"].pickup_station),
                    f"the arm poses for wiping do not fit {place}")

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
        pose, moved = self.object_pose(obj), self.appliances.shift(obj)
        target = [x + y for x, y in zip(OBJECTS[obj].target, moved)]
        return (distance(pose_position(pose), target) < .003 and
                can_upright_error(pose) < .02)

    def verify_sorted(self, label):
        """Every object sorted so far must still be upright at its target."""
        for obj in self.sorted:
            require(self.object_at_target(obj),
                    f"{label}: {obj} moved to {pose_position(self.object_pose(obj))}")

    # --- BT conditions ------------------------------------------------------

    def condition(self, name, robot, obj, location):
        if name == "FoundSurprise":
            return self.findings.surprise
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
        if name == "CanReach":
            return self.can_reach(obj, location)
        if name == "WasSeen":
            return (obj or location) in self.seen
        if name == "IsClean":
            return location in self.clean
        if name == "PlaceIsEmpty":
            source = object_at(location)
            return distance(pose_position(self.object_pose(source.name)), source.source) > .1
        if name == "IsOpen":
            return self.appliances.is_open(obj)
        if name == "IsClosed":
            return self.appliances.is_closed(obj)
        if name == "HoldsHandle":
            return self.appliances.holds(obj)
        if name == "ToolAt":
            return self.tools.get(obj) == location and self.object_at_target(obj)
        raise ValueError("unknown BT condition " + name)

    def can_reach(self, obj, location):
        """Would the hand touch another object? The PDDL facts may be wrong about that."""
        require(self.phase == "ready" and not self.client.attached and
                self.robot_at(OBJECTS[obj].pickup_station) and location == OBJECTS[obj].pickup_station,
                f"reach check of {obj} needs an empty hand at its pickup station")
        touched = self.motions.blocker(obj)
        if touched is None:
            return True
        require(touched in OBJECTS and touched != obj, f"the hand would touch {touched} at {obj}")
        self.remember("blocks", touched, obj)
        self.findings.blocked(touched, obj)
        self.say(f"I cannot reach the {spoken_name(obj)}, because the {spoken_name(touched)} is in the way.")
        return False

    def remember(self, *fact):
        if self.memory:
            self.memory.add(*fact)

    def compared(self, fact, opposite):
        """What a fact that Tiago just found has to do with its memory, as the end of a sentence."""
        return (", as I remembered" if fact in self.remembered else
                ", not as I remembered" if opposite in self.remembered else "")

    def say_what_is_remembered(self):
        if not self.remembered:
            self.say("I do not know this kitchen yet. I will remember what I find.")
            return
        facts = in_words(self.remembered,
                         lambda name: f"the {spoken_name(name)}" if name in OBJECTS else self.place_name(name))
        self.say(f"I was here before. I expect that {facts}. So my plan is: {self.plan_in_words()}.")

    def look_into_glass(self, obj):
        self.verify_source(obj)
        full = self.kitchen.is_full(obj)
        state = ("is_empty", obj), ("contains_liquid", obj)
        self.remember(*state[full])
        self.findings.glass(obj, full, expected_full=obj in self.liquid)
        if full:
            self.liquid.add(obj)
            self.empty.discard(obj)
        else:
            self.liquid.discard(obj)
            self.empty.add(obj)
        as_expected = self.compared(state[full], state[not full]) or (
            "" if self.findings.surprise else ", as I thought")
        self.say(f"I look into the {spoken_name(obj)}: it is {'full' if full else 'empty'}{as_expected}."
                 + (" I have to empty it before I store it." if full else ""))

    def look_at_place(self, location):
        dirty = self.kitchen.is_dirty(location)
        tools = {tool: OBJECTS[tool].pickup_station for tool in TOOLS - self.left}
        expected = True if location in self.dirty else False if location in self.clean else None
        self.findings.place(location, dirty, tools, expected)
        state = ("clean", location), ("dirty", location)
        self.remember(*state[dirty])
        (self.clean if dirty else self.dirty).discard(location)
        (self.dirty if dirty else self.clean).add(location)
        self.say(f"I look at {self.place_name(location)}: it is {'dirty' if dirty else 'clean'}"
                 f"{self.compared(state[dirty], state[not dirty])}. "
                 + ("I do not have to clean it." if not dirty else
                    "But I have nothing to clean it with." if not tools else
                    "I will clean it." if expected else "I set myself a new goal: to clean it."))

    @staticmethod
    def place_name(location):
        return f"the place of the {spoken_name(object_at(location).name)}"

    def plan_in_words(self):
        """The order of the work, for example: first the bottle, then the can."""
        last_steps = ("recycle_can", "store_glass", "load_dishwasher", "serve_drink", "wipe_place")
        order = [f"I clean {self.place_name(step[-1])}" if step[0] == "wipe_place" else f"the {spoken_name(step[2])}"
                 for step in self.plan if step[0] in last_steps]
        order = order or [f"I close the {step[2]}" for step in self.plan if step[0] == "close_appliance"]
        return ("first " if len(order) > 1 else "") + ", then ".join(order)

    def plan_again(self):
        """Correct the facts, plan from the present state, and build the tree for the new plan.

        Every new plan needs something new: a fact is only corrected once, each thing is only
        looked at once, and an object is only given up once. So this comes to an end.
        """
        require(self.findings.surprise, "nothing new was found, so a new plan would not help")
        # An object in the hand is no problem, but a started action must be finished first.
        require(self.phase in ("ready", "picked"), f"no new plan in phase {self.phase}")
        config, done = self.config, self.steps[:self.action_index]
        *_, facts, _ = run_steps(config.domain, config.problem, done)
        self.new_plans += 1
        folder = NEW_PLANS / str(self.new_plans)
        folder.mkdir(parents=True, exist_ok=True)
        problem = folder / "problem.pddl"
        gave_up = self.findings.given_up
        lost_goals = self.findings.write_problem(config.problem, facts, problem)
        lost = {goal[1] for goal in lost_goals if goal[0] == "sorted_at"}
        also = {"sort": [f"the {spoken_name(obj)}" for obj in sorted(lost - self.left)],
                "clean": [self.place_name(goal[1]) for goal in sorted(lost_goals) if goal[0] == "clean"]}
        also = " or ".join(f"{what} {' and '.join(things)}" for what, things in also.items() if things)
        self.left |= lost
        self.follow(load(plan_and_build(replace(config, tree_id=f"NewPlan{self.new_plans}"),
                                        problem, folder, open_scene=False)))
        self.findings = Findings()
        self.events.plan(self.new_plans, self.config, self.steps)
        self.say((f"Then I cannot {also} either. " if also else "") +
                 ("Nothing else is left to do." if not self.plan else
                  f"{'I made' if gave_up else 'I corrected my facts and made'} a new plan"
                  f"{' for the rest' if gave_up else ''} with {len(self.plan)} step{'s' * (len(self.plan) > 1)}: {self.plan_in_words()}."))

    # --- plan bookkeeping ---------------------------------------------------

    def require_plan(self, *action):
        require(self.action_index < len(self.plan), "all PDDL actions already executed")
        expected = self.plan[self.action_index]
        require(action == expected, f"BT action {action} differs from saved action {expected}")

    def require_action(self, action, robot, obj, source, destination):
        """Match the current saved PDDL action, its assignment and its payload."""
        if action == "return_empty":
            self.require_plan(action, robot, source, destination)
            require(self.robot_at(source) or self.motions.stopped,
                    f"empty drive from {source}, but the robot is elsewhere")
            require(not self.client.attached, "empty return requested with attached object")
            return
        require(obj in OBJECTS, f"unknown object {obj}")
        if obj in TOOLS:
            self.require_plan(TOOL_ACTIONS[action], robot, obj, *(p for p in (source, destination) if p))
            return
        if action == "placement":
            self.require_plan(PLACEMENTS[OBJECTS[obj].place_station][1], robot, obj, destination)
        elif action == "empty_glass":
            self.require_plan(action, robot, obj, destination)
            require(("sink_station", destination) in self.permissions, f"no sink at {destination}")
            require(obj in self.liquid, f"{obj} holds no liquid")
        else:
            door = self.behind_door(source)
            if action == "pick_for_sorting" and door:  # the same work, but something has to be open
                require(self.opened[door], f"{obj} is behind the closed door of the {door}")
                action = "take_out_drink"
            self.require_plan(action, robot, obj, source, destination)
        require(self.assignments.get(obj) == destination,
                f"no matching active sorting assignment: {obj} -> {destination}")

    def behind_door(self, place):
        """The appliance in which a place is, or None."""
        return next((fact[2] for fact in self.permissions if fact[:2] == ("inside", place)), None)

    def enter_handle(self, phase, robot, name, station):
        """The same checks for a step with the handle of an appliance."""
        require(name in self.opened, f"there is no {name} to open in this problem")
        # Until the hand has left the handle, the appliance counts as it was before.
        self.require_plan("close_appliance" if self.opened[name] else "open_appliance", robot, name, station)
        require(self.robot_at(station) and not self.client.attached, f"Tiago cannot reach the handle of the {name}")
        require(self.phase == phase, f"this step needs phase {phase}, not {self.phase}")

    def take_handle(self, name):
        """One try, like grasp()."""
        tried = self.tries.get(name, 0)
        misses = tried < self.slips.get(name, 0)
        self.phase = "grasping"
        self.appliances.grasp(name, slips=misses)
        self.phase = "missed" if misses else "handle"
        if misses:
            self.tries[name] = tried + 1
            self.say(f"The handle of the {name} slipped out of my fingers. That was try {tried + 1}.")
        elif tried:
            self.say(f"Now I have the handle of the {name}, at try {tried + 1}.")

    def enter(self, action, phase, robot, obj, source, destination):
        self.require_action(action, robot, obj, source, destination)
        if obj in TOOLS and phase == "moved":
            phase = "picked"  # a tool in the hand can be used, carried on or put back
        require(self.phase == phase, f"{action} step needs phase {phase}, not {self.phase}")

    def complete(self, phase):
        self.phase = phase
        self.action_index += 1

    def classify(self, robot, obj, source, destination):
        route = self.routes.get(obj)
        require(route is not None and destination == route[0],
                f"invalid sorting assignment: {obj} -> {destination}")
        _, candidate, station = route
        require({("valid_destination", obj, destination), (candidate, obj),
                 (station, destination), ("awaiting_classification", obj)} <= self.permissions,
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
        self.say(self.reasons[obj])

    def put_inside(self, obj, place):
        """From now on an object in a drawer moves with it."""
        name = self.behind_door(place)
        if name:
            self.appliances.inside[obj] = name, self.appliances.opening[name]

    def say(self, sentence):
        self.remark = f"TIAGO SAYS: {sentence}"
        self.events.write("say", text=sentence)
        print(self.remark, flush=True)
        if self.bubble:
            self.bubble.show(sentence)

    def pause_to_read(self, seconds=4):
        if self.args.visualize:
            time.sleep(seconds)

    def arrange_start(self):
        """Bring the opened scene into the initial state of the PDDL problem."""
        c = self.client
        for name, is_open in self.opened.items():
            self.appliances.set(name, APPLIANCES[name].opening if is_open else 0.)
        for obj in self.sorted:
            request = ObsPos.Request(obsname=obj, set_pose=self.object_pose(obj))
            (request.set_pose.position.x, request.set_pose.position.y,
             request.set_pose.position.z) = map(float, OBJECTS[obj].target)
            require(c.call("SetObstaclePos", ObsPos, request).response, f"could not move {obj} to its tray")
        base = STATION_BASES[self.start_station]
        c.switch(EMPTY_BASE_CONTROLS)
        c.collisionfree(base, f"start at {self.start_station}")
        c.move(base, f"start at {self.start_station}")
        require(self.robot_at(self.start_station), f"robot does not start at {self.start_station}")
        self.verify_sorted("start")
        for item in self.goals.keys() - self.sorted.keys():
            self.verify_source(item)

    def wait_for_rviz(self, limit=30):
        """RViz draws the scene seconds after Kautham starts it. Do not move unseen."""
        deadline = time.monotonic() + limit
        while "rviz" not in self.client.node.get_node_names():
            if time.monotonic() > deadline:
                print(f"RViz did not appear within {limit} s; continuing", flush=True)
                return
            time.sleep(.2)
        time.sleep(2)  # time to look at the start position

    def verify_source(self, obj):
        require(distance(pose_position(self.object_pose(obj)), OBJECTS[obj].source) < .002,
                f"{obj} not at pickup")

    # --- BT actions ---------------------------------------------------------

    def plan_motion(self, robot, obj, source, destination, motion, settings):
        if motion in HANDLE_MOTIONS:
            self.enter_handle(HANDLE_MOTIONS[motion], robot, obj, destination)
            self.no_way.discard(obj)
            try:
                self.appliances.plan(motion, obj, settings)
            except PlannerUnsolved:
                if motion == "reach_handle":
                    self.no_way.add(obj)
                raise
            return
        require(motion in MOTIONS, f"unknown motion {motion}")
        phase, action = MOTIONS[motion]
        self.enter(action, phase, robot, obj, source, destination)
        if motion == "place" and self.inject_plan_failure_once:
            self.inject_plan_failure_once = False
            raise RuntimeError("controlled pre-motion placement planning failure injected")
        self.no_way.discard(obj)
        try:
            self.motions.plan(motion, obj, settings, (source, destination))
        except PlannerUnsolved:
            if motion == "approach":
                self.no_way.add(obj)
            raise

    def drive(self, motion, *args):
        """Drive, and tell whether Tiago arrived. The tree asks for the place afterwards."""
        phase = self.phase
        # As with a grasp: after any other error the tree can neither plan nor drive again.
        self.phase = "driving"
        try:
            motion(*args)
        except Stopped as stop:
            print(f"STOPPED: {stop}", flush=True)
            self.say("Stop. Something stands in my way. I look for a way round it.")
        self.phase = phase
        return not self.motions.stopped

    def grasp(self, obj):
        """One try. The tree asks afterwards whether the object is in the hand."""
        self.verify_source(obj)
        tried = self.tries.get(obj, 0)
        misses = tried < self.slips.get(obj, 0)
        # Any other error leaves this phase, and then the tree can neither try again nor give up:
        # nobody knows where the arm is.
        self.phase = "grasping"
        self.motions.grasp(obj, slips=misses)
        self.phase = "missed" if misses else "grasped"
        if misses:
            self.tries[obj] = tried + 1
            self.say(f"The {spoken_name(obj)} slipped out of my fingers. That was try {tried + 1}.")
        elif tried:
            self.say(f"Now I have the {spoken_name(obj)}, at try {tried + 1}.")

    def give_up(self, obj):
        """Leave an object for good. A new plan follows, if the main tree allows one."""
        tries, name, hold, stays = self.tries.get(obj, 0), spoken_name(obj), "pick up", "where"
        if obj in APPLIANCES:
            name, hold, stays = f"handle of the {name}", "get hold of", "as"
        else:
            self.verify_source(obj)
        require(tries or obj in self.no_way, f"there is no reason to give up the {name}")
        self.findings.give_up(obj)
        self.left.add(obj)
        self.say((f"I found no way for my arm to the {name}." if obj in self.no_way else
                  f"I tried {tries} times, but I cannot {hold} the {name}.") + f" I leave it {stays} it is.")

    def execute(self, stage, robot, obj, source, destination, motion="", *settings):
        c = self.client
        require(robot == "tiago", "unexpected PDDL robot")
        action = (robot, obj, source, destination)
        if stage == "InitializeScenario":
            require(self.phase == "new", "scenario already initialized")
            prepare(c, self.args)
            c.collisionfree(ARM_HOME, "initial arm home")
            c.move(ARM_HOME, "initial arm home")
            self.arrange_start()
            if self.args.visualize:
                self.wait_for_rviz()
                # Only for the person who watches: Tiago does not see the spots.
                for place in sorted(self.kitchen.names("Place") if self.kitchen else self.dirty):
                    self.spots.show(object_at(place).source, place)
            if self.introduction:
                self.say(self.introduction)
                self.pause_to_read()
            if self.memory:
                self.say_what_is_remembered()
                self.pause_to_read()
            self.phase = "ready"
        elif stage == "ClassifyForSorting":
            self.classify(*action)
        elif stage == "PlanMotion":
            self.plan_motion(*action, motion, settings)
        elif stage == "GraspObject":
            self.enter("pick_for_sorting", "ready", *action)
            self.grasp(obj)
        elif stage == "StepBack" and obj in APPLIANCES:
            self.enter_handle("missed", robot, obj, destination)
            self.appliances.step_back(obj)
            self.phase = "ready"
        elif stage == "StepBack":
            self.enter("pick_for_sorting", "missed", *action)
            self.motions.step_back(obj)
            self.phase = "ready"
        elif stage == "GiveUpObject" and obj in APPLIANCES:
            self.enter_handle("ready", robot, obj, destination)
            self.give_up(obj)
        elif stage == "GraspHandle":
            self.enter_handle("ready", robot, obj, destination)
            if not self.tries.get(obj):
                self.say(f"I {'close' if self.opened[obj] else 'open'} the {spoken_name(obj)}.")
            self.take_handle(obj)
        elif stage == "MoveHandle":
            self.enter_handle("handle", robot, obj, destination)
            self.appliances.move(obj)
            self.verify_sorted(f"after moving the {obj}")
            self.phase = "handle_moved"
        elif stage == "LeaveHandle":
            self.enter_handle("handle_moved", robot, obj, destination)
            self.appliances.leave(obj)
            self.opened[obj] = self.appliances.is_open(obj)
            self.verify_sorted(f"after leaving the {obj}")
            self.tries.pop(obj, None)
            self.complete("ready")
            print(f"{'OPEN' if self.opened[obj] else 'CLOSED'}: {obj}", flush=True)
        elif stage == "GiveUpObject":
            self.enter("pick_for_sorting", "ready", *action)
            self.give_up(obj)
        elif stage == "RetreatWithObject":
            self.enter("pick_for_sorting", "grasped", *action)
            self.motions.retreat(obj)
            self.tools.pop(obj, None)
            self.complete("picked")
        elif stage == "TransportObject":
            self.enter("transport_object", "picked", *action)
            if not self.drive(self.motions.transport, obj, (source, destination)):
                return self.phase
            require(self.robot_at(destination), f"transport missed {destination}")
            self.verify_sorted("after loaded transport")
            self.complete("picked" if obj in TOOLS else "moved")
        elif stage == "WipePlace":
            self.enter("wipe_place", "moved", *action)
            require(destination in self.dirty, f"{destination} is not dirty")
            self.motions.wipe(obj, destination)
            self.dirty.discard(destination)
            self.clean.add(destination)
            if self.spots:
                self.spots.remove(object_at(destination).source, destination)
            self.verify_sorted("after wiping")
            self.complete("picked")
            print(f"WIPED: {destination}", flush=True)
        elif stage == "EmptyGlass":
            self.enter("empty_glass", "moved", *action)
            self.motions.empty(obj)
            self.empty.add(obj)
            self.verify_sorted("after emptying")
            self.complete("moved")
        elif stage in ("RecycleCan", "StoreGlass", "PutBackSponge", "LoadDishwasher", "ServeDrink"):
            self.enter("placement", "moved", *action)
            require(stage == PLACEMENTS[OBJECTS[obj].place_station][0], f"{stage} cannot place {obj}")
            require(obj not in self.liquid, f"{obj} still holds liquid")
            if obj in self.motions.fragile:
                self.say(f"I put the {spoken_name(obj)} down slowly, because it is fragile.")
            self.motions.place(obj)
            self.phase = "released"
        elif stage == "ClearPlacement":
            self.enter("placement", "released", *action)
            self.motions.clear(obj)
            require(self.object_at_target(obj), f"{obj} moved after release")
            self.put_inside(obj, destination)
            if obj in TOOLS:
                self.tools[obj] = destination
            else:
                self.sorted[obj] = self.assignments.pop(obj)
            self.verify_sorted("after placement")
            self.complete("ready")
            if PLACEMENTS[OBJECTS[obj].place_station][0] == "ServeDrink":
                self.say(f"Here is your {spoken_name(obj)}, nice and cold.")
            print(f"{'TOOL BACK' if obj in TOOLS else 'SORT COMPLETE'}: {obj} -> {destination}; "
                  f"pose={pose_position(self.object_pose(obj))}; upright and detached", flush=True)
        elif stage == "ReturnEmpty":
            self.enter("return_empty", "ready", *action)
            if not self.drive(self.motions.return_empty, self.verify_sorted):
                return self.phase
            require(self.robot_at(destination), f"empty return missed {destination}")
            self.complete("ready")
        elif stage in ("LookIntoGlass", "LookAtPlace"):
            require(self.kitchen, "there is nothing to see: the settings file names no kitchen")
            require(self.phase in ("ready", "picked") and self.robot_at(destination),
                    f"Tiago cannot look at {obj or destination} from here")
            if stage == "LookIntoGlass":
                self.require_plan("look_into_glass", robot, obj, destination)
                self.look_into_glass(obj)
            else:
                self.require_plan("look_at_place", robot, destination)
                self.look_at_place(destination)
            self.seen.add(obj or destination)
            self.action_index += 1
        elif stage == "PlanAgain":
            self.pause_to_read()  # the reason is still above the robot
            self.plan_again()
            self.pause_to_read()
        elif stage == "VerifyGoal":
            require(self.action_index == len(self.plan) and self.phase == "ready" and
                    not c.attached and self.assignments.keys() <= self.left and
                    self.goals.items() <= self.sorted.items(),
                    "sorting goals incomplete, active assignment or attached payload remains")
            require(self.goal_clean <= self.clean, f"still dirty: {sorted(self.goal_clean - self.clean)}")
            require(all(map(self.appliances.is_closed, self.goal_closed)), f"not closed: {sorted(self.goal_closed)}")
            require(self.goal_seen <= self.seen, f"not looked at: {sorted(self.goal_seen - self.seen)}")
            if self.kitchen:  # compare with what is really there
                # A request can be for less than the whole kitchen.
                left = (self.kitchen.names("Place") & self.goal_seen - self.clean |
                        self.kitchen.names("Glass") & self.goals.keys() - self.empty)
                require(not left or self.left, f"still dirty or full: {sorted(left)}")
            require(self.goal_tools.items() <= self.tools.items() and all(map(self.object_at_target, self.tools)),
                    "a tool is not back at its place")
            require(self.final_station is None or self.robot_at(self.final_station),
                    f"robot does not end at {self.final_station}")
            self.verify_sorted("final goal")
            self.phase = "done"
            if self.left:
                things = [f"the {spoken_name(obj)}" for obj in sorted(self.left)]
                things += [self.place_name(place).replace("the", "the dirty", 1) for place in sorted(self.dirty)]
                self.say(f"I did what I could. Please help me with {' and '.join(things)}.")
                self.pause_to_read()
        else:
            raise ValueError("unknown BT stage " + stage)
        print(f"BT stage {stage}{' ' + motion if motion else ''}: PASS; "
              f"action={self.action_index}/{len(self.plan)}; phase={self.phase}", flush=True)
        return self.phase

    def tell_progress(self, stage, trouble):
        """For the live view: how far the plan is, and where the objects are now. Never stops a run."""
        if not self.events.out or self.phase == "new":
            return
        try:
            places = {obj: [round(x, 3) for x in pose_position(self.object_pose(obj))] for obj in sorted(self.things)}
            self.events.write("end", stage=stage, trouble=trouble, step=self.action_index, phase=self.phase, things=places)
        except Exception as exc:
            print(f"live view: no event for {stage}: {exc}", flush=True)

    def handle(self, line):
        """Answer one tab-separated BT request."""
        fields = line.split("\t")
        self.remark = ""
        try:
            if fields[0] == "CONDITION":
                require(len(fields) == 5, "BT condition needs name, robot, object, location")
                result = self.condition(*fields[1:])
                print(f"BT condition {' '.join(f for f in fields[1:] if f)}: {result}", flush=True)
                return "\t".join(["TRUE" if result else "FALSE", *([self.remark] if self.remark else [])])
            if fields == ["NEW_TREE"]:
                require(self.new_plans and self.action_index == 0, "there is no new plan to start")
                return f"PASS\t{self.config.tree_file}\t{self.config.tree_id}"
            require(len(fields) == 9, "BT request needs stage, robot, object, source, "
                                      "destination, motion, planner, range, max_time")
            self.events.write("begin", stage=fields[0], motion=fields[5])
            reply = "PASS\t" + self.execute(*fields)
            self.tell_progress(fields[0], "")
            return f"{reply}\t{self.remark}" if self.remark else reply  # shown in the terminal
        except Exception as exc:
            self.tell_progress(fields[0], str(exc))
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
    parser.add_argument("--problem", type=number_or_path, default=1,
                        help="number, or path of a settings file")
    parser.add_argument("--kitchen", help="what Tiago finds in Problem 7: a name in config/kitchens/, or a file")
    parser.add_argument("--memory", metavar="FILE", help="what Tiago found in earlier visits; new findings are added")
    parser.add_argument("--introduction", default="", help="what Tiago says first, for example about a request")
    parser.add_argument("--box", action="store_true", help="a box appears in the way of the first long drive")
    parser.add_argument("--events", metavar="FILE", help="write what happens to this new file, for live_view.py")
    parser.add_argument("--slips", default="", metavar="OBJECT=TIMES",
                        help="how often the hand misses an object first, for example glass=1,can=3")
    args = parser.parse_args()
    if args.delay < 0:
        parser.error("--delay must be nonnegative")
    session = StageSession(problem=args.problem, visualize=args.visualize,
                           delay=args.delay, playback=args.playback,
                           inject_plan_failure_once=args.inject_place_plan_failure_once,
                           kitchen=args.kitchen, slips=args.slips, box=args.box, events=args.events,
                           memory=args.memory, introduction=args.introduction)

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
