#!/usr/bin/env python3
"""Generate standalone OWL 2 snapshots from the project's exact PDDL initial states.

The files state what things are: material, use, condition, position. Where an object belongs is
left to the reasoner, so facts that follow from the definitions are not written. HermiT
then runs on each file, and its results are saved for the Behavior Tree server.

Requires owlready2 0.51 and Java, only when regenerating the committed files.
Each file is complete and has no external imports, so Protégé can open it alone.
"""

from owlready2 import (AllDifferent, AllDisjoint, ConstrainedDatatype, DataProperty, FunctionalProperty,
                       Imp, Inverse, ObjectProperty, PropertyChain, Thing, TransitiveProperty, Not, World)

from ontology_contract import (BASE, DOMAINS, EXPECTED_FUNCTIONS, INFERRED_PREDICATES,
                               MADE_OF, MORE_OBJECTS_FILE, ON_COUNTER, OUT, PAYLOAD, PROBLEMS,
                               SCHEMA_FILE, UNARY_CLASSES, drive_name, expected_types, has_appliances, has_drinks,
                               individuals_of, mass_of, parts_of, rules_of, scene_models, scene_of)
from ontology_reasoning import save_inferences
from validate_pddl_plan import (domain_data, function_data, initial_state, read_expr, sections,
                                typed)


def initial_state_of(config):
    """The facts and the distances in the :init of one task problem."""
    domain = read_expr(config.domain)
    name, types, signatures, _ = domain_data(domain)
    if name not in DOMAINS or types != expected_types(name):
        raise ValueError("PDDL domain types/name changed; review ontology mapping")
    if signatures != DOMAINS[name] or function_data(domain) != EXPECTED_FUNCTIONS:
        raise ValueError("PDDL predicate or function signature changed; review ontology mapping")
    data = sections(read_expr(config.problem))
    if data[":domain"] != [name]:
        raise ValueError(f"wrong domain in {config.problem.name}")
    return initial_state(data, typed(data[":objects"]), signatures, EXPECTED_FUNCTIONS)


def add_appliances(onto):
    """What a file with a dishwasher needs in addition. The other files stay as they were.

    Use decides now where an object belongs: used and single-use goes to recycling, used and
    reusable into the dishwasher, unused and reusable into the storage.
    """
    class UsedItem(onto.MovableObject): pass
    class UnusedItem(onto.MovableObject): pass
    class DishwasherSafeMaterial(onto.Material): pass
    class DishwasherLocation(onto.Location): pass
    class Dishwasher(onto.Appliance): pass
    class OpenAppliance(onto.Appliance): pass
    class ClosedAppliance(onto.Appliance): pass

    class UsedGlass(UsedItem):
        equivalent_to = [onto.DrinkingGlass & onto.ContainsLiquid]
        comment = ["Nobody has to say that it was used: there is something in it"]

    class DishwasherCandidate(onto.MovableObject):
        equivalent_to = [onto.ReusableItem & UsedItem & onto.IntactItem &
                         onto.made_of.some(DishwasherSafeMaterial)]

    class handle_at(ObjectProperty):
        domain = [onto.Appliance]
        range = [onto.Location]
        comment = ["From this place the hand reaches the handle"]

    class inside(ObjectProperty, FunctionalProperty):
        domain = [onto.Location]
        range = [onto.Appliance]

    onto.located_at.property_chain.append(PropertyChain([onto.object_at, inside]))
    for material in (onto.GlassMaterial, onto.CeramicMaterial):
        material.is_a.append(DishwasherSafeMaterial)
    AllDisjoint([UsedItem, UnusedItem])
    AllDisjoint([OpenAppliance, ClosedAppliance])
    onto.RecyclingCandidate.equivalent_to = [onto.SingleUseItem & UsedItem & onto.made_of.some(onto.RecyclableMaterial)]
    onto.GlassStorageCandidate.equivalent_to = [onto.ReusableItem & UnusedItem & onto.IntactItem &
                                                onto.made_of.some(onto.GlassMaterial)]
    onto.NeedsEmptying.equivalent_to = [DishwasherCandidate & onto.ContainsLiquid]


def add_drinks(onto):
    """What a file with a drink for a guest needs on top of that."""
    class Drink(onto.SingleUseItem):
        comment = ["A can or a bottle with something to drink in it, still closed"]

    class ServingLocation(onto.Location): pass

    class CounterPlace(onto.Location):
        equivalent_to = [onto.Location & onto.on_counter.some(onto.Counter)]
        comment = ["Things stand in the open here: no door has to be opened first"]

    class ColdDrink(Drink):
        equivalent_to = [Drink & onto.object_at.some(onto.inside.some(onto.Fridge))]
        comment = ["Nobody has to say that it is cold: it stands in the fridge"]

    class ServingCandidate(onto.MovableObject):
        equivalent_to = [ColdDrink & onto.UnusedItem]


