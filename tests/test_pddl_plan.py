from pathlib import Path
from tempfile import TemporaryDirectory
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from measure_drives import APPLIANCE_DRIVES, DRIVES, distances
from plan_tasks import domain_of
from validate_pddl_plan import (read_expr, replay, run_steps, sections, typed, validate,
                                with_new_state)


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
            ("problem_04_messy_kitchen.pddl", "problem_04_plan.txt", 17,
             ["pickup_area", "bottle_pickup_area", "recycling_area", "pickup_area", "glass_pickup_area",
              "glass_storage", "pickup_area", "recycling_area"]),
            ("problem_05_wrong_belief.pddl", "problem_05_plan.txt", 16,
             ["pickup_area", "glass_pickup_area", "glass_storage", "bottle_pickup_area", "recycling_area",
              "pickup_area", "recycling_area"]),
            ("problem_07_finding_out.pddl", "problem_07_plan.txt", 18,
             ["pickup_area", "recycling_area", "sponge_area", "glass_pickup_area", "glass_storage",
              "bottle_pickup_area", "recycling_area"]),
        )
        length_of = distances()
        for problem, plan, length, route in cases:
            with self.subTest(problem=problem):
                steps, cost = replay(domain_of(self.pddl / problem), self.pddl / problem,
                                     self.pddl / "solutions" / plan)
                self.assertEqual(len(steps), length)
                self.assertEqual(cost, sum(length_of[drive] for drive in zip(route, route[1:])))

    def test_problem_distances_are_the_measured_ones(self):
        """The larger problems for the planner comparison use the same network too."""
        problems = sorted(self.pddl.glob("problem_*.pddl")) + \
            sorted((self.pddl / "planner_comparison").glob("*.pddl"))
        self.assertGreaterEqual(len(problems), 8)
        for path in problems:
            with self.subTest(problem=path.name):
                data = sections(read_expr(path))
                facts = data[":init"]
                stations = {name for name, kind in typed(data[":objects"]).items() if kind == "location"}
                written = {tuple(fact[1][1:]): int(fact[2]) for fact in facts
                           if fact[0] == "=" and fact[1][0] == "distance"}
                measured = distances(APPLIANCE_DRIVES if "appliance" in typed(data[":objects"]).values() else DRIVES)
                self.assertEqual(written, {drive: length for drive, length in measured.items()
                                           if stations.issuperset(drive)})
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

    def replay_variant(self, edit_problem=lambda text: text, edit_plan=lambda text: text,
                       name="problem_02_mixed_sorting"):
        """Validate an edited copy of a problem (default: 2) and its saved plan."""
        with TemporaryDirectory() as tmp:
            problem, plan = Path(tmp) / "problem.pddl", Path(tmp) / "plan.txt"
            problem.write_text(edit_problem((self.pddl / f"{name}.pddl").read_text()))
            plan.write_text(edit_plan((self.pddl / f"solutions/{name[:10]}_plan.txt").read_text()))
            return validate(domain_of(problem), problem, plan)

    def test_a_blocked_glass_cannot_be_picked(self):
        messy = "problem_04_messy_kitchen"
        lines = (self.pddl / "solutions/problem_04_plan.txt").read_text().splitlines()
        # Problem 2 done first in the messy kitchen, as if the bottle were not there.
        glass_first = "\n".join(["(return_empty tiago pickup_area glass_pickup_area)", *lines[7:9]])
        with self.assertRaisesRegex(ValueError, "precondition false at step 3: .pick_for_sorting tiago glass_1"):
            self.replay_variant(edit_plan=lambda _: glass_first, name=messy)
        # Picking the bottle like any other object does not say that the glass is free now.
        plain = lambda text: text.replace("(pick_blocking_object tiago bottle_1 glass_1 ",
                                          "(pick_for_sorting tiago bottle_1 ")
        with self.assertRaisesRegex(ValueError, "precondition false at step 9: .pick_for_sorting tiago glass_1"):
            self.replay_variant(edit_plan=plain, name=messy)

    def test_a_place_is_wiped_after_its_object_is_gone(self):
        domain, problem = self.pddl / "domain_cleaning.pddl", self.pddl / "problem_06_wipe_counter.pddl"
        too_early = ["(return_empty tiago pickup_area sponge_area)", "(take_sponge tiago sponge_1 sponge_area)",
                     "(carry_sponge tiago sponge_1 sponge_area pickup_area)"]
        self.assertIn(("holding_tool", "tiago", "sponge_1"), run_steps(domain, problem, too_early)[2])
        with self.assertRaisesRegex(ValueError, "precondition false at step 4: .wipe_place"):
            run_steps(domain, problem, [*too_early, "(wipe_place tiago sponge_1 pickup_area)"])
        with self.assertRaisesRegex(ValueError, "precondition false at step 4: .classify_for_sorting"):
            run_steps(domain, problem, [*too_early, "(classify_for_sorting tiago cokecan_1 pickup_area recycling_area)"])

    def test_wiping_goals_make_the_plan_longer(self):
        """The first 17 steps sort like Problem 4, the rest is wiping."""
        steps = [step.split()[0][1:] for step in validate(
            self.pddl / "domain_cleaning.pddl", self.pddl / "problem_06_wipe_counter.pddl",
            self.pddl / "solutions/problem_06_plan.txt")]
        self.assertEqual(steps.count("wipe_place"), 2)
        wiping = steps[steps.index("take_sponge"):]
        self.assertEqual(wiping, ["take_sponge", "carry_sponge", "wipe_place", "carry_sponge", "wipe_place",
                                  "carry_sponge", "put_back_sponge"])
        self.assertEqual(steps.count("pick_for_sorting") + steps.count("pick_blocking_object"), 3)

    def test_the_wrong_belief_can_be_corrected_during_the_plan(self):
        """What the robot does in Problem 5: correct the facts and plan from there."""
        domain, believed = self.pddl / "domain_messy.pddl", self.pddl / "problem_05_wrong_belief.pddl"
        truth = run_steps(domain, self.pddl / "problem_04_messy_kitchen.pddl", [])[2]

        def corrected(facts):
            return facts - {("reachable", "glass_1")} | {("blocks", "bottle_1", "glass_1")}

        self.assertEqual(corrected(run_steps(domain, believed, [])[2]), truth)
        plan = (self.pddl / "solutions/problem_05_plan.txt").read_text().splitlines()
        *done, pick = plan[:4]
        self.assertTrue(pick.startswith("(pick_for_sorting tiago glass_1 "))
        steps, cost, facts, reached = run_steps(domain, believed, done)
        self.assertEqual((len(steps), cost, reached), (3, 51, False))
        with TemporaryDirectory() as tmp:
            problem = Path(tmp) / "problem.pddl"
            problem.write_text(with_new_state(believed, corrected(facts)))
            self.assertEqual(run_steps(domain, problem, [])[2], corrected(facts))
            with self.assertRaisesRegex(ValueError, "precondition false at step 1"):
                run_steps(domain, problem, [pick])
            # The bottle first, and nothing that was already done is done again.
            rest = ["(return_empty tiago glass_pickup_area bottle_pickup_area)",
                    "(classify_for_sorting tiago bottle_1 bottle_pickup_area recycling_area)",
                    "(pick_blocking_object tiago bottle_1 glass_1 bottle_pickup_area recycling_area)",
                    "(transport_object tiago bottle_1 bottle_pickup_area recycling_area)",
                    "(recycle_item tiago bottle_1 recycling_area)",
                    "(return_empty tiago recycling_area glass_pickup_area)", pick]
            self.assertIn(("holding", "tiago", "glass_1"), run_steps(domain, problem, rest)[2])

    def test_blocked_and_reachable_exclude_each_other(self):
        both = lambda text: text.replace("(reachable bottle_1)", "(reachable bottle_1) (reachable glass_1)")
        with self.assertRaisesRegex(ValueError, "cannot be reachable and blocked: glass_1"):
            self.replay_variant(both, name="problem_04_messy_kitchen")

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

    def test_a_drawer_is_opened_before_the_hand_is_full(self):
        """The planner has to find this out: a hand with a glass in it cannot open anything."""
        problem = self.pddl / "problem_08_dishwasher.pddl"
        domain, steps = domain_of(problem), replay(domain_of(problem), problem,
                                                   self.pddl / "solutions/problem_08_plan.txt")[0]
        names = [step[1:].split()[0] for step in steps]
        taken = next(i for i, step in enumerate(steps) if step.startswith("(pick_for_sorting tiago glass_1"))
        self.assertLess(names.index("open_appliance"), taken)
        self.assertLess(names.index("empty_glass"), names.index("load_dishwasher"))
        self.assertLess(names.index("load_dishwasher"), names.index("close_appliance"))
        without = [step for step in steps if "open_appliance" not in step]
        with self.assertRaisesRegex(ValueError, "precondition false at step .*load_dishwasher"):
            run_steps(domain, problem, without)
        self.assertFalse(run_steps(domain, problem, steps[:names.index("close_appliance")])[3])

    def test_the_fridge_is_closed_after_serving(self):
        """A hand with the drink in it cannot close the door, so Tiago has to come back."""
        problem = self.pddl / "problem_09_cold_drink.pddl"
        domain, steps = domain_of(problem), replay(domain_of(problem), problem,
                                                   self.pddl / "solutions/problem_09_plan.txt")[0]
        drink = [step[1:].split()[0] for step in steps if "fridge" in step or "drink" in step]
        self.assertEqual([name for name in drink if name not in ("return_empty", "classify_for_sorting")],
                         ["open_appliance", "take_out_drink", "transport_object", "serve_drink", "close_appliance"])
        taken = next(i for i, step in enumerate(steps) if "take_out_drink" in step)
        with self.assertRaisesRegex(ValueError, "precondition false"):
            run_steps(domain, problem, [step for step in steps if "open_appliance tiago fridge" not in step])
        with self.assertRaisesRegex(ValueError, "precondition false"):  # not through the closed door
            run_steps(domain, problem, steps[:taken] + ["(pick_for_sorting tiago drink_1 fridge_shelf serving_area)"])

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
