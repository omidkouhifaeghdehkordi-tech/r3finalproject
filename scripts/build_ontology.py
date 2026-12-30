#!/usr/bin/env python3
"""Generate standalone OWL 2 snapshots from the project's exact PDDL initial states.

The files state what things are: material, use, condition, position. Where an object belongs is
left to the reasoner, so facts that follow from the definitions are not written. HermiT
then runs on each file, and its results are saved for the Behavior Tree server.

Requires owlready2 0.51 and Java, only when regenerating the committed files.
Each file is complete and has no external imports, so Protégé can open it alone.
"""

from xml.etree import ElementTree as ET

from owlready2 import (AllDifferent, AllDisjoint, DataProperty, FunctionalProperty,
                       Imp, ObjectProperty, Thing, Not, World)

from ontology_contract import (BASE, CONDITION, EXPECTED_FUNCTIONS, EXPECTED_SIGNATURES,
                               INFERRED_PREDICATES, KITCHEN_PARTS, LOCATIONS, MADE_OF,
                               MORE_OBJECTS, MORE_OBJECTS_FILE, MORE_THINGS, OUT, PDDL, PROBLEMS,
                               ROOT, RULES, SCENE, SCENE_IDS, UNARY_CLASSES, drive_name)
from ontology_reasoning import save_inferences
from validate_pddl_plan import (domain_data, function_data, initial_state, read_expr, sections,
                                typed)


def pddl_data():
    domain = read_expr(PDDL / "domain.pddl")
    name, types, signatures, _ = domain_data(domain)
    if name != "kitchen_sorting" or types != {"robot", "movable_object", "location"}:
        raise ValueError("PDDL domain types/name changed; review ontology mapping")
    if signatures != EXPECTED_SIGNATURES or function_data(domain) != EXPECTED_FUNCTIONS:
        raise ValueError("PDDL predicate or function signature changed; review ontology mapping")
    result = {}
    for owl_name, pddl_name in PROBLEMS.items():
        expr = read_expr(PDDL / pddl_name)
        data = sections(expr)
        if data[":domain"] != [name]:
            raise ValueError(f"wrong domain in {pddl_name}")
        objects = typed(data[":objects"])
        result[owl_name] = (objects, *initial_state(data, objects, signatures, EXPECTED_FUNCTIONS))
    return result


def scene_models():
    tree = ET.parse(SCENE)
    models = {}
    for tag in ("Robot", "Obstacle"):
        for node in tree.iter(tag):
            child = node.find("KauthamName")
            if child is None:
                raise ValueError(f"unnamed {tag} in custom scene")
            name = child.attrib["name"]
            rel = "models" + node.attrib[tag.lower()]
            if not (ROOT / rel).is_file():
                raise ValueError(f"missing model {rel}")
            models[name] = rel
    if set(models) != SCENE_IDS:
        raise ValueError(f"scene IDs changed: {set(models)}")
    return models


