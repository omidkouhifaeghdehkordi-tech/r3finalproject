"""Regression checks for state separation and nontrivial inference evidence."""

import importlib.util
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from xml.etree import ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import validate_ontology as validator  # noqa: E402
from ask_ontology import answer  # noqa: E402
from ontology_contract import (INFERRED, MORE_OBJECTS_FILE, PROBLEMS, SCHEMA_FILE,  # noqa: E402
                               inferred_facts, sorting_reasons, sorting_routes)
from query_ontology import answers, read_queries  # noqa: E402
from robot_speech import rviz_text  # noqa: E402

HERMIT = importlib.util.find_spec("owlready2") and shutil.which("java")

RDF = "http://www.w3.org/1999/02/22-rdf-syntax-ns#"
OWL = "http://www.w3.org/2002/07/owl#"


class OntologyRegressionTests(unittest.TestCase):
    def test_all_pddl_initial_states_match_snapshots(self):
        validator.static_check()

    def edited_copy(self, directory, filename, edit):
        """Copy the ontology folder, then change one file of the copy."""
        copied = Path(directory)
        for source in (*validator.OUT.glob("*.owl"), validator.OUT / INFERRED):
            shutil.copy2(source, copied / source.name)
        path = copied / filename
        tree = ET.parse(path)
        edit(tree.getroot())
        tree.write(path, encoding="utf-8", xml_declaration=True)
        return path

    @staticmethod
    def individual(root, name):
        return next(e for e in root.findall("{" + OWL + "}NamedIndividual")
                    if e.get("{" + RDF + "}about") == "#" + name)

    def test_saved_results_are_refused_after_a_change(self):
        def full_glass(root):
            ET.SubElement(self.individual(root, "glass_1"), "{" + RDF + "}type",
                          {"{" + RDF + "}resource": "#ContainsLiquid"})
        with tempfile.TemporaryDirectory() as directory:
            self.edited_copy(directory, "problem_01_initial.owl", full_glass)
            with patch.object(validator, "OUT", Path(directory)):
                with self.assertRaisesRegex(ValueError, "out of date for problem_01"):
                    validator.static_check()

    def test_inferred_facts_cannot_be_stated(self):
        def candidate(root):
            ET.SubElement(self.individual(root, "cokecan_1"), "{" + RDF + "}type",
                          {"{" + RDF + "}resource": "#RecyclingCandidate"})

        def destination(root):
            ET.SubElement(self.individual(root, "cokecan_1"), "{" + validator.BASE +
                          "problem_02_initial.owl#}valid_destination",
                          {"{" + RDF + "}resource": "#recycling_area"})

        def position(root):
            ET.SubElement(self.individual(root, "glass_1"), "{" + validator.BASE +
                          "problem_02_initial.owl#}located_at", {"{" + RDF + "}resource": "#kitchen"})
        for edit, message in ((candidate, "states an inferred class"), (destination, "stated, not inferred"),
                              (position, "located_at of glass_1 is stated, not inferred")):
            with tempfile.TemporaryDirectory() as directory:
                path = self.edited_copy(directory, "problem_02_initial.owl", edit)
                with self.assertRaisesRegex(ValueError, message):
                    validator.parse_owl(path)

    def test_undeclared_rule_variables_are_rejected(self):
        def undeclare(root):
            for parent in root.iter():
                for child in [e for e in parent if e.tag == "{" + validator.SWRL + "}Variable"]:
                    parent.remove(child)
        with tempfile.TemporaryDirectory() as directory:
            path = self.edited_copy(directory, "problem_02_initial.owl", undeclare)
            with self.assertRaisesRegex(ValueError, "variables are not declared"):
                validator.parse_owl(path)

    def test_robot_uses_the_inferred_destinations(self):
        self.assertEqual(sorting_routes(), {
            "cokecan_1": ("recycling_area", "recycling_candidate", "recycling_station"),
            "glass_1": ("glass_storage", "glass_storage_candidate", "glass_storage_station")})

    def test_messy_kitchen_has_a_blocked_glass(self):
        messy = "problem_04_initial.owl"
        self.assertEqual({name: route[0] for name, route in sorting_routes(messy).items()}, {
            "cokecan_1": "recycling_area", "bottle_1": "recycling_area", "glass_1": "glass_storage"})
        for filename in (messy, "problem_02_initial.owl"):
            blocked = {fact for fact in inferred_facts(filename) if fact[0] == "blocked"}
            self.assertEqual(blocked, {("blocked", "glass_1")} if filename == messy else set())

    def test_scene_objects_are_those_of_the_kautham_file(self):
        def without_bottle_model(root):
            bottle = self.individual(root, "bottle_1")
            for model in [e for e in bottle if e.tag.endswith("}modelPath")]:
                bottle.remove(model)
        with tempfile.TemporaryDirectory() as directory:
            path = self.edited_copy(directory, "problem_04_initial.owl", without_bottle_model)
            with self.assertRaisesRegex(ValueError, "modelPath differs from scene"):
                validator.parse_owl(path)

    def test_more_objects_have_the_expected_places(self):
        found = {fact[1:] for fact in inferred_facts(MORE_OBJECTS_FILE)
                 if fact[0] == "valid_destination"}
        self.assertEqual(found, {
            ("cokecan_1", "recycling_area"), ("bottle_1", "recycling_area"),
            ("glass_1", "glass_storage"), ("mug_1", "cupboard"), ("broken_glass_1", "waste_bin")})

    def test_a_used_glass_belongs_in_the_dishwasher(self):
        """The same glass as in Problem 2, but this kitchen has a dishwasher."""
        name = "problem_08_initial.owl"
        self.assertEqual({thing: route[0] for thing, route in sorting_routes(name).items()},
                         {"cokecan_1": "recycling_area", "glass_1": "dishwasher_rack"})
        self.assertIn("used", sorting_reasons(name)["glass_1"])

    def test_a_cold_drink_is_for_the_guest(self):
        """Nobody states that it is cold: it stands in the fridge."""
        name = "problem_09_initial.owl"
        self.assertEqual(sorting_routes(name)["drink_1"], ("serving_area", "serving_candidate", "serving_station"))
        self.assertIn(("cold_drink", "drink_1"), inferred_facts(name))
        self.assertIn(("located_at", "drink_1", "fridge"), inferred_facts(name))
        self.assertEqual(sorting_reasons(name)["drink_1"], "The drink belongs in the serving area, because it is a "
                                                           "cold drink, and it is an unused item.")

    def test_a_changed_definition_is_rejected(self):
        def without_condition(root):
            candidate = next(e for e in root.findall("{" + OWL + "}Class")
                             if e.get("{" + RDF + "}about") == "#GlassStorageCandidate")
            for parent in candidate.iter():
                for child in [e for e in parent if e.get("{" + RDF + "}about") == "#IntactItem"]:
                    parent.remove(child)
        with tempfile.TemporaryDirectory() as directory:
            path = self.edited_copy(directory, "kitchen_sorting.owl", without_condition)
            with self.assertRaisesRegex(ValueError, "definition of GlassStorageCandidate changed"):
                validator.parse_owl(path)

    def test_a_changed_chain_or_limit_is_rejected(self):
        def shorter_chain(root):
            for node in root.iter("{" + RDF + "}first"):
                if node.get("{" + RDF + "}resource") == "#part_of":
                    node.set("{" + RDF + "}resource", "#on_counter")

        def not_transitive(root):
            for node in root.iter("{" + OWL + "}ObjectProperty"):
                for kind in node.findall("{" + RDF + "}type"):
                    if kind.get("{" + RDF + "}resource", "").endswith("TransitiveProperty"):
                        node.remove(kind)

        def stronger_arm(root):
            for limit in root.iter("{http://www.w3.org/2001/XMLSchema#}maxInclusive"):
                limit.text = "5.0"

        def heavy_can(root):
            next(e for e in self.individual(root, "cokecan_1") if e.tag.endswith("}mass")).text = "3.0"
        for change, message in ((shorter_chain, "property chains of located_at changed"),
                                (not_transitive, "only part_of is transitive"),
                                (stronger_arm, "definition of LiftableItem changed"),
                                (heavy_can, "mass of cokecan_1 differs from its model")):
            with self.subTest(change=change.__name__), tempfile.TemporaryDirectory() as directory:
                path = self.edited_copy(directory, "problem_02_initial.owl", change)
                with self.assertRaisesRegex(ValueError, message):
                    validator.parse_owl(path)

    def test_what_is_fragile_and_what_can_be_lifted(self):
        facts = inferred_facts(MORE_OBJECTS_FILE)

        def those(fact):
            return {found[1] for found in facts if found[0] == fact}
        self.assertEqual(those("fragile"), {"glass_1", "broken_glass_1", "mug_1"})
        self.assertEqual(those("too_heavy"), {"pot_1"})
        for name in PROBLEMS:  # the robot program refuses an object that is not known to be light enough
            moved = {fact[1] for fact in inferred_facts(name) if fact[0] == "located_at"}
            self.assertLessEqual(moved, {fact[1] for fact in inferred_facts(name) if fact[0] == "liftable"})

    def test_a_condition_belongs_to_the_right_object(self):
        def broken(root):
            ET.SubElement(self.individual(root, "cokecan_1"), "{" + RDF + "}type",
                          {"{" + RDF + "}resource": "#BrokenItem"})
        with tempfile.TemporaryDirectory() as directory:
            path = self.edited_copy(directory, "kitchen_sorting.owl", broken)
            with self.assertRaisesRegex(ValueError, "cokecan_1 has another condition"):
                validator.parse_owl(path)


