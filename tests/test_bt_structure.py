"""Check the Behavior Tree files without ROS or Kautham."""

from pathlib import Path
import re
import unittest
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
BTS = ROOT / "scenarios/kitchen_sorting/BTs"
PLANS = ROOT / "scenarios/kitchen_sorting/pddl/solutions"
CONTROL = {"Sequence", "Fallback", "IfThenElse", "SubTree"}
CONDITIONS = {"IsHolding", "HandEmpty", "RobotAt", "IsAssigned", "IsSorted",
              "ContainsLiquid", "IsEmpty"}
# The SubTree that carries out each PDDL action.
SUBTREE_OF_ACTION = {
    "classify_for_sorting": "ClassifyTask", "pick_for_sorting": "PickForSortingTask",
    "transport_object": "TransportObjectTask", "return_empty": "ReturnEmptyTask",
    "empty_glass": "EmptyGlassTask", "recycle_can": "RecycleCanTask", "store_glass": "StoreGlassTask",
}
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
        for number, name, main in ((1, "problem_01_can_transfer.xml", "KitchenSortingProblem1"),
                                   (2, "problem_02_multi_object_sorting.xml", "KitchenSortingProblem2")):
            plan = re.findall(r"(?m)^\((\w+) ([^)]*)\)",
                              (PLANS / f"problem_{number:02}_plan.txt").read_text())
            expected = [(SUBTREE_OF_ACTION[action], tuple(words.split())) for action, words in plan]
            actual = []
            for node in trees(name)[main].find("Sequence").findall("SubTree"):
                ports = [node.get(key) for key in ("robot", "object_id", "source", "destination")]
                actual.append((node.get("ID"), tuple(p for p in ports if p)))
            self.assertEqual(actual, expected)


if __name__ == "__main__":
    unittest.main()
