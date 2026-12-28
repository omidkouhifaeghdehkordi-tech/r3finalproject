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


RDF = "http://www.w3.org/1999/02/22-rdf-syntax-ns#"
OWL = "http://www.w3.org/2002/07/owl#"


class OntologyRegressionTests(unittest.TestCase):
    def test_all_pddl_initial_states_match_snapshots(self):
        validator.static_check()

    def test_missing_destination_fact_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            copied = Path(directory)
            for source in validator.OUT.glob("*.owl"):
                shutil.copy2(source, copied / source.name)
            path = copied / "problem_01_initial.owl"
            tree = ET.parse(path)
            can = next(e for e in tree.getroot().findall("{" + OWL + "}NamedIndividual")
                       if e.attrib.get("{" + RDF + "}about") == "#cokecan_1")
            destination = next(e for e in can if e.tag.endswith("}valid_destination"))
            can.remove(destination)
            tree.write(path, encoding="utf-8", xml_declaration=True)
            with patch.object(validator, "OUT", copied):
                with self.assertRaisesRegex(ValueError, "PDDL initial facts differ"):
                    validator.static_check()

    def test_candidate_cannot_be_asserted_as_inference(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "problem_02_initial.owl"
            shutil.copy2(validator.OUT / path.name, path)
            tree = ET.parse(path)
            can = next(e for e in tree.getroot().findall("{" + OWL + "}NamedIndividual")
                       if e.attrib.get("{" + RDF + "}about") == "#cokecan_1")
            ET.SubElement(can, "{" + RDF + "}type",
                          {"{" + RDF + "}resource": "#RecyclingCandidate"})
            tree.write(path, encoding="utf-8", xml_declaration=True)
            with self.assertRaisesRegex(ValueError, "explicitly asserted"):
                validator.parse_owl(path)


if __name__ == "__main__":
    unittest.main()
