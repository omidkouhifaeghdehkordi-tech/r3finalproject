from pathlib import Path
from tempfile import TemporaryDirectory
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from validate_pddl_plan import validate


class PddlPlanTests(unittest.TestCase):
    def setUp(self):
        self.pddl = ROOT / "scenarios/kitchen_sorting/pddl"

    def test_saved_plans_reach_goals(self):
        cases = (
            ("problem_01_single_can.pddl", "problem_01_plan.txt", 4),
            ("problem_02_mixed_sorting.pddl", "problem_02_plan.txt", 9),
            ("problem_03_alternative_start.pddl", "problem_03_plan.txt", 6),
        )
        for problem, plan, length in cases:
            with self.subTest(problem=problem):
                steps = validate(self.pddl / "domain.pddl", self.pddl / problem,
                                 self.pddl / "solutions" / plan)
                self.assertEqual(len(steps), length)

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