class QueryTests(unittest.TestCase):
    EXPECTED = {
        1: [["glass_1", "ordinary_glass"]],
        2: [["bottle_1", .03], ["cokecan_1", .05], ["glass_1", .05]],
        3: [["bottle_1", "bottle_pickup_area", "recycling_area", 291],
            ["cokecan_1", "pickup_area", "recycling_area", 229],
            ["glass_1", "glass_pickup_area", "glass_storage", 28]],
        4: [["bottle_1", "glass_1", "recycling_area"]],
        5: [["pot_1", 4.]]}

    def test_every_query_is_found_and_uses_known_names(self):
        queries = read_queries()
        self.assertEqual(queries.keys(), self.EXPECTED.keys())
        for number, (_, filename, columns, text) in queries.items():
            names = {name for e in ET.parse(validator.OUT / filename).getroot()
                     for name in [validator.local_ref(e, "about")] if name}
            self.assertLessEqual(set(re.findall(r"[ ]:(\w+)", text)), names, number)
            self.assertEqual(len(columns), len(self.EXPECTED[number][0]))

    @unittest.skipUnless(HERMIT, "needs owlready2 and Java")
    def test_answers(self):
        self.assertEqual({number: rows for number, *_, rows in answers()}, self.EXPECTED)

    @unittest.skipUnless(HERMIT, "needs owlready2 and Java")
    def test_without_the_reasoner_nothing_is_found(self):
        from owlready2 import World
        for number, (_, filename, _, text) in read_queries().items():
            world = World()
            world.get_ontology((validator.OUT / filename).resolve().as_uri()).load()
            self.assertEqual(list(world.sparql(text)), [], number)


