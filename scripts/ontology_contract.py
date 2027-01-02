"""Shared source paths and explicit PDDL-to-OWL signature contract."""

from functools import lru_cache
import hashlib
import json
import re
from pathlib import Path
from xml.etree import ElementTree as ET

import tamp_config
from validate_pddl_plan import read_expr, sections, typed

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "ontologies"
INFERRED = "inferred_facts.json"  # in OUT, written by build_ontology.py
BASE = "https://github.com/omidkouhifaeghdehkordi-tech/Robotics-3-final-work-/ontologies/"
SCHEMA_FILE = "kitchen_sorting.owl"
MAIN_SCENE = tamp_config.SCENE / "kitchen_sorting_kautham_problem.xml"
# {file with an initial state: settings of its task problem}
PROBLEMS = {config.ontology.name: config for config in map(tamp_config.load, tamp_config.available())}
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
# What the domain of the messy kitchen adds.
MESSY_SIGNATURES = {
    "blocks": ["movable_object", "movable_object"],
    "reachable": ["movable_object"],
}
# What the domain with the sponge adds to that.
CLEANING_SIGNATURES = {
    "place_empty": ["location"],
    "dirty": ["location"],
    "clean": ["location"],
    "tool_at": ["tool", "location"],
    "holding_tool": ["robot", "tool"],
    "tool_place": ["location"],
}
# What the domain in which Tiago finds things out adds to that.
FINDING_OUT_SIGNATURES = {
    "contents_seen": ["movable_object"],
    "place_seen": ["location"],
}
ALL_SIGNATURES = {**EXPECTED_SIGNATURES, **MESSY_SIGNATURES, **CLEANING_SIGNATURES, **FINDING_OUT_SIGNATURES}
# The domain with the dishwasher: a used glass does not go into the storage tray.
APPLIANCE_SIGNATURES = {
    "dishwasher_candidate": ["movable_object"],
    "dishwasher_station": ["location"],
    "open": ["appliance"],
    "closed": ["appliance"],
    "handle_at": ["appliance", "location"],
    "inside": ["location", "appliance"],
}
DISHWASHER_SIGNATURES = {**{name: kinds for name, kinds in EXPECTED_SIGNATURES.items()
                            if not name.startswith("glass_storage")}, **APPLIANCE_SIGNATURES}
# What the domain with the cold drink adds to that.
SERVING_SIGNATURES = {
    "counter_place": ["location"],
    "serving_candidate": ["movable_object"],
    "serving_station": ["location"],
}
DOMAINS = {  # {name of the domain: its predicates}
    "kitchen_sorting": EXPECTED_SIGNATURES,
    "kitchen_sorting_messy": {**EXPECTED_SIGNATURES, **MESSY_SIGNATURES},
    "kitchen_sorting_cleaning": {**EXPECTED_SIGNATURES, **MESSY_SIGNATURES, **CLEANING_SIGNATURES},
    "kitchen_sorting_finding_out": ALL_SIGNATURES,
    "kitchen_sorting_remembering": ALL_SIGNATURES,
    "kitchen_sorting_dishwasher": DISHWASHER_SIGNATURES,
    "kitchen_sorting_serving": {**DISHWASHER_SIGNATURES, **SERVING_SIGNATURES},
}
# The distances become individuals of the class Drive: OWL properties join two things,
# but a distance belongs to a start, an end and a number.
EXPECTED_FUNCTIONS = {"distance": ["location", "location"], "total-cost": []}
# Visible in the kitchen mesh: {name: (class, what it is part of)}. That the sink is part of the
# kitchen is not written, because HermiT finds it: part_of is transitive.
KITCHEN_PARTS = {"fridge": ("Fridge", "kitchen"), "oven": ("Oven", "kitchen"), "hob": ("Hob", "kitchen"),
                 "island": ("Counter", "kitchen"), "sink_counter": ("Counter", "kitchen"),
                 "sink": ("Sink", "sink_counter")}
# The counter on which the objects of each location stand.
ON_COUNTER = {"pickup_area": "island", "glass_pickup_area": "island", "bottle_pickup_area": "island",
              "sponge_area": "island", "recycling_area": "island", "glass_storage": "sink_counter",
              "used_glass_area": "island", "serving_area": "island"}
