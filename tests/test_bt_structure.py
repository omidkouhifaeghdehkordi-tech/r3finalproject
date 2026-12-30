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
from build_tree import SAME_WORK, SUBTREE_OF_ACTION, with_main_tree
from validate_pddl_plan import domain_data, read_expr

BTS = ROOT / "scenarios/kitchen_sorting/BTs"
CONTROL = {"Sequence", "Fallback", "IfThenElse", "SubTree"}
CONDITIONS = {"IsHolding", "HandEmpty", "RobotAt", "IsAssigned", "IsSorted",
              "ContainsLiquid", "IsEmpty"}
MOTION_STAGES = {"GraspObject", "RetreatWithObject", "TransportObject", "EmptyGlass", "RecycleCan",
                 "StoreGlass", "ClearPlacement", "ReturnEmpty"}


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
            self.assertFalse(list(tree.iter("RetryUntilSuccessful")))
            for fallback in tree.iter("Fallback"):
                children = {node.tag for node in fallback}
                self.assertFalse(children & MOTION_STAGES, tree.get("ID"))

    def test_main_trees_follow_the_saved_plans(self):
        for number in tamp_config.available():
            config = tamp_config.load(number)
            plan = re.findall(r"(?m)^\((\w+) ([^)]*)\)", config.plan.read_text())
            expected = []
            for action, words in plan:
                words = words.split()
                if action == "pick_blocking_object":
                    del words[2]  # the object behind it: the planner needs it, the arm does not
                expected.append((SUBTREE_OF_ACTION[action], tuple(words)))
            actual = []
            for node in trees(config.tree_file.name)[config.tree_id].find("Sequence").findall("SubTree"):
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


if __name__ == "__main__":
    unittest.main()