class ExplanationTests(unittest.TestCase):
    def test_robot_has_a_reason_for_every_destination(self):
        reasons = sorting_reasons()
        self.assertEqual(reasons.keys(), sorting_routes().keys())
        self.assertEqual(reasons["cokecan_1"],
                         "The can belongs in the recycling area, because it is a single-use item, "
                         "and it is made of aluminium, which is a recyclable material.")
        self.assertIn("it is an intact item", reasons["glass_1"])

    def test_a_reason_names_the_kind_of_the_object(self):
        """Not a state: Tiago may find out that the "empty glass" is full. And not an inferred class."""
        kinds = {"bottle_1": "bottle", "broken_glass_1": "drinking glass", "cokecan_1": "can",
                 "drink_1": "drink", "glass_1": "drinking glass", "mug_1": "mug"}
        for name in (SCHEMA_FILE, MORE_OBJECTS_FILE, *PROBLEMS):
            for obj, reason in sorting_reasons(name).items():
                self.assertTrue(reason.startswith(f"The {kinds[obj]} belongs in the "), f"{name}: {reason}")

    def test_text_for_rviz_keeps_every_word(self):
        sentence = sorting_reasons()["glass_1"]
        text = rviz_text(sentence)
        self.assertNotIn(" ", text)
        self.assertLessEqual(max(map(len, text.split("\n"))), 44)
        self.assertEqual(text.split(), sentence.split())

    def test_two_answers_to_one_question_are_refused(self):
        with self.assertRaisesRegex(ValueError, "choose one use"):
            answer(["single-use", "reusable"])

    @unittest.skipUnless(HERMIT, "needs owlready2 and Java")
    def test_objects_that_the_ontology_has_never_seen(self):
        for facts, place in ((["single-use", "plastic"], "recycling area"),
                             (["single-use", "glass", "broken"], "recycling area"),
                             (["reusable", "ceramic", "intact"], "cupboard"),
                             (["reusable", "ceramic", "broken"], "waste bin")):
            with self.subTest(facts=facts):
                self.assertIn(f"The cup belongs in the {place}, because", answer(facts, "cup"))

    @unittest.skipUnless(HERMIT, "needs owlready2 and Java")
    def test_fragile_objects_come_with_a_warning(self):
        self.assertTrue(answer(["reusable", "ceramic", "intact"], "cup").endswith(
            "Be careful with it, because it is made of stoneware, which is a brittle material."))
        self.assertNotIn("careful", answer(["single-use", "plastic"], "cup"))

    @unittest.skipUnless(HERMIT, "needs owlready2 and Java")
    def test_a_missing_fact_gives_no_destination(self):
        self.assertIn("Not told: condition (intact or broken)", answer(["reusable", "glass"]))
        self.assertIn("material (aluminium or plastic", answer(["single-use"]))
        self.assertTrue(answer(["single-use", "ceramic", "intact"]).endswith("what I was told."))

    @unittest.skipUnless(HERMIT, "needs owlready2 and Java")
    def test_the_sentence_follows_the_definition(self):
        from ontology_reasoning import explain, reasoned

        def recycle_reusable_glass(onto):
            onto.RecyclingCandidate.equivalent_to = [
                onto.ReusableItem & onto.made_of.some(onto.GlassMaterial)]
            onto.GlassStorageCandidate.equivalent_to = [onto.ReusableItem & onto.BrokenItem]

        onto = reasoned(validator.OUT / "kitchen_sorting.owl", recycle_reusable_glass)
        self.assertEqual(explain(onto, onto.glass_1),
                         "The drinking glass belongs in the recycling area, because it is a "
                         "reusable item, and it is made of ordinary glass, which is a glass material.")
        self.assertIsNone(explain(onto, onto.cokecan_1))


if __name__ == "__main__":
    unittest.main()
