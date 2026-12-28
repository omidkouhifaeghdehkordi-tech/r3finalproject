#!/usr/bin/env python3
"""Generate standalone OWL 2 snapshots from the project's exact PDDL initial states.

Requires owlready2==0.51 only when regenerating the committed OWL files.
Each file is complete and has no external imports, so Protégé can open it alone.
"""

from xml.etree import ElementTree as ET

from owlready2 import (AllDifferent, DataProperty, FunctionalProperty,
                       ObjectProperty, Thing, Not, get_ontology)

from ontology_contract import (BASE, EXPECTED_SIGNATURES, LOCATIONS, OUT,
                               PDDL, PROBLEMS, ROOT, SCENE, SCENE_IDS, UNARY_CLASSES)
from validate_pddl_plan import atom, domain_data, read_expr, sections, typed


def pddl_data():
    name, types, signatures, _ = domain_data(read_expr(PDDL / "domain.pddl"))
    if name != "kitchen_sorting" or types != {"robot", "movable_object", "location"}:
        raise ValueError("PDDL domain types/name changed; review ontology mapping")
    if signatures != EXPECTED_SIGNATURES:
        raise ValueError("PDDL predicate signature changed; review ontology mapping")
    result = {}
    for owl_name, pddl_name in PROBLEMS.items():
        expr = read_expr(PDDL / pddl_name)
        data = sections(expr)
        if data[":domain"] != [name]:
            raise ValueError(f"wrong domain in {pddl_name}")
        objects = typed(data[":objects"])
        facts = {atom(f, {}, objects, signatures) for f in data[":init"]}
        result[owl_name] = (objects, facts)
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
    onto = get_ontology(BASE + filename + "#")
    with onto:
        class Robot(Thing): pass
        class MovableObject(Thing): pass
        class Can(MovableObject): pass
        class DrinkingGlass(MovableObject): pass
        class Location(Thing): pass
        class PickupLocation(Location): pass
        class RecyclingLocation(Location): pass
        class GlassStorageLocation(Location): pass
        class SinkLocation(Location): pass
        class KitchenFixture(Thing): pass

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

        class marksLocation(ObjectProperty):
            domain = [KitchenFixture]
            range = [Location]

        class HandEmptyRobot(Robot):
            equivalent_to = [Robot & Not(holding.some(MovableObject))]

        class RecyclingCandidate(MovableObject):
            equivalent_to = [MovableObject & valid_destination.some(RecyclingLocation)]

        class GlassStorageCandidate(MovableObject):
            equivalent_to = [MovableObject & valid_destination.some(GlassStorageLocation)]

        class ContainsLiquid(MovableObject):
            pass

        class EmptyGlass(DrinkingGlass):
            pass

        # Built on another inferred class: HermiT must first find the storage candidate.
        class NeedsEmptying(MovableObject):
            equivalent_to = [GlassStorageCandidate & ContainsLiquid]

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
        }
        individuals["glass_storage"].is_a.append(SinkLocation)  # in front of the right basin
        AllDifferent(list(individuals.values()))
        for name, path in models.items():
            individuals[name].modelPath = path
        individuals["recycling_tray"].marksLocation.append(individuals["recycling_area"])
        individuals["glass_storage_tray"].marksLocation.append(individuals["glass_storage"])
        if problem is not None:
            objects, facts = problem
            if not set(objects) <= set(individuals) or set(objects.values()) - {
                "robot", "movable_object", "location"
            }:
                raise ValueError("unmapped PDDL individual/type")
            if {name for name, kind in objects.items() if kind == "location"} != LOCATIONS:
                raise ValueError("location IDs changed; review ontology classes")
            for predicate, *args in sorted(facts):
                if predicate.endswith("_candidate"):
                    continue  # HermiT infers candidate classes from the permission and station.
                if predicate in UNARY_CLASSES:
                    kind = onto[UNARY_CLASSES[predicate]]
                    if kind not in individuals[args[0]].is_a:
                        individuals[args[0]].is_a.append(kind)
                elif predicate in {"connected", "valid_destination"}:
                    getattr(individuals[args[0]], predicate).append(individuals[args[1]])
                else:
                    setattr(individuals[args[0]], predicate, individuals[args[1]])
    onto.save(file=str(OUT / filename), format="rdfxml")


def main():
    models = scene_models()
    data = pddl_data()
    create_ontology("kitchen_sorting.owl", models)
    for filename, problem in data.items():
        create_ontology(filename, models, problem)
    print("Generated schema and three standalone initial-state OWL snapshots")


if __name__ == "__main__":
    main()
