"""Check the Behavior Tree files without ROS or Kautham."""

from dataclasses import replace
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory
import unittest
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import tamp_config
import draw_tree
from build_tree import SAME_WORK, SUBTREE_OF_ACTION, main_tree, with_main_tree
from validate_pddl_plan import domain_data, read_expr

BTS = ROOT / "scenarios/kitchen_sorting/BTs"
CONTROL = {"Sequence", "Fallback", "IfThenElse", "Inverter", "SubTree", "RetryUntilSuccessful", "ForceFailure"}
CONDITIONS = {"IsHolding", "HandEmpty", "RobotAt", "IsAssigned", "IsSorted",
              "ContainsLiquid", "IsEmpty", "CanReach", "FoundSurprise", "IsClean",
              "PlaceIsEmpty", "ToolAt", "WasSeen", "IsOpen", "IsClosed", "HoldsHandle"}
MOTION_STAGES = {"GraspObject", "RetreatWithObject", "TransportObject", "EmptyGlass", "RecycleCan",
                 "StoreGlass", "ClearPlacement", "ReturnEmpty", "WipePlace", "PutBackSponge", "StepBack",
                 "GraspHandle", "MoveHandle", "LeaveHandle", "LoadDishwasher", "ServeDrink"}


def trees(name):
    root = ET.parse(BTS / name).getroot()
    return {tree.get("ID"): tree for tree in root.iter("BehaviorTree")}


