"""What Tiago finds out in Problem 7, without ROS or Kautham."""

from itertools import product
import os
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import tamp_config
from finding_out import KITCHENS, Findings, Kitchen
from plan_tasks import SHORTEST, solve
from validate_pddl_plan import read_expr, run_steps, sections, with_new_state

PLANNER = os.environ.get("FAST_DOWNWARD") or shutil.which("fast-downward") or shutil.which("fast-downward.py")
CONFIG = tamp_config.load(7)
SPONGE = {"sponge_1": "sponge_area"}


def write_kitchen(folder, full, glass_place, can_place):
    path = Path(folder) / "kitchen.xml"
    path.write_text(f'''<Kitchen>
    <Glass name="glass_1" contents="{'liquid' if full else 'nothing'}" />
    <Place name="glass_pickup_area" surface="{'dirty' if glass_place else 'clean'}" />
    <Place name="pickup_area" surface="{'dirty' if can_place else 'clean'}" />
</Kitchen>''')
    return path


def surprise_at(step, facts, kitchen, findings):
    """The world of this test: what happens when Tiago tries this step."""
    action, _, *names = step[1:-1].split()
    if action.startswith("pick") and names[0] == "glass_1" and \
            ("object_at", "bottle_1", "bottle_pickup_area") in facts:
        findings.blocked("bottle_1", "glass_1")
    elif action == "look_into_glass":
        findings.glass(names[0], kitchen.is_full(names[0]), ("contains_liquid", names[0]) in facts)
    elif action == "look_at_place":
        findings.place(names[0], kitchen.is_dirty(names[0]), SPONGE)
    return findings.surprise


def work(kitchen, folder):
    """Follow the plans to the end. Return all steps that were done and the number of new plans."""
    problem, steps = CONFIG.problem, solve(CONFIG.problem, SHORTEST)[1]
    done, findings, new_plans = [], Findings(), 0
    while True:
        for index, step in enumerate(steps):
            facts = run_steps(CONFIG.domain, problem, steps[:index])[2]
            if surprise_at(step, facts, kitchen, findings):
                finished = steps[:index + step.startswith("(look")]  # a look is done, a pick is not
                break
        else:
            return done + steps, new_plans, run_steps(CONFIG.domain, problem, steps)
        done += finished
        new_plans += 1
        facts = findings.corrected(run_steps(CONFIG.domain, problem, finished)[2])
        text = with_new_state(problem, facts, findings.goals)
        problem = Path(folder) / f"problem_{new_plans}.pddl"
        problem.write_text(text)
        steps, findings = solve(problem, SHORTEST)[1], Findings()


class KitchenTests(unittest.TestCase):
    def test_both_kitchens_can_be_read(self):
        self.assertEqual({path.stem for path in KITCHENS.glob("*.xml")}, {"clean", "dirty"})
        dirty, clean = Kitchen("dirty"), Kitchen("clean")
        self.assertTrue(dirty.is_full("glass_1") and dirty.is_dirty("glass_pickup_area"))
        self.assertFalse(dirty.is_dirty("pickup_area"))
        self.assertFalse(clean.names("Glass") | clean.names("Place"))

    def test_mistakes_in_a_kitchen_file_are_reported(self):
        with self.assertRaisesRegex(ValueError, "no kitchen tidy; available: clean, dirty"):
            Kitchen("tidy")
        with self.assertRaisesRegex(ValueError, "says nothing about recycling_area"):
            Kitchen("clean").is_dirty("recycling_area")
        with TemporaryDirectory() as folder:
            path = write_kitchen(folder, True, True, True)
            path.write_text(path.read_text().replace('"dirty"', '"wet"', 1))
            with self.assertRaisesRegex(ValueError, "Place needs a name and one of surface=dirty, surface=clean"):
                Kitchen(path)


class FindingsTests(unittest.TestCase):
    def setUp(self):
        self.facts = run_steps(CONFIG.domain, CONFIG.problem, [])[2]

    def test_the_problem_does_not_give_the_answers(self):
        self.assertFalse({fact[0] for fact in self.facts} & {"dirty", "clean", "blocks", "contains_liquid",
                                                             "contents_seen", "place_seen"})
        self.assertNotIn("clean", str(sections(read_expr(CONFIG.problem))[":goal"]))

    def test_what_was_expected_is_no_surprise(self):
        findings = Findings()
        findings.glass("glass_1", full=False, expected_full=False)
        findings.place("pickup_area", False, SPONGE)
        self.assertFalse(findings.surprise or findings.goals)
        self.assertEqual(findings.corrected(self.facts) - self.facts, {("clean", "pickup_area")})

    def test_dirt_becomes_a_goal(self):
        findings = Findings()
        findings.place("pickup_area", True, SPONGE)
        self.assertTrue(findings.surprise)
        text = with_new_state(CONFIG.problem, findings.corrected(self.facts), findings.goals)
        for goal in ("(clean pickup_area)", "(tool_at sponge_1 sponge_area)", "(sorted_at glass_1 glass_storage)"):
            self.assertIn(goal, text.split(":goal")[1])

    def test_the_same_thing_cannot_be_found_twice(self):
        findings = Findings()
        findings.blocked("bottle_1", "glass_1")
        corrected = findings.corrected(self.facts)
        with self.assertRaisesRegex(ValueError, "already known"):
            findings.corrected(corrected)

    @unittest.skipUnless(PLANNER, "needs Fast Downward")
    def test_every_kitchen_ends_sorted_and_clean(self):
        for full, glass_place, can_place in product((True, False), repeat=3):
            with self.subTest(full=full, glass_place=glass_place, can_place=can_place), \
                    TemporaryDirectory() as folder:
                kitchen = Kitchen(write_kitchen(folder, full, glass_place, can_place))
                steps, new_plans, (_, _, facts, reached) = work(kitchen, folder)
                actions = [step[1:].split()[0] for step in steps]
                self.assertTrue(reached)
                self.assertEqual(new_plans, 1 + full + glass_place + can_place)
                self.assertEqual(actions.count("empty_glass"), full)
                self.assertEqual(actions.count("wipe_place"), glass_place + can_place)
                # It fetches the sponge at once: it cannot know that the next place is dirty too.
                self.assertEqual(actions.count("take_sponge"), glass_place + can_place)
                self.assertEqual(actions.count("look_at_place"), 2)
                self.assertFalse({fact for fact in facts if fact[0] in ("dirty", "contains_liquid")})


if __name__ == "__main__":
    unittest.main()
