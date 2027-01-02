"""What Tiago remembers from earlier visits, without ROS or Kautham."""

import csv
import os
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from compare_memory import CONFIG, KITCHENS, TABLE, facts_of, visit, words
from finding_out import Findings
from kitchen_memory import DOMAIN, Memory, in_words, most_often, remembered_problem
from plan_tasks import SHORTEST, domain_of, solve
from validate_pddl_plan import goals_of, run_steps

PLANNER = os.environ.get("FAST_DOWNWARD") or shutil.which("fast-downward") or shutil.which("fast-downward.py")
ALL_DIRTY, ALL_CLEAN = (True, True, True), (False, False, False)


class MemoryTests(unittest.TestCase):
    def test_it_expects_what_it_found_most_often(self):
        self.assertEqual(most_often("aab"), "a")
        self.assertEqual(most_often("ab"), "b")  # a draw: the newest
        self.assertEqual(most_often("abba"), "a")

    def test_findings_are_kept_in_a_file(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "new/memory.jsonl"
            self.assertEqual(Memory(path).expected(), {})
            for fact in (("dirty", "pickup_area"), ("clean", "pickup_area"), ("clean", "pickup_area"),
                         ("is_empty", "glass_1")):
                Memory(path).add(*fact)  # every time as in a new run
            self.assertEqual(Memory(path).expected(), {("clean", "pickup_area"): (2, 3), ("is_empty", "glass_1"): (1, 1)})
            with self.assertRaisesRegex(ValueError, "nothing to remember"):
                Memory(path).add("robot_at", "tiago", "pickup_area")

    def test_words(self):
        facts = {("clean", "table"), ("dirty", "floor"), ("blocks", "bottle", "glass")}
        self.assertEqual(in_words(facts, "the {}".format),
                         "the bottle stands in front of the glass, the floor is dirty and the table is clean")
        self.assertEqual(in_words([("is_empty", "glass")], "the {}".format), "the glass is empty")


class RememberedProblemTests(unittest.TestCase):
    def problem(self, folder, answers):
        path = Path(folder) / "problem.pddl"
        remembered_problem(CONFIG.problem, facts_of(answers) if answers else [], path)
        self.assertEqual(domain_of(path), DOMAIN)
        return path

    def test_what_is_remembered_becomes_facts_and_goals(self):
        with TemporaryDirectory() as folder:
            path = self.problem(folder, (True, True, False))
            facts = run_steps(DOMAIN, path, [])[2]
            self.assertLessEqual({("blocks", "bottle_1", "glass_1"), ("contains_liquid", "glass_1"),
                                  ("dirty", "glass_pickup_area"), ("clean", "pickup_area")}, facts)
            self.assertFalse(facts & {("reachable", "glass_1"), ("is_empty", "glass_1")})
            # Tiago still has to look everywhere, and it only gives itself a goal for the dirty place.
            self.assertEqual(set(goals_of(path)) - set(goals_of(CONFIG.problem)),
                             {("clean", "glass_pickup_area"), ("tool_at", "sponge_1", "sponge_area")})

    @unittest.skipUnless(PLANNER, "needs Fast Downward")
    def test_without_a_memory_the_plan_is_that_of_problem_7(self):
        with TemporaryDirectory() as folder:
            self.assertEqual(solve(self.problem(folder, None), SHORTEST)[2], solve(CONFIG.problem, SHORTEST)[2])

    @unittest.skipUnless(PLANNER, "needs Fast Downward")
    def test_it_looks_before_it_wipes(self):
        with TemporaryDirectory() as folder:
            steps = solve(self.problem(folder, ALL_DIRTY), SHORTEST)[1]
            for place in ("pickup_area", "glass_pickup_area"):
                self.assertLess(steps.index(f"(look_at_place tiago {place})"),
                                steps.index(f"(wipe_place tiago sponge_1 {place})"))

    def test_a_remembered_place_is_a_surprise_only_if_it_changed(self):
        tools = {"sponge_1": "sponge_area"}
        for dirty, expected, surprise in ((True, True, False), (False, False, False),
                                          (True, False, True), (False, True, True)):
            with self.subTest(dirty=dirty, expected=expected):
                findings = Findings()
                findings.place("pickup_area", dirty, tools, expected)
                self.assertEqual(findings.surprise, surprise)
                self.assertEqual(bool(findings.true), surprise)


class VisitTests(unittest.TestCase):
    @unittest.skipUnless(PLANNER, "needs Fast Downward")
    def test_a_right_memory_needs_no_new_plan(self):
        for answers in KITCHENS:
            with self.subTest(kitchen=words(answers)), TemporaryDirectory() as folder:
                self.assertEqual(visit(answers, answers, folder)[0], 0)

    @unittest.skipUnless(PLANNER, "needs Fast Downward")
    def test_a_wrong_memory_still_ends_right(self):
        """visit() raises an error if a goal is not reached."""
        for answers, memory in ((ALL_DIRTY, ALL_CLEAN), (ALL_CLEAN, ALL_DIRTY), ((True, False, True), (False, True, False))):
            with self.subTest(kitchen=words(answers)), TemporaryDirectory() as folder:
                self.assertGreaterEqual(visit(answers, memory, folder)[0], 1)

    def test_the_saved_table(self):
        """Every memory, also a wrong one, saves driving in every kitchen."""
        with TABLE.open() as file:
            rows = list(csv.DictReader(file))
        self.assertEqual(len(rows), 72)
        for kitchen in map(words, KITCHENS):
            metres = {row["remembered"]: float(row["metres"]) for row in rows if row["kitchen"] == kitchen}
            without = metres.pop("nothing")
            self.assertEqual(min(metres.values()), metres[kitchen])
            self.assertLess(max(metres.values()), without)


if __name__ == "__main__":
    unittest.main()
