"""Shared source paths and explicit PDDL-to-OWL signature contract."""

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PDDL = ROOT / "scenarios/kitchen_sorting/pddl"
SCENE = ROOT / "scenarios/kitchen_sorting/kitchen_sorting_kautham_problem.xml"
OUT = ROOT / "ontologies"
INFERRED = "inferred_facts.json"  # in OUT, written by build_ontology.py
BASE = "https://github.com/omidkouhifaeghdehkordi-tech/Robotics-3-final-work-/ontologies/"
PROBLEMS = {
    "problem_01_initial.owl": "problem_01_single_can.pddl",
    "problem_02_initial.owl": "problem_02_mixed_sorting.pddl",
    "problem_03_initial.owl": "problem_03_alternative_start.pddl",
}
EXPECTED_SIGNATURES = {
    "robot_at": ["robot", "location"],
    "object_at": ["movable_object", "location"],
    "hand_empty": ["robot"],
    "holding": ["robot", "movable_object"],
    "connected": ["location", "location"],
    "valid_destination": ["movable_object", "location"],
    "recycling_candidate": ["movable_object"],
    "glass_storage_candidate": ["movable_object"],
    "recycling_station": ["location"],
    "glass_storage_station": ["location"],
    "awaiting_classification": ["movable_object"],
    "assigned_destination": ["movable_object", "location"],
    "sorted_at": ["movable_object", "location"],
    "contains_liquid": ["movable_object"],
    "is_empty": ["movable_object"],
    "sink_station": ["location"],
}
# The distances become individuals of the class Drive: OWL properties join two things,
# but a distance belongs to a start, an end and a number.
EXPECTED_FUNCTIONS = {"distance": ["location", "location"], "total-cost": []}
SCENE_IDS = {"tiago", "kitchen", "glass_1", "cokecan_1",
             "recycling_tray", "glass_storage_tray"}
LOCATIONS = {"pickup_area", "glass_pickup_area", "recycling_area", "glass_storage"}
# Scene knowledge that the PDDL does not have.
MADE_OF = {"cokecan_1": "aluminium", "glass_1": "ordinary_glass"}
CONDITION = {"glass_1": "IntactItem"}
KITCHEN_PARTS = {"fridge": "Fridge", "oven": "Oven", "hob": "Hob", "sink": "Sink"}
RULES = (
    "RecyclingCandidate(?o), RecyclingLocation(?l) -> valid_destination(?o, ?l)",
    "GlassStorageCandidate(?o), GlassStorageLocation(?l) -> valid_destination(?o, ?l)",
    "DishStorageCandidate(?o), DishStorageLocation(?l) -> valid_destination(?o, ?l)",
    "WasteCandidate(?o), WasteLocation(?l) -> valid_destination(?o, ?l)",
)
# Objects that are not in the Kautham scene, in a file of their own. Tiago does not move them.
MORE_OBJECTS_FILE = "more_objects.owl"
MORE_OBJECTS = {  # object: (classes, material)
    "bottle_1": (("Bottle",), "pet_plastic"),
    "mug_1": (("Mug", "IntactItem"), "stoneware"),
    "broken_glass_1": (("DrinkingGlass", "BrokenItem"), "ordinary_glass"),
}
MORE_THINGS = {"pet_plastic": "Plastic", "stoneware": "CeramicMaterial",
               "cupboard": "DishStorageLocation", "waste_bin": "WasteLocation"}
UNARY_CLASSES = {
    "hand_empty": "HandEmptyRobot",
    "recycling_station": "RecyclingLocation",
    "glass_storage_station": "GlassStorageLocation",
    "awaiting_classification": "AwaitingClassification",
    "contains_liquid": "ContainsLiquid",
    "is_empty": "EmptyGlass",
}
CANDIDATE_STATIONS = {
    "recycling_candidate": "recycling_station",
    "glass_storage_candidate": "glass_storage_station",
}
# PDDL facts that the OWL files leave out, because HermiT has to infer them.
INFERRED_CLASSES = {
    "recycling_candidate": "RecyclingCandidate",
    "glass_storage_candidate": "GlassStorageCandidate",
    "sink_station": "SinkLocation",
}
INFERRED_PREDICATES = {"valid_destination", *INFERRED_CLASSES}
# Inferred as well, but without a PDDL fact of the same meaning.
ONTOLOGY_ONLY = {
    "needs_emptying": "NeedsEmptying",
    "dish_storage_candidate": "DishStorageCandidate",
    "waste_candidate": "WasteCandidate",
}


def drive_name(start, goal):
    return f"drive_{start}_to_{goal}"


def fingerprint(path):
    """Changes with the content of an OWL file, but not with its line endings."""
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def saved_results(filename, folder=None):
    """Saved HermiT results for one OWL file, refused if that file changed since."""
    folder = folder or OUT
    saved = json.loads((folder / INFERRED).read_text())["files"].get(filename)
    if saved is None or saved["sha256"] != fingerprint(folder / filename):
        raise ValueError(f"{INFERRED} is out of date for {filename}; run scripts/build_ontology.py")
    return saved


def inferred_facts(filename, folder=None):
    return {tuple(fact.split()) for fact in saved_results(filename, folder)["facts"]}


def sorting_reasons(filename="kitchen_sorting.owl", folder=None):
    """{object: sentence that says where it belongs and why}"""
    return saved_results(filename, folder)["reasons"]


def sorting_routes():
    """{object: (destination, candidate fact, station fact)}, as inferred by HermiT."""
    facts = inferred_facts("kitchen_sorting.owl")
    destinations = [fact[1:] for fact in facts if fact[0] == "valid_destination"]
    if len(destinations) != len({obj for obj, _ in destinations}):
        raise ValueError(f"an object has more than one destination: {sorted(destinations)}")
    return {obj: (place, candidate, station) for obj, place in destinations
            for candidate, station in CANDIDATE_STATIONS.items() if (candidate, obj) in facts}
