"""Regression checks for state separation and nontrivial inference evidence."""

import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from xml.etree import ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import validate_ontology as validator  # noqa: E402
from ontology_contract import INFERRED, sorting_routes  # noqa: E402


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


if __name__ == "__main__":
    unittest.main()