def create_ontology(filename):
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
        class CookingPot(ReusableItem): pass
        class IntactItem(MovableObject): pass
        class BrokenItem(MovableObject): pass
        class Material(Thing): pass
        class RecyclableMaterial(Material): pass
        class BrittleMaterial(Material): pass
        class Metal(RecyclableMaterial): pass
        class GlassMaterial(RecyclableMaterial, BrittleMaterial): pass
        class Plastic(RecyclableMaterial): pass
        class CeramicMaterial(BrittleMaterial): pass
        class Location(Thing): pass
        class PickupLocation(Location): pass
        class RecyclingLocation(Location): pass
        class GlassStorageLocation(Location): pass
        class DishStorageLocation(Location): pass
        class WasteLocation(Location): pass
        class ToolPlace(Location): pass
        class ClearedPlace(Location): pass
        class DirtyPlace(Location): pass
        class CleanPlace(Location): pass
        class InspectedPlace(Location): pass
        class CleaningTool(Thing): pass
        class Sponge(CleaningTool): pass
        class Drive(Thing): pass
        class KitchenFixture(Thing): pass
        class Counter(KitchenFixture): pass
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

        class tool_at(ObjectProperty, FunctionalProperty):
            domain = [CleaningTool]
            range = [Location]

        class holding_tool(ObjectProperty, FunctionalProperty):
            domain = [Robot]
            range = [CleaningTool]

        class blocks(ObjectProperty):
            domain = [MovableObject]
            range = [MovableObject]
            comment = ["Stands in the way: the arm cannot reach the other object"]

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

        class mass(DataProperty, FunctionalProperty):
            domain = [MovableObject]
            range = [float]
            comment = ["In kilograms, from the model file of the object"]

        class part_of(ObjectProperty, TransitiveProperty):
            domain = [KitchenFixture]
            range = [KitchenFixture]

        class on_counter(ObjectProperty, FunctionalProperty):
            domain = [Location]
            range = [Counter]

        # An object is where its place is, and also in everything of which that is a part.
        class located_at(ObjectProperty):
            domain = [MovableObject]
            range = [KitchenFixture]

        located_at.property_chain.append(PropertyChain([object_at, on_counter]))
        located_at.property_chain.append(PropertyChain([located_at, part_of]))

        class in_front_of(ObjectProperty):
            domain = [Location]
            range = [KitchenFixture]

        class marksLocation(ObjectProperty):
            domain = [KitchenFixture]
            range = [Location]

        class HandEmptyRobot(Robot):
            equivalent_to = [Robot & Not(holding.some(MovableObject)) & Not(holding_tool.some(CleaningTool))]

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

        class InspectedGlass(DrinkingGlass):
            comment = ["Tiago has looked into it"]

        # Built on another inferred class: HermiT must first find the storage candidate.
        class NeedsEmptying(MovableObject):
            equivalent_to = [GlassStorageCandidate & ContainsLiquid]

        class ReachableItem(MovableObject):
            pass

        class BlockedItem(MovableObject):
            equivalent_to = [MovableObject & Inverse(blocks).some(MovableObject)]

        class FragileItem(MovableObject):
            equivalent_to = [MovableObject & made_of.some(BrittleMaterial)]

        class LiftableItem(MovableObject):
            equivalent_to = [MovableObject & mass.some(ConstrainedDatatype(float, max_inclusive=PAYLOAD))]

        class TooHeavyItem(MovableObject):
            equivalent_to = [MovableObject & mass.some(ConstrainedDatatype(float, min_exclusive=PAYLOAD))]
            is_a = [Not(Inverse(holding).some(Robot))]

        if has_appliances(filename):
            add_appliances(onto)
        if has_drinks(filename):
            add_drinks(onto)
        for rule in rules_of(filename):
            Imp().set_as_rule(rule)
        AllDisjoint([SingleUseItem, ReusableItem])
        AllDisjoint([IntactItem, BrokenItem])
        AllDisjoint([BlockedItem, ReachableItem])
        AllDisjoint([DirtyPlace, CleanPlace])
        Can.is_a.append(Not(DrinkingGlass))
        EmptyGlass.is_a.append(Not(ContainsLiquid))
        # PDDL uses distinct names; OWL does not assume this without an axiom.
        individuals = {}
        for name, (kind, *others) in individuals_of(filename).items():
            individuals[name] = onto[kind](name)
            individuals[name].is_a.extend(onto[other] for other in others)
        for name, whole in parts_of(filename).items():
            individuals[name].part_of.append(individuals[whole])
        for name in individuals.keys() & ON_COUNTER.keys():
            individuals[name].on_counter = individuals[ON_COUNTER[name]]
        facts, values = initial_state_of(PROBLEMS[filename]) if filename in PROBLEMS else ((), {})
        drives = []
        for (function, *stations), number in sorted(values.items()):
            if function == "distance":
                start, goal = (individuals[station] for station in stations)
                drives.append(Drive(drive_name(*stations), drive_from=start, drive_to=goal,
                                    distance=number))
        AllDifferent([*individuals.values(), *drives])
        for name in individuals.keys() & MADE_OF.keys():
            individuals[name].made_of = individuals[MADE_OF[name]]
            individuals[name].mass = mass_of(name)
        individuals["glass_storage"].in_front_of.append(individuals["sink"])  # right basin
        if "dishwasher_rack" in individuals:
            individuals["dishwasher_rack"].in_front_of.append(individuals["sink"])  # right basin too
        for name, path in scene_models(scene_of(filename)).items():
            individuals[name].modelPath = path
        individuals["recycling_tray"].marksLocation.append(individuals["recycling_area"])
        individuals["glass_storage_tray"].marksLocation.append(individuals["glass_storage"])
        for predicate, *args in sorted(facts):
            if predicate in INFERRED_PREDICATES:
                continue  # HermiT has to find these; validate_ontology.py compares them.
            if predicate in UNARY_CLASSES:
                kind = onto[UNARY_CLASSES[predicate]]
                if kind not in individuals[args[0]].is_a:
                    individuals[args[0]].is_a.append(kind)
            elif predicate in ("connected", "blocks", "handle_at"):
                getattr(individuals[args[0]], predicate).append(individuals[args[1]])
            else:
                setattr(individuals[args[0]], predicate, individuals[args[1]])
    onto.save(file=str(OUT / filename), format="rdfxml")


def main():
    for filename in (SCHEMA_FILE, MORE_OBJECTS_FILE, *PROBLEMS):
        create_ontology(filename)
    print(f"Generated schema, more objects and {len(PROBLEMS)} standalone initial-state OWL snapshots")
    save_inferences()


if __name__ == "__main__":
    main()