# Only in the files with appliances that Tiago can open. Their dishwasher is not in the kitchen
# mesh, and every object there is used or unused. Nobody states it for a glass: a glass with
# something in it was used.
MORE_PARTS = {"dishwasher": "kitchen", "fridge_door": "fridge"}
USE = {"cokecan_1": "UsedItem", "drink_1": "UnusedItem"}
# {individual: classes that a file states for it, the kind first}
KINDS = {
    "tiago": ("Robot",),
    "cokecan_1": ("Can",),
    "glass_1": ("DrinkingGlass", "IntactItem"),
    "kitchen": ("KitchenFixture",),
    "recycling_tray": ("KitchenFixture",),
    "glass_storage_tray": ("KitchenFixture",),
    "pickup_area": ("PickupLocation",),
    "glass_pickup_area": ("PickupLocation",),
    "recycling_area": ("RecyclingLocation",),
    "glass_storage": ("GlassStorageLocation",),
    "aluminium": ("Metal",),
    "ordinary_glass": ("GlassMaterial",),
    "pet_plastic": ("Plastic",),
    "stoneware": ("CeramicMaterial",),
    "cast_iron": ("Metal",),
    "cupboard": ("DishStorageLocation",),
    "waste_bin": ("WasteLocation",),
    "bottle_1": ("Bottle",),
    "mug_1": ("Mug", "IntactItem"),
    "broken_glass_1": ("DrinkingGlass", "BrokenItem"),
    "pot_1": ("CookingPot", "IntactItem"),
    "bottle_pickup_area": ("PickupLocation",),
    "sponge_1": ("Sponge",),
    "sponge_area": ("Location",),
    "used_glass_area": ("PickupLocation",),
    "dishwasher": ("Dishwasher",),
    "dishwasher_front": ("Location",),
    "dishwasher_rack": ("DishwasherLocation",),
    "fridge_door": ("KitchenFixture",),
    "drink_1": ("Drink",),
    "fridge_front": ("Location",),
    "fridge_shelf": ("Location",),
    "serving_area": ("ServingLocation",),
    **{name: (kind,) for name, (kind, _) in KITCHEN_PARTS.items()},
}
# Scene knowledge that the PDDL does not have.
MADE_OF = {"cokecan_1": "aluminium", "glass_1": "ordinary_glass", "bottle_1": "pet_plastic",
           "mug_1": "stoneware", "broken_glass_1": "ordinary_glass", "pot_1": "cast_iron",
           "drink_1": "aluminium"}
# In kg. Objects of the scene have the mass of their model file, see mass_of. The mug is as heavy
# as the ceramic cup of the course tutorial, and the pot is an assumption.
ASSUMED_MASS = {"mug_1": .35, "broken_glass_1": .05, "pot_1": 4.}
PAYLOAD = 2.  # kg that one arm lifts, the number of the course tutorial on ontologies
SCENE_IDS = {"tiago", "kitchen", "glass_1", "cokecan_1", "recycling_tray", "glass_storage_tray"}
LOCATIONS = {"pickup_area", "glass_pickup_area", "recycling_area", "glass_storage"}
RULES = (
    "RecyclingCandidate(?o), RecyclingLocation(?l) -> valid_destination(?o, ?l)",
    "GlassStorageCandidate(?o), GlassStorageLocation(?l) -> valid_destination(?o, ?l)",
    "DishStorageCandidate(?o), DishStorageLocation(?l) -> valid_destination(?o, ?l)",
    "WasteCandidate(?o), WasteLocation(?l) -> valid_destination(?o, ?l)",
)
APPLIANCE_RULES = (*RULES, "DishwasherCandidate(?o), DishwasherLocation(?l) -> valid_destination(?o, ?l)")
SERVING_RULES = (*APPLIANCE_RULES, "ServingCandidate(?o), ServingLocation(?l) -> valid_destination(?o, ?l)")
# The main scene and more kinds of objects, with places for them. Tiago moves only the
# bottle, in the messy kitchen.
MORE_OBJECTS_FILE = "more_objects.owl"
MORE_OBJECTS = ("bottle_1", "mug_1", "broken_glass_1", "pot_1", "cupboard", "waste_bin")
UNARY_CLASSES = {
    "hand_empty": "HandEmptyRobot",
    "recycling_station": "RecyclingLocation",
    "glass_storage_station": "GlassStorageLocation",
    "awaiting_classification": "AwaitingClassification",
    "contains_liquid": "ContainsLiquid",
    "is_empty": "EmptyGlass",
    "reachable": "ReachableItem",
    "place_empty": "ClearedPlace",
    "dirty": "DirtyPlace",
    "clean": "CleanPlace",
    "tool_place": "ToolPlace",
    "contents_seen": "InspectedGlass",
    "place_seen": "InspectedPlace",
    "dishwasher_station": "DishwasherLocation",
    "open": "OpenAppliance",
    "closed": "ClosedAppliance",
    "serving_station": "ServingLocation",
}
CANDIDATE_STATIONS = {
    "recycling_candidate": "recycling_station",
    "glass_storage_candidate": "glass_storage_station",
    "dishwasher_candidate": "dishwasher_station",
    "serving_candidate": "serving_station",
}
# PDDL facts that the OWL files leave out, because HermiT has to infer them.
INFERRED_CLASSES = {
    "recycling_candidate": "RecyclingCandidate",
    "glass_storage_candidate": "GlassStorageCandidate",
    "sink_station": "SinkLocation",
    "dishwasher_candidate": "DishwasherCandidate",
    "serving_candidate": "ServingCandidate",
    "counter_place": "CounterPlace",
}
INFERRED_PREDICATES = {"valid_destination", *INFERRED_CLASSES}
# Inferred as well, but without a PDDL fact of the same meaning.
ONTOLOGY_ONLY = {
    "needs_emptying": "NeedsEmptying",
    "dish_storage_candidate": "DishStorageCandidate",
    "waste_candidate": "WasteCandidate",
    "blocked": "BlockedItem",
    "fragile": "FragileItem",
    "liftable": "LiftableItem",
    "too_heavy": "TooHeavyItem",
    "used_glass": "UsedGlass",
    "cold_drink": "ColdDrink",
}