def create_ontology(filename, models, problem=None):
    # Own world per file: rule variables are otherwise only declared in the first one.
    onto = World().get_ontology(BASE + filename + "#")
    with onto:
        class Robot(Thing): pass
        class MovableObject(Thing): pass
        class SingleUseItem(MovableObject): pass
        class ReusableItem(MovableObject): pass
        class Can(SingleUseItem): pass
        class Bottle(SingleUseItem): pass
        class DrinkingGlass(ReusableItem): pass
        class Mug(ReusableItem): pass
        class IntactItem(MovableObject): pass
        class BrokenItem(MovableObject): pass
        class Material(Thing): pass
        class RecyclableMaterial(Material): pass
        class Metal(RecyclableMaterial): pass
        class GlassMaterial(RecyclableMaterial): pass
        class Plastic(RecyclableMaterial): pass
        class CeramicMaterial(Material): pass
        class Location(Thing): pass
        class PickupLocation(Location): pass
        class RecyclingLocation(Location): pass
        class GlassStorageLocation(Location): pass
        class DishStorageLocation(Location): pass
        class WasteLocation(Location): pass
        class Drive(Thing): pass
        class KitchenFixture(Thing): pass
        class Appliance(KitchenFixture): pass
        class Fridge(Appliance): pass
        class Oven(Appliance): pass
        class Hob(Appliance): pass
        class Sink(KitchenFixture): pass

        class robot_at(ObjectProperty, FunctionalProperty):
            domain = [Robot]
            range = [Location]

        class object_at(ObjectProperty, FunctionalProperty):
            domain = [MovableObject]
            range = [Location]

        class holding(ObjectProperty, FunctionalProperty):
            domain = [Robot]
            range = [MovableObject]

        class connected(ObjectProperty):
            domain = [Location]
            range = [Location]

        class drive_from(ObjectProperty, FunctionalProperty):
            domain = [Drive]
            range = [Location]

        class drive_to(ObjectProperty, FunctionalProperty):
            domain = [Drive]
            range = [Location]

        class distance(DataProperty, FunctionalProperty):
            domain = [Drive]
            range = [int]
            comment = ["Driving distance in centimetres, measured in Kautham"]

        class valid_destination(ObjectProperty):
            domain = [MovableObject]
            range = [Location]

        class assigned_destination(ObjectProperty, FunctionalProperty):
            domain = [MovableObject]
            range = [Location]

        class sorted_at(ObjectProperty, FunctionalProperty):
            domain = [MovableObject]
            range = [Location]

        class AwaitingClassification(MovableObject):
            pass

        class modelPath(DataProperty, FunctionalProperty):
            domain = [Thing]
            range = [str]

        class made_of(ObjectProperty, FunctionalProperty):
            domain = [MovableObject]
            range = [Material]

        class part_of(ObjectProperty):
            domain = [KitchenFixture]
            range = [KitchenFixture]

        class in_front_of(ObjectProperty):
            domain = [Location]
            range = [KitchenFixture]

        class marksLocation(ObjectProperty):
            domain = [KitchenFixture]
            range = [Location]

        class HandEmptyRobot(Robot):
            equivalent_to = [Robot & Not(holding.some(MovableObject))]

        # Aluminium, plastic and glass are recyclable. The use decides: a drinking glass is kept.
        class RecyclingCandidate(MovableObject):
            equivalent_to = [SingleUseItem & made_of.some(RecyclableMaterial)]

        class GlassStorageCandidate(MovableObject):
            equivalent_to = [ReusableItem & IntactItem & made_of.some(GlassMaterial)]

        class DishStorageCandidate(MovableObject):
            equivalent_to = [ReusableItem & IntactItem & made_of.some(CeramicMaterial)]

        class WasteCandidate(MovableObject):
            equivalent_to = [ReusableItem & BrokenItem]

        class SinkLocation(Location):
            equivalent_to = [Location & in_front_of.some(Sink)]

        class ContainsLiquid(MovableObject):
            pass

        class EmptyGlass(DrinkingGlass):
            pass

        # Built on another inferred class: HermiT must first find the storage candidate.
        class NeedsEmptying(MovableObject):
            equivalent_to = [GlassStorageCandidate & ContainsLiquid]

        for rule in RULES:
            Imp().set_as_rule(rule)
        AllDisjoint([SingleUseItem, ReusableItem])
        AllDisjoint([IntactItem, BrokenItem])
        Can.is_a.append(Not(DrinkingGlass))
        EmptyGlass.is_a.append(Not(ContainsLiquid))
        # PDDL uses distinct names; OWL does not assume this without an axiom.
        individuals = {
            "tiago": Robot("tiago"),
            "cokecan_1": Can("cokecan_1"),
            "glass_1": DrinkingGlass("glass_1"),
            "kitchen": KitchenFixture("kitchen"),
            "recycling_tray": KitchenFixture("recycling_tray"),
            "glass_storage_tray": KitchenFixture("glass_storage_tray"),
            "pickup_area": PickupLocation("pickup_area"),
            "glass_pickup_area": PickupLocation("glass_pickup_area"),
            "recycling_area": RecyclingLocation("recycling_area"),
            "glass_storage": GlassStorageLocation("glass_storage"),
            "aluminium": Metal("aluminium"),
            "ordinary_glass": GlassMaterial("ordinary_glass"),
        }
        for name, kind in CONDITION.items():
            individuals[name].is_a.append(onto[kind])
        materials = dict(MADE_OF)
        if filename == MORE_OBJECTS_FILE:
            for name, kind in MORE_THINGS.items():
                individuals[name] = onto[kind](name)
            for name, ((kind, *others), material) in MORE_OBJECTS.items():
                individuals[name] = onto[kind](name)
                individuals[name].is_a.extend(onto[other] for other in others)
                materials[name] = material
        # Visible in the kitchen mesh. Only the sink matters for the task.
        for name, kind in KITCHEN_PARTS.items():
            individuals[name] = onto[kind](name)
            individuals[name].part_of.append(individuals["kitchen"])
        objects, facts, values = problem or ({}, (), {})
        drives = []
        for (function, *stations), number in sorted(values.items()):
            if function == "distance":
                start, goal = (individuals[station] for station in stations)
                drives.append(Drive(drive_name(*stations), drive_from=start, drive_to=goal,
                                    distance=number))
        AllDifferent([*individuals.values(), *drives])
        for name, material in materials.items():
            individuals[name].made_of = individuals[material]
        individuals["glass_storage"].in_front_of.append(individuals["sink"])  # right basin
        for name, path in models.items():
            individuals[name].modelPath = path
        individuals["recycling_tray"].marksLocation.append(individuals["recycling_area"])
        individuals["glass_storage_tray"].marksLocation.append(individuals["glass_storage"])
        if problem is not None:
            if not set(objects) <= set(individuals) or set(objects.values()) - {
                "robot", "movable_object", "location"
            }:
                raise ValueError("unmapped PDDL individual/type")
            if {name for name, kind in objects.items() if kind == "location"} != LOCATIONS:
                raise ValueError("location IDs changed; review ontology classes")
            for predicate, *args in sorted(facts):
                if predicate in INFERRED_PREDICATES:
                    continue  # HermiT has to find these; validate_ontology.py compares them.
                if predicate in UNARY_CLASSES:
                    kind = onto[UNARY_CLASSES[predicate]]
                    if kind not in individuals[args[0]].is_a:
                        individuals[args[0]].is_a.append(kind)
                elif predicate == "connected":
                    individuals[args[0]].connected.append(individuals[args[1]])
                else:
                    setattr(individuals[args[0]], predicate, individuals[args[1]])
    onto.save(file=str(OUT / filename), format="rdfxml")


def main():
    models = scene_models()
    data = pddl_data()
    create_ontology("kitchen_sorting.owl", models)
    create_ontology(MORE_OBJECTS_FILE, models)
    for filename, problem in data.items():
        create_ontology(filename, models, problem)
    print("Generated schema, more objects and three standalone initial-state OWL snapshots")
    save_inferences()


if __name__ == "__main__":
    main()
