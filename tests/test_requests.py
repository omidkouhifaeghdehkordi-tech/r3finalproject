"""Requests in words, without ROS or Kautham. The reasoner is only needed for the last tests."""

from dataclasses import replace
import importlib.util
import os
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import tamp_config
from compare_memory import KITCHENS, facts_of, work, write_kitchen
from finding_out import Kitchen
from kitchen_memory import DOMAIN, remembered_problem
from understand_request import ACTIONS, SAME_AS, THINGS, NotUnderstood, expression, parse, plan, understand

PLANNER = os.environ.get("FAST_DOWNWARD") or shutil.which("fast-downward") or shutil.which("fast-downward.py")
REASONER = importlib.util.find_spec("owlready2") and shutil.which("java")


def short(request):
    """[(action, things, places of, except)]"""
    return [(part.action, part.things, "all" if part.all_places else part.places_of, part.but_not)
            for part in parse(request)]


class WordTests(unittest.TestCase):
    def test_a_description_becomes_a_class(self):
        for words, text in (("everything", "MovableObject"), ("the can", "MovableObject and Can"),
                            ("everything fragile", "MovableObject and FragileItem"),
                            ("the cold drink from the fridge",
                             "MovableObject and (located_at value fridge) and Drink and ColdDrink"),
                            ("the plastic bottle", "MovableObject and (made_of some Plastic) and Bottle"),
                            ("everything made of plastic", "MovableObject and (made_of some Plastic)"),
                            ("everything made of glass", "MovableObject and (made_of some GlassMaterial)"),
                            ("the drinking glass", "MovableObject and DrinkingGlass"),
                            ("used things on the island",
                             "MovableObject and (located_at value island) and UsedItem")):
            with self.subTest(words=words):
                self.assertEqual(expression(words), text)

    def test_a_request_is_cut_into_parts(self):
        for request, parts in {
            "Please put away the glass and the can!": [("put away", ["the glass", "the can"], [], [])],
            "can you bring me a can": [("bring me", ["a can"], [], [])],
            "recycle the can, and then bring me a drink": [("recycle", ["the can"], [], []),
                                                           ("bring me", ["a drink"], [], [])],
            "put away everything except the glass and the bottle":
                [("put away", ["everything"], [], ["the glass", "the bottle"])],
            "wipe the place of the can and the place of the glass": [("wipe", [], ["the can", "the glass"], [])],
            "put the glass and the can away": [("put away", ["the glass", "the can"], [], [])],
            "put away the glass and throw all cans away": [("put away", ["the glass"], [], []),
                                                           ("throw away", ["all cans"], [], [])],
            "I'm thirsty": [("bring me", ["a drink"], [], [])],
            "Tidy up the kitchen": [("put away", ["everything"], [], []), ("wipe", [], "all", [])],
        }.items():
            with self.subTest(request=request):
                self.assertEqual(short(request), parts)

    def test_what_is_not_understood_is_said(self):
        for request, answer in {"paint the wall": "do not know what to do with 'paint the wall'",
                                "recycle the purple can": "do not know the word 'purple'",
                                "bring me": "What shall I bring. For example: bring me a drink",
                                "wipe the can": "can only wipe places", "please": "heard no request"}.items():
            with self.subTest(request=request), self.assertRaisesRegex(NotUnderstood, answer):
                parse(request)

    def test_every_word_is_in_the_ontology(self):
        """A class that only some kitchens have, such as Drink, is in the file of Problem 9."""
        text = (ROOT / "ontologies/problem_09_initial.owl").read_text() + \
            (ROOT / "ontologies/problem_06_initial.owl").read_text()
        names = {name for meaning in THINGS.values() for name in meaning.split() if name not in ("some", "value")}
        names |= {kind for kind in ACTIONS.values() if kind and kind != "WIPE"}
        for name in names:
            self.assertIn(f"#{name}\"", text, name)

    def test_the_other_ways_to_say_it_are_understood(self):
        for request in ("tidy", "clean up", "tidy the kitchen", *(words for words in SAME_AS if words.replace(" ", "").isalpha())):
            with self.subTest(request=request):
                self.assertTrue(parse(request))


CLASSES = {"MovableObject": {"cokecan_1", "glass_1", "drink_1", "bottle_1"}, "MovableObject and Can": {"cokecan_1"},
           "MovableObject and DrinkingGlass": {"glass_1"}, "MovableObject and Drink": {"drink_1"},
           "MovableObject and FragileItem": {"glass_1"}, "MovableObject and TooHeavyItem": set()}


def found(_, expressions):
    return {text: CLASSES[text] for text in expressions}


HAND_EMPTY = ("hand_empty", "tiago")  # always asked for