@lru_cache
def has_appliances(filename):
    """Does this file describe a problem in which Tiago opens and closes an appliance?"""
    return filename in PROBLEMS and "appliance" in expected_types(read_expr(PROBLEMS[filename].domain)[1][1])


@lru_cache
def has_drinks(filename):
    """Does this file describe a problem in which Tiago serves a drink?"""
    return filename in PROBLEMS and "serving_candidate" in DOMAINS[read_expr(PROBLEMS[filename].domain)[1][1]]


def rules_of(filename):
    return SERVING_RULES if has_drinks(filename) else APPLIANCE_RULES if has_appliances(filename) else RULES


def parts_of(filename):
    """{part: what it is a part of}"""
    return {name: whole for name, (_, whole) in KITCHEN_PARTS.items()} | (MORE_PARTS if has_appliances(filename) else {})


def expected_types(domain):
    """The PDDL types that the predicates of a domain use."""
    return {kind for kinds in DOMAINS[domain].values() for kind in kinds}


def scene_of(filename):
    """The Kautham scene that a file describes."""
    return PROBLEMS[filename].scene if filename in PROBLEMS else MAIN_SCENE


def scene_models(scene):
    """{name in the scene: model file, relative to the project}"""
    models = {}
    for tag in ("Robot", "Obstacle"):
        for node in ET.parse(scene).iter(tag):
            child = node.find("KauthamName")
            if child is None:
                raise ValueError(f"unnamed {tag} in {scene.name}")
            models[child.attrib["name"]] = "models" + node.attrib[tag.lower()]
    if not set(models) <= set(KINDS) or not SCENE_IDS <= set(models):
        raise ValueError(f"scene IDs changed: {set(models)}")
    return models


def mass_of(obj):
    """Mass in kg: the one in the model file, or an assumed one for an object without a model."""
    if obj in ASSUMED_MASS:
        return ASSUMED_MASS[obj]
    scenes = {MAIN_SCENE, *(config.scene for config in PROBLEMS.values())}
    model = next(models[obj] for models in map(scene_models, sorted(scenes)) if obj in models)
    return round(sum(float(node.get("value")) for node in ET.parse(ROOT / model).iter("mass")), 6)


def individuals_of(filename):
    """{individual: its stated classes} for one OWL file, without the drives."""
    names = {*SCENE_IDS, *LOCATIONS, *KITCHEN_PARTS, *scene_models(scene_of(filename))}
    if filename == MORE_OBJECTS_FILE:
        names.update(MORE_OBJECTS)
    if filename in PROBLEMS:
        objects = typed(sections(read_expr(PROBLEMS[filename].problem))[":objects"])
        if not set(objects) <= set(KINDS):
            raise ValueError(f"{filename}: no class for {sorted(set(objects) - set(KINDS))}")
        names.update(objects)
    names.update(MADE_OF[name] for name in names & set(MADE_OF))
    use = USE if has_appliances(filename) else {}
    return {name: (*kinds, *([use[name]] if name in use else [])) for name, kinds in KINDS.items() if name in names}


def plain_words(name):
    """DrinkingGlass or glass_storage -> drinking glass, glass storage"""
    text = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", re.sub(r"_\d+$", "", name)).replace("_", " ").lower()
    return text.replace("single use", "single-use")


def spoken_name(obj):
    """What Tiago calls an object: its kind in the ontology."""
    return plain_words(KINDS[obj][0])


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


def sorting_reasons(filename=SCHEMA_FILE, folder=None):
    """{object: sentence that says where it belongs and why}"""
    return saved_results(filename, folder)["reasons"]


def sorting_routes(filename=SCHEMA_FILE):
    """{object: (destination, candidate fact, station fact)}, as inferred by HermiT."""
    facts = inferred_facts(filename)
    destinations = [fact[1:] for fact in facts if fact[0] == "valid_destination"]
    if len(destinations) != len({obj for obj, _ in destinations}):
        raise ValueError(f"an object has more than one destination: {sorted(destinations)}")
    return {obj: (place, candidate, station) for obj, place in destinations
            for candidate, station in CANDIDATE_STATIONS.items() if (candidate, obj) in facts}
