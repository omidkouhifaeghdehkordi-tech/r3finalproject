from pathlib import Path
from tempfile import TemporaryDirectory
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from measure_drives import distances
from validate_pddl_plan import read_expr, replay, sections, validate


class PddlPlanTests(unittest.TestCase):
    def setUp(self):
        self.pddl = ROOT / "scenarios/kitchen_sorting/pddl"

    def test_saved_plans_reach_goals(self):
        cases = (
            ("problem_01_single_can.pddl", "problem_01_plan.txt", 4,
             ["pickup_area", "recycling_area"]),
            ("problem_02_mixed_sorting.pddl", "problem_02_plan.txt", 11,
             ["pickup_area", "glass_pickup_area", "glass_storage", "pickup_area", "recycling_area"]),
            ("problem_03_alternative_start.pddl", "problem_03_plan.txt", 6,
             ["recycling_area", "pickup_area", "recycling_area", "pickup_area"]),
        )
        length_of = distances()
        for problem, plan, length, route in cases:
            with self.subTest(problem=problem):
                steps, cost = replay(self.pddl / "domain.pddl", self.pddl / problem,
                                     self.pddl / "solutions" / plan)
                self.assertEqual(len(steps), length)
                self.assertEqual(cost, sum(length_of[drive] for drive in zip(route, route[1:])))

    def test_problem_distances_are_the_measured_ones(self):
        """The larger problems for the planner comparison use the same network too."""
        problems = sorted(self.pddl.glob("problem_*.pddl")) + \
            sorted((self.pddl / "planner_comparison").glob("*.pddl"))
        self.assertEqual(len(problems), 5)
        for path in problems:
            with self.subTest(problem=path.name):
                facts = sections(read_expr(path))[":init"]
                written = {tuple(fact[1][1:]): int(fact[2]) for fact in facts
                           if fact[0] == "=" and fact[1][0] == "distance"}
                self.assertEqual(written, distances())
                self.assertEqual({tuple(fact[1:]) for fact in facts if fact[0] == "connected"},
                                 set(written))

    # The order the planner chose before distances counted: can first, one step less.
    CAN_FIRST = """(classify_for_sorting tiago cokecan_1 pickup_area recycling_area)
(pick_for_sorting tiago cokecan_1 pickup_area recycling_area)
(transport_object tiago cokecan_1 pickup_area recycling_area)
(recycle_can tiago cokecan_1 recycling_area)
(return_empty tiago recycling_area glass_pickup_area)
(classify_for_sorting tiago glass_1 glass_pickup_area glass_storage)
(pick_for_sorting tiago glass_1 glass_pickup_area glass_storage)
(transport_object tiago glass_1 glass_pickup_area glass_storage)
(empty_glass tiago glass_1 glass_storage)
(store_glass tiago glass_1 glass_storage)
"""

    def test_glass_first_is_one_step_longer_but_a_shorter_drive(self):
        with TemporaryDirectory() as tmp:
            other = Path(tmp) / "can_first.txt"
            other.write_text(self.CAN_FIRST)
            problem = self.pddl / "problem_02_mixed_sorting.pddl"
            steps, cost = replay(self.pddl / "domain.pddl", problem, other)
            chosen, shorter = replay(self.pddl / "domain.pddl", problem,
                                     self.pddl / "solutions/problem_02_plan.txt")
        self.assertEqual(len(chosen), len(steps) + 1)
        self.assertLess(shorter, .75 * cost)

    def test_rejects_wrong_costs(self):
        def drop(text):
            return text.replace("(= (distance glass_storage pickup_area) 59)", "")

        with self.assertRaisesRegex(ValueError, "no value for"):
            self.replay_variant(edit_problem=drop)
        with self.assertRaisesRegex(ValueError, "the replay gives 367"):
            self.replay_variant(edit_plan=lambda text: text.replace("cost = 367", "cost = 100"))
        with self.assertRaisesRegex(ValueError, "metric"):
            self.replay_variant(edit_problem=lambda text: text.replace("minimize", "maximize"))

    def test_rejects_pick_without_colocation(self):
        with TemporaryDirectory() as tmp:
            invalid = Path(tmp) / "invalid_plan.txt"
            invalid.write_text("(classify_for_sorting tiago cokecan_1 pickup_area recycling_area)\n"
                               "(return_empty tiago pickup_area recycling_area)\n"
                               "(pick_for_sorting tiago cokecan_1 pickup_area recycling_area)\n")
            with self.assertRaisesRegex(ValueError, "precondition false"):
                validate(self.pddl / "domain.pddl",
                         self.pddl / "problem_01_single_can.pddl", invalid)

    def test_rejects_wrong_destination(self):
        with TemporaryDirectory() as tmp:
            invalid = Path(tmp) / "invalid_plan.txt"
            invalid.write_text("(classify_for_sorting tiago cokecan_1 pickup_area glass_storage)\n")
            with self.assertRaisesRegex(ValueError, "precondition false"):
                validate(self.pddl / "domain.pddl",
                         self.pddl / "problem_01_single_can.pddl", invalid)

    def test_rejects_pick_without_assignment(self):
        with TemporaryDirectory() as tmp:
            invalid = Path(tmp) / "invalid_plan.txt"
            invalid.write_text("(pick_for_sorting tiago cokecan_1 pickup_area recycling_area)\n")
            with self.assertRaisesRegex(ValueError, "precondition false"):
                validate(self.pddl / "domain.pddl",
                         self.pddl / "problem_02_mixed_sorting.pddl", invalid)

    def replay_variant(self, edit_problem=lambda text: text, edit_plan=lambda text: text):
        """Validate an edited copy of Problem 2 and its saved plan."""
        with TemporaryDirectory() as tmp:
            problem, plan = Path(tmp) / "problem.pddl", Path(tmp) / "plan.txt"
            problem.write_text(edit_problem((self.pddl / "problem_02_mixed_sorting.pddl").read_text()))
            plan.write_text(edit_plan((self.pddl / "solutions/problem_02_plan.txt").read_text()))
            return validate(self.pddl / "domain.pddl", problem, plan)

    def test_glass_with_liquid_must_be_emptied_before_storage(self):
        without = lambda text: text.replace("(empty_glass tiago glass_1 glass_storage)\n", "")
        with self.assertRaisesRegex(ValueError, "precondition false at step 5"):
            self.replay_variant(edit_plan=without)

    def test_clean_glass_is_stored_without_emptying(self):
        clean = lambda text: text.replace("(contains_liquid glass_1)", "(is_empty glass_1)")
        without = lambda text: text.replace("(empty_glass tiago glass_1 glass_storage)\n", "")
        self.assertEqual(len(self.replay_variant(clean, without)), 10)
        with self.assertRaisesRegex(ValueError, "precondition false at step 5"):
            self.replay_variant(clean)

    def test_glass_state_must_be_known(self):
        with self.assertRaisesRegex(ValueError, "either full or empty"):
            self.replay_variant(lambda text: text.replace("(contains_liquid glass_1)", ""))

    def test_rejects_empty_return_while_holding(self):
        with TemporaryDirectory() as tmp:
            invalid = Path(tmp) / "invalid_plan.txt"
            invalid.write_text("(classify_for_sorting tiago cokecan_1 pickup_area recycling_area)\n"
                               "(pick_for_sorting tiago cokecan_1 pickup_area recycling_area)\n"
                               "(return_empty tiago pickup_area recycling_area)\n")
            with self.assertRaisesRegex(ValueError, "precondition false at step 3"):
                validate(self.pddl / "domain.pddl",
                         self.pddl / "problem_01_single_can.pddl", invalid)


if __name__ == "__main__":
    unittest.main()