class MeaningTests(unittest.TestCase):
    """The kitchens of the problems, with a fixed answer in place of the reasoner."""

    def goals(self, problem, request):
        return understand(tamp_config.load(problem), request, found).goals - {HAND_EMPTY}

    def test_goals(self):
        doors = {("closed", "dishwasher"), ("closed", "fridge")}
        sponge = ("tool_at", "sponge_1", "sponge_area")
        for problem, request, goals in (
            (9, "bring me a drink", {("sorted_at", "drink_1", "serving_area"), *doors}),
            (9, "put away everything", {("sorted_at", "glass_1", "dishwasher_rack"),
                                        ("sorted_at", "cokecan_1", "recycling_area"), *doors}),
            (2, "put away everything fragile", {("sorted_at", "glass_1", "glass_storage")}),
            (2, "put away everything except the can", {("sorted_at", "glass_1", "glass_storage")}),
            (6, "wipe the place of the can", {("clean", "pickup_area"), sponge}),
            (7, "wipe the place of the can", {("place_seen", "pickup_area"), sponge}),  # it has to look first
        ):
            with self.subTest(problem=problem, request=request):
                self.assertEqual(self.goals(problem, request), goals)

    def test_the_ontology_has_the_last_word(self):
        understood = understand(tamp_config.load(9), "recycle the can and the drink", found)
        self.assertNotIn(("sorted_at", "drink_1", "recycling_area"), understood.goals)
        self.assertRegex(understood.sentence, "I do not recycle the drink. The drink belongs in the serving area, because")

    def test_nothing_to_do_is_no_plan(self):
        for problem, request, answer in ((9, "bring me the glass", "do not bring the drinking glass to you"),
                                         (9, "throw away everything heavy", "find nothing here"),
                                         (9, "wipe the counter", "no sponge"),
                                         (3, "put away the glass", "already where it belongs"),
                                         (6, "wipe the place of the bottle", "not dirty")):
            CLASSES.setdefault("MovableObject and Bottle", {"bottle_1"})
            with self.subTest(request=request), self.assertRaisesRegex(NotUnderstood, answer):
                self.goals(problem, request)

    def test_what_tiago_remembers_is_checked(self):
        """In Problem 7 with a memory, a place that should be clean is looked at as well."""
        config = tamp_config.load(7)
        with TemporaryDirectory() as folder:
            problem = Path(folder) / "problem.pddl"
            remembered_problem(config.problem, {("clean", "pickup_area"): (1, 1),
                                                ("dirty", "glass_pickup_area"): (1, 1)}, problem)
            goals = understand(replace(config, problem=problem), "wipe the counter", found).goals - {HAND_EMPTY}
        self.assertEqual(goals, {("place_seen", "pickup_area"), ("clean", "glass_pickup_area"),
                                 ("tool_at", "sponge_1", "sponge_area")})

    @unittest.skipUnless(PLANNER, "needs Fast Downward")
    def test_the_planner_adds_what_else_is_needed(self):
        with TemporaryDirectory() as folder:
            config = tamp_config.load(6)
            understood = plan(config, understand(config, "put away the glass", found), Path(folder))
            self.assertRegex(understood.sentence, "For that I also have to take the bottle to the recycling area")
            steps = tamp_config.load(understood.settings).plan.read_text()
            self.assertLess(steps.index("pick_blocking_object tiago bottle_1"), steps.index("pick_for_sorting tiago glass_1"))
            self.assertNotIn("cokecan_1", steps)


@unittest.skipUnless(PLANNER, "needs Fast Downward")
class HiddenKitchenTests(unittest.TestCase):
    """Requests in Problem 7, played through in all kitchens that Tiago may find."""

    def play(self, request, memory=None):
        with TemporaryDirectory() as folder:
            config = tamp_config.load(7)
            if memory:
                problem = Path(folder) / "remembered.pddl"
                remembered_problem(config.problem, {fact: (1, 1) for fact in facts_of(memory)}, problem)
                config = replace(config, domain=DOMAIN, problem=problem)
            config = tamp_config.load(plan(config, understand(config, request, found), Path(folder) / "plan").settings)
            for answers in KITCHENS:
                kitchen = Path(folder) / "_".join(map(str, answers))
                kitchen.mkdir()
                _, _, (_, _, state, reached) = work(Kitchen(write_kitchen(kitchen, *answers)), kitchen, config)
                with self.subTest(request=request, kitchen=answers, memory=memory):
                    self.assertTrue(reached)
                    self.assertFalse([fact for fact in state if fact[0] == "holding"])
                    if "place" in request and answers[1]:  # it was dirty
                        self.assertIn(("clean", "glass_pickup_area"), state)

    def test_clean_the_place_of_the_glass(self):
        """A plan must not end with the glass in the hand."""
        self.play("clean the place of the glass")

    def test_with_a_wrong_memory(self):
        self.play("clean the place of the glass", memory=(True, False, True))

    def test_put_away_everything_fragile(self):
        self.play("put away everything fragile")


@unittest.skipUnless(REASONER, "needs owlready2 and Java")
class ReasonerTests(unittest.TestCase):
    def test_hermit_finds_the_things(self):
        objects = understand(tamp_config.load(9), "put away everything fragile and everything made of aluminium "
                                                  "and bring me something that is in the fridge").objects
        self.assertEqual({words: names for words, (_, names) in objects.items()},
                         {"everything fragile": ["glass_1"], "everything made of aluminium": ["cokecan_1", "drink_1"],
                          "something that is in the fridge": ["drink_1"]})

    def test_a_kitchen_without_drinks(self):
        with self.assertRaisesRegex(NotUnderstood, "find nothing here that is 'a drink'"):
            understand(tamp_config.load(8), "bring me a drink")


if __name__ == "__main__":
    unittest.main()
