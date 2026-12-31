"""Regression checks for state separation and nontrivial inference evidence."""

import importlib.util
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
        for edit, message in ((candidate, "states an inferred class"), (destination, "stated, not inferred")):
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

    def test_a_condition_belongs_to_the_right_object(self):
        def broken(root):
            ET.SubElement(self.individual(root, "cokecan_1"), "{" + RDF + "}type",
                          {"{" + RDF + "}resource": "#BrokenItem"})
        with tempfile.TemporaryDirectory() as directory:
            path = self.edited_copy(directory, "kitchen_sorting.owl", broken)
            with self.assertRaisesRegex(ValueError, "cokecan_1 has another condition"):
                validator.parse_owl(path)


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
                 "glass_1": "drinking glass", "mug_1": "mug"}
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
