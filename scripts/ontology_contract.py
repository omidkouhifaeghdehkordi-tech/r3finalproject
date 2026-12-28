"""Shared source paths and explicit PDDL-to-OWL signature contract."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PDDL = ROOT / "scenarios/kitchen_sorting/pddl"
SCENE = ROOT / "scenarios/kitchen_sorting/kitchen_sorting_kautham_problem.xml"
OUT = ROOT / "ontologies"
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
SCENE_IDS = {"tiago", "kitchen", "glass_1", "cokecan_1",
             "recycling_tray", "glass_storage_tray"}
LOCATIONS = {"pickup_area", "glass_pickup_area", "recycling_area", "glass_storage"}

# Candidate facts are materialized from verified ontology knowledge, not inferred at runtime.
SORTING_ROUTES = {
    "cokecan_1": ("recycling_area", "recycling_candidate", "recycling_station"),
    "glass_1": ("glass_storage", "glass_storage_candidate", "glass_storage_station"),
}
UNARY_CLASSES = {
    "hand_empty": "HandEmptyRobot",
    "recycling_station": "RecyclingLocation",
    "glass_storage_station": "GlassStorageLocation",
    "awaiting_classification": "AwaitingClassification",
    "contains_liquid": "ContainsLiquid",
    "is_empty": "EmptyGlass",
    "sink_station": "SinkLocation",
}
CANDIDATE_STATIONS = {
    "recycling_candidate": "recycling_station",
    "glass_storage_candidate": "glass_storage_station",
}