class BehaviorTreeStructureTest(unittest.TestCase):
    def setUp(self):
        self.shared = trees("sorting_subtrees.xml")

    def test_every_leaf_is_registered_in_the_executor(self):
        source = (ROOT / "scripts/bt_runtime/main.cpp").read_text()
        registered = set()
        for names in re.findall(r"for \(const std::string id : \{(.*?)\}\)", source, re.S):
            registered |= set(re.findall(r'"(\w+)"', names))
        registered |= set(re.findall(r'registerNodeType<\w+>\("(\w+)"', source))
        for path in BTS.glob("*.xml"):
            for tree in ET.parse(path).getroot().iter("BehaviorTree"):
                used = {node.tag for node in tree.iter()} - CONTROL - {"BehaviorTree"}
                self.assertLessEqual(used, registered, path.name)
        self.assertLessEqual(CONDITIONS, registered)

    def test_every_subtree_reference_exists(self):
        for path in BTS.glob("*.xml"):
            known = set(self.shared) | set(trees(path.name))
            for node in ET.parse(path).getroot().iter("SubTree"):
                self.assertIn(node.get("ID"), known, path.name)

    def test_each_task_checks_conditions_before_acting(self):
        for name in set(SUBTREE_OF_ACTION.values()):
            tags = {node.tag for node in self.shared[name].iter()}
            self.assertIn("Fallback", tags, name)
            self.assertTrue(tags & CONDITIONS, name)

    def test_only_planning_is_retried(self):
        """A Fallback over alternatives may hold plan attempts, never started motions."""
        for name in ("PlanArmMotion", "PlanBaseMotion", "PlanCarefulMotion"):
            attempts = list(self.shared[name].find("Fallback"))
            self.assertGreaterEqual(len(attempts), 2)
            self.assertEqual({node.tag for node in attempts}, {"PlanMotion"})
            settings = [(a.get("planner"), a.get("range"), a.get("max_time")) for a in attempts]
            self.assertEqual(len(set(settings)), len(settings), "repeated planner settings")
        for tree in self.shared.values():
            self.assertEqual(len(list(tree.iter("RetryUntilSuccessful"))), tree.get("ID") in self.REPEATED)
            for fallback in tree.iter("Fallback"):
                children = {node.tag for node in fallback}
                self.assertFalse(children & MOTION_STAGES, tree.get("ID"))

    # SubTree: (its planning, the motion, the question afterwards, what makes another try possible)
    REPEATED = {"GraspWithRetries": (("PlanArmMotion", "approach"), "GraspObject", "IsHolding", "StepBack"),
                "TakeHandle": (("PlanArmMotion", "reach_handle"), "GraspHandle", "HoldsHandle", "StepBack"),
                "TransportObjectTask": (("PlanBaseMotion", "transport"), "TransportObject", "RobotAt", "SubTree"),
                "ReturnEmptyTask": (("PlanBaseMotion", "return"), "ReturnEmpty", "RobotAt", "SubTree")}

    def test_a_motion_is_only_repeated_after_a_repair(self):
        """Move, ask whether it worked, and if not step back or plan a new way. Nothing else is repeated."""
        for name, (planning, motion, question, repair) in self.REPEATED.items():
            around = next(node for node in self.shared[name].iter("Sequence")
                          if node.find("RetryUntilSuccessful") is not None)
            plan, retry = list(around)[-2:]
            self.assertEqual((plan.get("ID"), plan.get("motion")), planning)
            self.assertEqual(retry.get("num_attempts"), "3")
            move, check = retry.find("Sequence")
            self.assertEqual((move.tag, check.tag), (motion, "Fallback"))
            self.assertEqual([node.tag for node in check], [question, "ForceFailure"])
            self.assertEqual([node.tag for node in check[1]], [repair])
            if repair == "SubTree":  # the same planning as at the start
                self.assertEqual(check[1][0].attrib, plan.attrib)

    def test_giving_up_never_counts_as_a_success(self):
        """Only the main tree can go on, with a new plan."""
        for tree in self.shared.values():
            failing = {child for node in tree.iter("ForceFailure") for child in node}
            self.assertLessEqual(set(tree.iter("GiveUpObject")), failing)
        tags = [node.tag for node in self.shared["PickForSortingTask"].iter()]
        self.assertEqual(tags.count("GiveUpObject"), 1)

    def test_main_trees_follow_the_saved_plans(self):
        for number in tamp_config.available():
            config = tamp_config.load(number)
            plan = re.findall(r"(?m)^\((\w+) ([^)]*)\)", config.plan.read_text())
            expected = []
            for action, words in plan:
                words = words.split()
                if action == "pick_blocking_object":
                    del words[2]  # the object behind it: the planner needs it, the arm does not
                if action in ("load_dishwasher", "take_out_drink"):
                    del words[-1]  # the appliance has a port of its own
                expected.append((SUBTREE_OF_ACTION[action], tuple(words)))
            actual = []
            chain = next(trees(config.tree_file.name)[config.tree_id].iter("Sequence"))
            for node in chain.findall("SubTree"):
                ports = [node.get(key) for key in ("robot", "object_id", "source", "destination")]
                actual.append((node.get("ID"), tuple(p for p in ports if p)))
            self.assertEqual(actual, expected)

    def test_every_pddl_action_has_a_subtree(self):
        actions = set()
        for number in tamp_config.available():
            actions |= set(domain_data(read_expr(tamp_config.load(number).domain))[3])
        self.assertEqual(set(SUBTREE_OF_ACTION), actions)
        self.assertLessEqual(set(SUBTREE_OF_ACTION.values()), set(self.shared))
        for action, same in SAME_WORK.items():
            self.assertEqual(SUBTREE_OF_ACTION[action], SUBTREE_OF_ACTION[same])

    def test_both_kitchens_use_the_same_subtrees(self):
        """Problem 4 brings a new scene and a new domain, but no new robot behavior."""
        simple, messy = ({node.get("ID") for node in trees(tamp_config.load(number).tree_file.name)
                          [tamp_config.load(number).tree_id].iter("SubTree")} for number in (2, 4))
        self.assertEqual(messy, simple)

    def test_the_way_is_checked_before_every_pick(self):
        tags = [node.tag for node in self.shared["PickForSortingTask"].find("Fallback/Sequence")]
        self.assertLess(tags.index("CanReach"), tags.index("Fallback"))  # the approach is planned in there

    def test_only_a_surprise_leads_to_a_new_plan(self):
        for number in tamp_config.available():
            config = tamp_config.load(number)
            tree = trees(config.tree_file.name)[config.tree_id]
            self.assertEqual(config.plan_again, tree.find(".//PlanAgain") is not None)
            if config.plan_again:
                first, second = tree.find("Fallback")
                self.assertEqual(first[-1].tag, "VerifyGoal")
                self.assertEqual([node.tag for node in second], ["FoundSurprise", "PlanAgain", "RunNewPlan"])

    def test_a_surprise_while_looking_stops_the_plan(self):
        """A plan with looking needs the branch for a new plan, and a kitchen to look at."""
        for name in ("LookIntoGlassTask", "LookAtPlaceTask"):
            look, surprise = self.shared[name].find("Sequence")
            self.assertEqual((look.tag, surprise.tag, surprise[0].tag), ("Fallback", "Inverter", "FoundSurprise"))
        for number in tamp_config.available():
            config = tamp_config.load(number)
            looks = "(look_" in config.plan.read_text()
            self.assertEqual(looks, config.kitchen is not None)
            self.assertLessEqual(looks, config.plan_again)

    def test_the_hand_holds_the_handle_while_the_drawer_moves(self):
        """Take the handle, follow it, leave it, and then ask whether it really is open or closed."""
        for name, question in (("OpenApplianceTask", "IsOpen"), ("CloseApplianceTask", "IsClosed")):
            first, work = self.shared[name].find("Fallback")
            self.assertEqual((first.tag, work[-1].tag), (question, question))
            self.assertEqual([node.get("ID") for node in work.findall("SubTree")], ["TakeHandle", "MoveWithHandle"])
        tags = [node.tag for node in self.shared["MoveWithHandle"].iter() if node.tag in MOTION_STAGES]
        self.assertEqual(tags, ["MoveHandle", "LeaveHandle"])
        for name in ("LoadDishwasherTask", "TakeOutDrinkTask"):
            self.assertEqual(self.shared[name].find(".//IsOpen").get("object_id"), "{appliance}")

    def test_a_tree_that_takes_over_does_not_open_the_scene_again(self):
        config = tamp_config.load(5)
        tree = ET.fromstring(main_tree(config.domain, ["(return_empty tiago glass_storage pickup_area)"],
                                       "NewPlan1", plan_again=True, open_scene=False))
        self.assertIsNone(tree.find(".//InitializeScenario"))
        self.assertEqual([node.tag for node in next(tree.iter("Sequence"))], ["SubTree", "VerifyGoal"])

    def test_saved_trees_are_up_to_date(self):
        for number in tamp_config.available():
            config = tamp_config.load(number)
            self.assertEqual(config.tree_file.read_text(), with_main_tree(config),
                             "run scripts/build_tree.py")

    def test_changed_plan_gives_a_changed_tree(self):
        """A clean glass: the plan has no emptying, so the tree has none either."""
        config = tamp_config.load(2)
        with TemporaryDirectory() as folder:
            problem, plan = Path(folder) / "problem.pddl", Path(folder) / "plan.txt"
            problem.write_text(config.problem.read_text().replace("(contains_liquid glass_1)", "(is_empty glass_1)"))
            plan.write_text(config.plan.read_text().replace("(empty_glass tiago glass_1 glass_storage)\n", ""))
            tree = with_main_tree(replace(config, problem=problem, plan=plan, tree_file=Path(folder) / "new.xml"))
        ET.fromstring(tree.encode())
        self.assertEqual(tree.count("<SubTree"), 10)
        self.assertNotIn("EmptyGlassTask", tree)

    def test_pictures_of_trees_show_every_node(self):
        self.assertEqual(draw_tree.condition_names(), CONDITIONS)
        for file, name, opened, down in draw_tree.REPORT:
            loaded = draw_tree.load(BTS / file)
            lines = draw_tree.dot(loaded, name, opened, down).splitlines()
            nodes = [node for tree in [name, *opened] for node in loaded[tree].iter() if node.tag != "BehaviorTree"]
            self.assertEqual(sum("[label=" in line for line in lines), len(nodes) + 1, name)
            self.assertTrue((draw_tree.PICTURES / f"{name}.png").is_file(), "run scripts/draw_tree.py")


if __name__ == "__main__":
    unittest.main()
