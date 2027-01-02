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
from finding_out import KITCHENS, Findings, Kitchen, read_slips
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


def surprise_at(step, facts, kitchen, findings, slippery=()):
    """The world of this test: what happens when Tiago tries this step."""
    action, _, *names = step[1:-1].split()
    if action.startswith("pick") and names[0] == "glass_1" and \
            ("object_at", "bottle_1", "bottle_pickup_area") in facts:
        findings.blocked("bottle_1", "glass_1")
    elif action.startswith(("pick", "take")) and names[0] in slippery:
        findings.give_up(names[0])
    elif action == "look_into_glass":
        findings.glass(names[0], kitchen.is_full(names[0]), ("contains_liquid", names[0]) in facts)
    elif action == "look_at_place":
        # After Tiago gave the sponge up, no fact says any more where it is.
        findings.place(names[0], kitchen.is_dirty(names[0]),
                       SPONGE if any(fact[0] == "tool_at" for fact in facts) else {})
    return findings.surprise


def work(kitchen, folder, config=CONFIG, slippery=()):
    """Follow the plans to the end. Return all steps that were done and the number of new plans.

    `slippery`: objects that Tiago never gets hold of. The goals it loses are printed nowhere:
    they are missing in the last problem.
    """
    problem, steps = config.problem, solve(config.problem, SHORTEST)[1]
    done, findings, new_plans = [], Findings(), 0
    while True:
        for index, step in enumerate(steps):
            facts = run_steps(config.domain, problem, steps[:index])[2]
            if surprise_at(step, facts, kitchen, findings, slippery):
                finished = steps[:index + step.startswith("(look")]  # a look is done, a pick is not
                break
        else:
            return done + steps, new_plans, run_steps(config.domain, problem, steps)
        done += finished
        new_plans += 1
        new_problem = Path(folder) / f"problem_{new_plans}.pddl"
        findings.write_problem(problem, run_steps(config.domain, problem, finished)[2], new_problem)
        problem = new_problem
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


class GivingUpTests(unittest.TestCase):
    """Objects that Tiago cannot pick up, after all tries of the tree."""

    def test_slips_are_read_and_mistakes_reported(self):
        names = {"can": "cokecan_1", "glass": "glass_1"}
        self.assertEqual(read_slips("glass=1, can=3", names), {"glass_1": 1, "cokecan_1": 3})
        self.assertEqual(read_slips("", names), {})
        for text in ("glass", "cup=1", "glass=often", "glass=-1"):
            with self.assertRaisesRegex(ValueError, "write, for example, glass=1,can=3; objects: can, glass"):
                read_slips(text, names)

    @unittest.skipUnless(PLANNER, "needs Fast Downward")
    def test_the_others_are_still_sorted(self):
        everything = {"cokecan_1": "recycling_area", "glass_1": "glass_storage"}
        for lost in ((), ("glass_1",), ("cokecan_1",), ("cokecan_1", "glass_1")):
            with self.subTest(lost=lost), TemporaryDirectory() as folder:
                steps, new_plans, (_, _, facts, reached) = work(None, folder, tamp_config.load(2), lost)
                self.assertTrue(reached)
                self.assertEqual(new_plans, len(lost))
                self.assertEqual({fact[1:] for fact in facts if fact[0] == "sorted_at"},
                                 {item for item in everything.items() if item[0] not in lost})
                self.assertFalse([step for step in steps if step.startswith("(pick") and step.split()[2] in lost])

    @unittest.skipUnless(PLANNER, "needs Fast Downward")
    def test_what_depends_on_a_lost_object_is_lost_too(self):
        """Without the bottle the glass is out of reach, and the place under the can stays covered."""
        cases = {("bottle_1",): {"cokecan_1"}, ("cokecan_1",): {"bottle_1", "glass_1"},
                 ("glass_1",): {"cokecan_1", "bottle_1"}, ("bottle_1", "cokecan_1"): set()}
        for lost, sorted_objects in cases.items():
            for name in ("dirty", "clean"):
                with self.subTest(lost=lost, kitchen=name), TemporaryDirectory() as folder:
                    steps, _, (_, _, facts, reached) = work(Kitchen(name), folder, slippery=lost)
                    self.assertTrue(reached)
                    self.assertEqual({fact[1] for fact in facts if fact[0] == "sorted_at"}, sorted_objects)
                    self.assertIn(("tool_at", "sponge_1", "sponge_area"), facts)
                    looked = {step.split()[2][:-1] for step in steps if step.startswith("(look_at_place")}
                    self.assertEqual(looked, {place for thing, place in (("cokecan_1", "pickup_area"),
                                                                         ("glass_1", "glass_pickup_area"))
                                              if thing in sorted_objects})

    @unittest.skipUnless(PLANNER, "needs Fast Downward")
    def test_without_the_sponge_everything_is_still_sorted(self):
        """Found by the reliability test: three misses of the sponge ended the whole work."""
        for glass_place, can_place in ((True, False), (False, True), (True, True)):
            with self.subTest(glass_place=glass_place, can_place=can_place), TemporaryDirectory() as folder:
                kitchen = Kitchen(write_kitchen(folder, True, glass_place, can_place))
                steps, new_plans, (_, _, facts, reached) = work(kitchen, folder, slippery=("sponge_1",))
                self.assertTrue(reached)
                # The bottle in the way, the full glass, the first dirty place, the sponge.
                self.assertEqual(new_plans, 4)
                self.assertEqual(len([fact for fact in facts if fact[0] == "sorted_at"]), 3)
                self.assertTrue([fact for fact in facts if fact[0] == "dirty"])  # it knows what it left
                self.assertFalse([step for step in steps if "sponge_1" in step])


if __name__ == "__main__":
    unittest.main()
