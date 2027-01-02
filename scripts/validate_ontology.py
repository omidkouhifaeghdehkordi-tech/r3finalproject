#!/usr/bin/env python3
"""Check OWL syntax/PDDL coverage; optionally run genuine HermiT reasoning.

Static checks use only the Python standard library. They compare the facts stated in
each OWL file, and the saved HermiT results, with the PDDL problem. --reason runs HermiT
again and needs owlready2 and Java, which the course image has.
"""

import argparse
from pathlib import Path
import sys
from xml.etree import ElementTree as ET

from ontology_contract import (ALL_SIGNATURES, APPLIANCE_SIGNATURES, BASE, DOMAINS, EXPECTED_FUNCTIONS,
                               INFERRED_CLASSES, INFERRED_PREDICATES, MADE_OF, MORE_OBJECTS_FILE,
                               ON_COUNTER, ONTOLOGY_ONLY, OUT, PAYLOAD, PROBLEMS, ROOT, SCHEMA_FILE,
                               UNARY_CLASSES, drive_name, expected_types, has_appliances, has_drinks,
                               individuals_of, inferred_facts, mass_of, parts_of, rules_of, saved_results, scene_models,
                               scene_of, sorting_reasons, sorting_routes)
from validate_pddl_plan import (domain_data, function_data, initial_state, invariants, read_expr,
                                sections, typed)

RDF = "http://www.w3.org/1999/02/22-rdf-syntax-ns#"
OWL = "http://www.w3.org/2002/07/owl#"
RDFS = "http://www.w3.org/2000/01/rdf-schema#"
SWRL = "http://www.w3.org/2003/11/swrl#"
SUBCLASS = {"SingleUseItem": "MovableObject", "ReusableItem": "MovableObject",
            "Can": "SingleUseItem", "Bottle": "SingleUseItem", "DrinkingGlass": "ReusableItem",
            "Mug": "ReusableItem", "CookingPot": "ReusableItem", "IntactItem": "MovableObject", "BrokenItem": "MovableObject",
            "RecyclableMaterial": "Material", "BrittleMaterial": "Material", "Metal": "RecyclableMaterial",
            "GlassMaterial": "RecyclableMaterial", "Plastic": "RecyclableMaterial",
            "CeramicMaterial": "BrittleMaterial",
            "PickupLocation": "Location", "RecyclingLocation": "Location",
            "GlassStorageLocation": "Location", "DishStorageLocation": "Location",
            "WasteLocation": "Location", "SinkLocation": "Location", "ToolPlace": "Location",
            "ClearedPlace": "Location", "DirtyPlace": "Location", "CleanPlace": "Location",
            "InspectedPlace": "Location", "InspectedGlass": "DrinkingGlass",
            "Sponge": "CleaningTool",
            "Appliance": "KitchenFixture", "Fridge": "Appliance", "Oven": "Appliance",
            "Hob": "Appliance", "Sink": "KitchenFixture", "HandEmptyRobot": "Robot",
            "AwaitingClassification": "MovableObject", "RecyclingCandidate": "MovableObject",
            "GlassStorageCandidate": "MovableObject", "DishStorageCandidate": "MovableObject",
            "WasteCandidate": "MovableObject", "ContainsLiquid": "MovableObject",
            "EmptyGlass": "DrinkingGlass", "NeedsEmptying": "MovableObject",
            "ReachableItem": "MovableObject", "BlockedItem": "MovableObject",
            "FragileItem": "MovableObject", "LiftableItem": "MovableObject", "TooHeavyItem": "MovableObject",
            "Counter": "KitchenFixture"}
CLASSES = SUBCLASS.keys() | {"Robot", "MovableObject", "Location", "KitchenFixture", "Material",
                             "Drive", "CleaningTool"}
PROPERTIES = set(ALL_SIGNATURES) - UNARY_CLASSES.keys() - INFERRED_CLASSES.keys()
# Only in the files with appliances that Tiago can open.
MORE_SUBCLASS = {"UsedItem": "MovableObject", "UnusedItem": "MovableObject", "UsedGlass": "UsedItem",
                 "DishwasherCandidate": "MovableObject", "DishwasherSafeMaterial": "Material",
                 "DishwasherLocation": "Location", "Dishwasher": "Appliance",
                 "OpenAppliance": "Appliance", "ClosedAppliance": "Appliance",
                 "GlassMaterial": "DishwasherSafeMaterial", "CeramicMaterial": "DishwasherSafeMaterial"}
# Only in the files with a drink for a guest.
DRINK_SUBCLASS = {"Drink": "SingleUseItem", "ColdDrink": "Drink", "ServingLocation": "Location",
                  "CounterPlace": "Location", "ServingCandidate": "MovableObject"}
MORE_PROPERTIES = set(APPLIANCE_SIGNATURES) - UNARY_CLASSES.keys() - INFERRED_CLASSES.keys()
OWL_SIGNATURES = {"robot_at": ("Robot", "Location"),
                  "object_at": ("MovableObject", "Location"),
                  "holding": ("Robot", "MovableObject"),
                  "connected": ("Location", "Location"),
                  "blocks": ("MovableObject", "MovableObject"),
                  "tool_at": ("CleaningTool", "Location"),
                  "holding_tool": ("Robot", "CleaningTool"),
                  "drive_from": ("Drive", "Location"),
                  "drive_to": ("Drive", "Location"),
                  "valid_destination": ("MovableObject", "Location"),
                  "assigned_destination": ("MovableObject", "Location"),
                  "sorted_at": ("MovableObject", "Location"),
                  "made_of": ("MovableObject", "Material"),
                  "part_of": ("KitchenFixture", "KitchenFixture"),
                  "on_counter": ("Location", "Counter"),
                  "handle_at": ("Appliance", "Location"),
                  "inside": ("Location", "Appliance"),
                  "located_at": ("MovableObject", "KitchenFixture"),
                  "in_front_of": ("Location", "KitchenFixture"),
                  "marksLocation": ("KitchenFixture", "Location")}
FUNCTIONAL = {"robot_at", "object_at", "holding", "assigned_destination", "sorted_at", "made_of",
              "drive_from", "drive_to", "tool_at", "holding_tool", "on_counter", "inside"}
# located_at is never stated. It follows from these two chains, and from a third with appliances.
CHAINS = {("object_at", "on_counter"), ("located_at", "part_of")}
CHAIN_INSIDE = {("object_at", "inside")}
DRIVE_PROPERTIES = {"drive_from", "drive_to"}
# Scene knowledge without a PDDL counterpart, the same in every file. With it come the materials,
# and what is part of what.
SCENE_FACTS = {("in_front_of", "glass_storage", "sink"),
               ("marksLocation", "recycling_tray", "recycling_area"),
               ("marksLocation", "glass_storage_tray", "glass_storage")}
SCENE_PROPERTIES = {"made_of", "on_counter", "part_of", *(fact[0] for fact in SCENE_FACTS)}
CONDITIONS = {"IntactItem", "BrokenItem", "UsedItem", "UnusedItem"}
# class: (classes, property, kind of value or limit) in its definition
DEFINITIONS = {
    "FragileItem": ({"MovableObject"}, {"made_of"}, {"BrittleMaterial"}),
    "LiftableItem": ({"MovableObject"}, {"mass"}, {f"maxInclusive {PAYLOAD}"}),
    "TooHeavyItem": ({"MovableObject"}, {"mass"}, {f"minExclusive {PAYLOAD}"}),
    "RecyclingCandidate": ({"SingleUseItem"}, {"made_of"}, {"RecyclableMaterial"}),
    "GlassStorageCandidate": ({"ReusableItem", "IntactItem"}, {"made_of"}, {"GlassMaterial"}),
    "DishStorageCandidate": ({"ReusableItem", "IntactItem"}, {"made_of"}, {"CeramicMaterial"}),
    "WasteCandidate": ({"ReusableItem", "BrokenItem"}, set(), set()),
    "NeedsEmptying": ({"GlassStorageCandidate", "ContainsLiquid"}, set(), set()),
    "BlockedItem": ({"MovableObject"}, {"inverse of blocks"}, {"MovableObject"}),
    "SinkLocation": ({"Location"}, {"in_front_of"}, {"Sink"})}
MORE_DEFINITIONS = {
    "UsedGlass": ({"DrinkingGlass", "ContainsLiquid"}, set(), set()),
    "DishwasherCandidate": ({"ReusableItem", "UsedItem", "IntactItem"}, {"made_of"}, {"DishwasherSafeMaterial"}),
    "RecyclingCandidate": ({"SingleUseItem", "UsedItem"}, {"made_of"}, {"RecyclableMaterial"}),
    "GlassStorageCandidate": ({"ReusableItem", "UnusedItem", "IntactItem"}, {"made_of"}, {"GlassMaterial"}),
    "NeedsEmptying": ({"DishwasherCandidate", "ContainsLiquid"}, set(), set())}
DRINK_DEFINITIONS = {
    "ColdDrink": ({"Drink"}, {"object_at", "inside"}, {"Fridge"}),
    "CounterPlace": ({"Location"}, {"on_counter"}, {"Counter"}),
    "ServingCandidate": ({"ColdDrink", "UnusedItem"}, set(), set())}
# Never stated in the files; HermiT has to find them.
INFERRED = {*INFERRED_CLASSES.values(), *ONTOLOGY_ONLY.values()}


def local_ref(element, attribute):
    value = element.attrib.get("{" + RDF + "}" + attribute, "")
    return value.rsplit("#", 1)[-1] if value else ""


def property_of(element):
    """The property of a restriction, or the one that it inverts."""
    inverse = element.find(".//{" + OWL + "}inverseOf")
    return local_ref(element, "resource") if inverse is None else f"inverse of {local_ref(inverse, 'resource')}"


def values_in(definition):
    """The classes of values that a definition asks for, and its limits for a number."""
    limits = {f"{limit.tag.rsplit('}', 1)[-1]} {float(limit.text)}"
              for limits in definition.iter("{" + OWL + "}withRestrictions") for limit in limits.iter()
              if limit.text and limit.text.strip()}
    return limits | {local_ref(e, "resource") for e in definition.iter("{" + OWL + "}someValuesFrom")} - {""}


def check_rules(root, filename):
    """All rules are complete, and their variables are declared as variables."""
    found = set()
    for rule in root.findall("{" + SWRL + "}Imp"):
        body, head = rule.find("{" + SWRL + "}body"), rule.find("{" + SWRL + "}head")
        atoms = [f"{local_ref(atom.find('{' + SWRL + '}classPredicate'), 'resource')}"
                 f"(?{local_ref(atom.find('{' + SWRL + '}argument1'), 'resource')})"
                 for atom in body.iter("{" + SWRL + "}ClassAtom")]
        result = head.find(".//{" + SWRL + "}IndividualPropertyAtom")
        name, first, second = (local_ref(result.find("{" + SWRL + "}" + part), "resource")
                               for part in ("propertyPredicate", "argument1", "argument2"))
        found.add(f"{', '.join(atoms)} -> {name}(?{first}, ?{second})")
    if found != set(rules_of(filename)):
        raise ValueError(f"{filename}: rules differ from the contract: {sorted(found)}")
    variables = {local_ref(e, "about") for e in root.iter("{" + SWRL + "}Variable")}
    if variables != {"o", "l"}:  # undeclared ones are read as individuals, and no rule fires
        raise ValueError(f"{filename}: rule variables are not declared")


def parse_drives(nodes, filename):
    """Return {("distance", from, to): cm} and check that every drive is complete."""
    distances = {}
    for name, node in nodes.items():
        parts = [(child.tag.rsplit("}", 1)[-1], child) for child in node]
        found = {tag: child.text if tag == "distance" else local_ref(child, "resource")
                 for tag, child in parts if tag != "type"}
        if (len(parts) != 4 or found.keys() != DRIVE_PROPERTIES | {"distance"} or
                name != drive_name(found["drive_from"], found["drive_to"])):
            raise ValueError(f"{filename}: {name} needs one start, one end and one distance")
        distances[("distance", found["drive_from"], found["drive_to"])] = int(found["distance"])
    return distances


def parse_owl(path):
    """Check one file and return the PDDL facts and distances that it states."""
    root = ET.parse(path).getroot()
    if root.tag != "{" + RDF + "}RDF":
        raise ValueError(f"{path.name}: expected RDF/XML root")
    ontology = root.find("{" + OWL + "}Ontology")
    if ontology is None or ontology.attrib.get("{" + RDF + "}about") != BASE + path.name:
        raise ValueError(f"{path.name}: wrong ontology IRI")
    if root.findall(".//{" + OWL + "}imports"):
        raise ValueError(f"{path.name}: external imports prohibited")
    classes = {local_ref(e, "about"): e for e in root.findall("{" + OWL + "}Class")}
    obj_props = {local_ref(e, "about") for e in root.findall("{" + OWL + "}ObjectProperty")}
    data_props = {local_ref(e, "about") for e in root.findall("{" + OWL + "}DatatypeProperty")}
    more, drinks = has_appliances(path.name), has_drinks(path.name)
    subclass = [*SUBCLASS.items(), *(MORE_SUBCLASS.items() if more else ()), *(DRINK_SUBCLASS.items() if drinks else ())]
    definitions = DEFINITIONS | (MORE_DEFINITIONS if more else {}) | (DRINK_DEFINITIONS if drinks else {})
    properties = PROPERTIES | MORE_PROPERTIES if more else PROPERTIES
    if (set(classes) != CLASSES | {name for name, _ in subclass} or
            obj_props != properties | SCENE_PROPERTIES | DRIVE_PROPERTIES | {"located_at"}
            or data_props != {"modelPath", "distance", "mass"}):
        raise ValueError(f"{path.name}: missing or unexpected classes/properties")
    for name, parent in subclass:
        parents = {local_ref(e, "resource") for e in classes[name].findall("{" + RDFS + "}subClassOf")}
        if parent not in parents:
            raise ValueError(f"{path.name}: {name} lacks {parent} superclass")
    for property_node in root.findall("{" + OWL + "}ObjectProperty"):
        name = local_ref(property_node, "about")
        domain = {local_ref(e, "resource") for e in property_node.findall("{" + RDFS + "}domain")}
        range_ = {local_ref(e, "resource") for e in property_node.findall("{" + RDFS + "}range")}
        if domain != {OWL_SIGNATURES[name][0]} or range_ != {OWL_SIGNATURES[name][1]}:
            raise ValueError(f"{path.name}: {name} OWL domain/range differs from PDDL")
        property_types = {local_ref(e, "resource") for e in property_node.findall("{" + RDF + "}type")}
        if ("FunctionalProperty" in property_types) != (name in FUNCTIONAL):
            raise ValueError(f"{path.name}: {name} functionality differs from task model")
        if ("TransitiveProperty" in property_types) != (name == "part_of"):
            raise ValueError(f"{path.name}: only part_of is transitive, not {name}")
        chains = {tuple(local_ref(link, "resource") for link in chain.iter("{" + RDF + "}first"))
                  for chain in property_node.findall("{" + OWL + "}propertyChainAxiom")}
        if chains != (set() if name != "located_at" else CHAINS | CHAIN_INSIDE if more else CHAINS):
            raise ValueError(f"{path.name}: the property chains of {name} changed: {sorted(chains)}")
        if name == "connected" and "SymmetricProperty" in property_types:
            # Both ways are open now, but the PDDL still states each way as its own fact.
            raise ValueError(f"{path.name}: directed PDDL connection became symmetric")
    empty_axiom = classes["HandEmptyRobot"].find("{" + OWL + "}equivalentClass")
    if empty_axiom is None:
        raise ValueError(f"{path.name}: hand_empty class has no equivalence axiom")
    if ({local_ref(e, "resource") for e in empty_axiom.iter("{" + OWL + "}onProperty")} != {"holding", "holding_tool"}
            or {local_ref(e, "resource") for e in empty_axiom.iter("{" + OWL + "}someValuesFrom")} != {"MovableObject", "CleaningTool"}
            or len(empty_axiom.findall(".//{" + OWL + "}complementOf")) != 2):
        raise ValueError(f"{path.name}: hand_empty class no longer means no held object")
    for name, expected in definitions.items():
        definition = classes[name].find("{" + OWL + "}equivalentClass")
        found = () if definition is None else (
            {local_ref(e, "about") for e in definition.iter("{" + RDF + "}Description")} - {""},
            {property_of(e) for e in definition.iter("{" + OWL + "}onProperty")}, values_in(definition))
        if found != expected:
            raise ValueError(f"{path.name}: the definition of {name} changed: {found}, not {expected}")
    check_rules(root, path.name)
    kinds = individuals_of(path.name)
    individuals, drives = {}, {}
    facts = set()
    scene_facts = set()
    weighed = set()
    for node in root.findall("{" + OWL + "}NamedIndividual"):
        name = local_ref(node, "about")
        if name in individuals or name in drives:
            raise ValueError(f"{path.name}: duplicate individual {name}")
        types = {local_ref(child, "resource") for child in node.findall("{" + RDF + "}type")}
        if "Drive" in types:
            drives[name] = node
            continue
        individuals[name] = node
        if not types.issuperset(kinds.get(name, ("unknown individual",))):
            raise ValueError(f"{path.name}: {name} lacks expected direct type")
        if types & CONDITIONS != CONDITIONS & set(kinds[name]):
            raise ValueError(f"{path.name}: {name} has another condition: {sorted(types & CONDITIONS)}")
        if types & INFERRED:
            raise ValueError(f"{path.name}: {name} states an inferred class: {sorted(types & INFERRED)}")
        for predicate, cls in UNARY_CLASSES.items():
            if cls in types and (path.name in PROBLEMS or
                                 predicate not in {"recycling_station", "glass_storage_station"}):
                facts.add((predicate, name))
        for child in node:
            predicate = child.tag.rsplit("}", 1)[-1]
            if predicate in ("valid_destination", "located_at"):
                raise ValueError(f"{path.name}: the {predicate} of {name} is stated, not inferred")
            if predicate in properties:
                target = local_ref(child, "resource")
                if not target:
                    raise ValueError(f"{path.name}: empty {predicate} target")
                facts.add((predicate, name, target))
            elif predicate in SCENE_PROPERTIES:
                scene_facts.add((predicate, name, local_ref(child, "resource")))
            elif predicate == "mass":
                if float(child.text) != mass_of(name):
                    raise ValueError(f"{path.name}: the mass of {name} differs from its model")
                weighed.add(name)
            elif predicate == "modelPath":
                model = child.text or ""
                if not model.startswith("models/") or not (ROOT / model).is_file():
                    raise ValueError(f"{path.name}: invalid local model path {model}")
    if set(individuals) != set(kinds):
        raise ValueError(f"{path.name}: scene/PDDL individual coverage differs")
    expected_facts = (SCENE_FACTS | {("part_of", part, whole) for part, whole in parts_of(path.name).items()} |
                      {("in_front_of", place, "sink") for place in kinds.keys() & {"dishwasher_rack"}} | {("made_of", obj, MADE_OF[obj]) for obj in kinds.keys() & MADE_OF.keys()} |
                      {("on_counter", place, ON_COUNTER[place]) for place in kinds.keys() & ON_COUNTER.keys()})
    if weighed != kinds.keys() & MADE_OF.keys():
        raise ValueError(f"{path.name}: objects without a mass: {sorted(kinds.keys() & MADE_OF.keys() - weighed)}")
    if scene_facts != expected_facts:
        raise ValueError(f"{path.name}: scene facts differ: {sorted(scene_facts ^ expected_facts)}")
    all_different = root.find("{" + OWL + "}AllDifferent")
    if all_different is None:
        raise ValueError(f"{path.name}: missing distinct-name axiom")
    distinct = {local_ref(e, "about") for e in all_different.iter("{" + RDF + "}Description")}
    if distinct != set(kinds) | set(drives):
        raise ValueError(f"{path.name}: PDDL individuals are not all distinct")
    models = {name: [e.text for e in node if e.tag.rsplit("}", 1)[-1] == "modelPath"]
              for name, node in individuals.items()}
    expected_models = {name: [model] for name, model in scene_models(scene_of(path.name)).items()}
    if {name: found for name, found in models.items() if found} != expected_models:
        raise ValueError(f"{path.name}: modelPath differs from scene")
    return facts, parse_drives(drives, path.name)


def static_check():
    for filename in (SCHEMA_FILE, MORE_OBJECTS_FILE):
        if any(parse_owl(OUT / filename)):
            raise ValueError(f"{filename} contains a dynamic PDDL state fact")
    for filename, config in PROBLEMS.items():
        domain = read_expr(config.domain)
        domain_name, types, signatures, _ = domain_data(domain)
        if domain_name not in DOMAINS or types != expected_types(domain_name):
            raise ValueError(f"{config.domain.name}: PDDL types/name changed")
        if signatures != DOMAINS[domain_name] or function_data(domain) != EXPECTED_FUNCTIONS:
            raise ValueError(f"{config.domain.name}: PDDL predicate or function signature changed")
        data = sections(read_expr(config.problem))
        objects = typed(data[":objects"])
        expected, values = initial_state(data, objects, signatures, EXPECTED_FUNCTIONS)
        del values[("total-cost",)]  # a counter of the planner, not knowledge about the kitchen
        (stated, distances), inferred = parse_owl(OUT / filename), inferred_facts(filename, OUT)
        if distances != values:
            raise ValueError(f"{filename}: distances differ from the PDDL: "
                             f"{sorted(distances.items() ^ values.items())}")
        # The scene can hold more objects than the problem, so compare what the problem uses.
        found = {fact for fact in inferred if fact[0] in INFERRED_PREDICATES and fact[1] in objects}
        stated = {fact for fact in stated if fact[0] in signatures}  # the blue tray is in every scene
        actual = stated | found
        if actual != expected:
            raise ValueError(f"{filename}: PDDL initial facts differ; missing={expected-actual}, extra={actual-expected}")
        for fact, meaning in (("needs_emptying", {fact[1] for fact in expected if fact[0] == "contains_liquid"}),
                              ("blocked", {fact[2] for fact in expected if fact[0] == "blocks"})):
            if {found[1] for found in inferred if found[0] == fact} != meaning:
                raise ValueError(f"{filename}: {ONTOLOGY_ONLY[fact]} should hold for {sorted(meaning)}")
        holder = ON_COUNTER | {fact[1]: fact[2] for fact in expected if fact[0] == "inside"}
        where = {(fact[1], thing) for fact in expected if fact[0] == "object_at"
                 for thing in (holder[fact[2]], "kitchen")}
        if {fact[1:] for fact in inferred if fact[0] == "located_at"} != where:
            raise ValueError(f"{filename}: the objects should be located at {sorted(where)}")
        invariants(actual, objects)
        print(f"STATIC PASS {filename}: PDDL initial facts match, {len(stated)} stated and "
              f"{len(found)} inferred by HermiT; {len(distances)} distances match")
        routes = sorting_routes(filename)
        if not {name for name, kind in objects.items() if kind == "movable_object"} <= routes.keys() or \
                routes.keys() != sorting_reasons(filename, OUT).keys():
            raise ValueError(f"{filename}: an object has no destination or no reason")
    used = {(obj, route[0]) for filename in PROBLEMS for obj, route in sorting_routes(filename).items()}
    for obj, destination in sorted(used):
        print(f"STATIC PASS destination used by the robot: {obj} -> {destination}")
    print("STATIC PASS schema, definitions, rules, scene models, mappings and snapshot separation")


def holding_the_pot(onto):
    """The kitchen with more objects has no state, so Tiago can hold anything there."""
    onto.tiago.holding = onto.pot_1


def reasoning_check(negative_test=False):
    try:
        from owlready2 import OwlReadyInconsistentOntologyError
        from ontology_reasoning import FILES, infer, reasoner_name, results
    except ImportError as error:
        raise RuntimeError("--reason needs owlready2 (set PYTHONPATH to a local install)") from error
    print(f"REASONER {reasoner_name()}")
    for filename in FILES:
        actual = results(OUT / filename)
        saved = saved_results(filename, OUT)
        if actual != {key: saved[key] for key in actual}:
            raise ValueError(f"{filename}: HermiT inferred {actual}, which differs from the saved result")
        print(f"HERMIT PASS {filename}: consistent; newly inferred {', '.join(actual['facts'])}")
    for obj, sentence in sorting_reasons(MORE_OBJECTS_FILE, OUT).items():
        print(f"REASON {obj}: {sentence}")
    if not negative_test:
        return

    problem = OUT / "problem_02_initial.owl"
    without = infer(problem, lambda onto: setattr(onto.cokecan_1, "made_of", None))
    if any("cokecan_1" in fact for fact in without if fact[0] in ("recycling_candidate", "valid_destination")) or ("valid_destination", "glass_1", "glass_storage") not in without:
        raise ValueError(f"a can of unknown material should get no destination: {sorted(without)}")
    print("HERMIT PASS can of unknown material: no destination; the glass keeps its own")
    without = infer(problem, lambda onto: onto.glass_1.is_a.remove(onto.IntactItem))
    if any(fact[:2] == ("valid_destination", "glass_1") for fact in without):
        raise ValueError(f"a glass of unknown condition should get no destination: {sorted(without)}")
    print("HERMIT PASS glass that may be broken: no destination")
    contradictions = {
        "Can + DrinkingGlass": lambda onto: onto.cokecan_1.is_a.append(onto.DrinkingGlass),
        "single-use + reusable glass": lambda onto: onto.glass_1.is_a.append(onto.SingleUseItem),
        "intact + broken glass": lambda onto: onto.glass_1.is_a.append(onto.BrokenItem),
        "blocked + reachable glass": lambda onto: (onto.cokecan_1.blocks.append(onto.glass_1),
                                                   onto.glass_1.is_a.append(onto.ReachableItem)),
        "dirty + clean place": lambda onto: onto.pickup_area.is_a.extend([onto.DirtyPlace, onto.CleanPlace]),
        "hand_empty + holding a tool": lambda onto: setattr(onto.tiago, "holding_tool", onto.Sponge("sponge_2")),
        "hand_empty + holding": lambda onto: setattr(onto.tiago, "holding", onto.cokecan_1),
        "EmptyGlass + ContainsLiquid": lambda onto: onto.glass_1.is_a.append(onto.EmptyGlass),
        "holding something too heavy": holding_the_pot,
    }
    with_dishwasher = OUT / "problem_08_initial.owl"
    unused = infer(with_dishwasher, lambda onto: (onto.glass_1.is_a.remove(onto.ContainsLiquid),
                                                  onto.glass_1.is_a.append(onto.UnusedItem)))
    if {fact[1:] for fact in unused if fact[0] == "valid_destination"} != {
            ("cokecan_1", "recycling_area"), ("glass_1", "glass_storage")}:
        raise ValueError(f"an unused glass should go to the storage: {sorted(unused)}")
    print("HERMIT PASS the same glass, unused: storage instead of dishwasher")
    files = {holding_the_pot: OUT / MORE_OBJECTS_FILE}
    for label, change in (("used + unused glass", lambda onto: onto.glass_1.is_a.append(onto.UnusedItem)),
                          ("open + closed dishwasher", lambda onto: onto.dishwasher.is_a.append(onto.OpenAppliance))):
        contradictions[label], files[change] = change, with_dishwasher
    with_drink = OUT / "problem_09_initial.owl"
    for label, change in (("not in the fridge", lambda onto: setattr(onto.drink_1, "object_at", onto.pickup_area)),
                          ("already used", lambda onto: (onto.drink_1.is_a.remove(onto.UnusedItem),
                                                         onto.drink_1.is_a.append(onto.UsedItem)))):
        found = {fact[2] for fact in infer(with_drink, change) if fact[:2] == ("valid_destination", "drink_1")}
        if found != ({"recycling_area"} if label == "already used" else set()):
            raise ValueError(f"a drink that is {label} should not be served: {sorted(found)}")
        print(f"HERMIT PASS the drink, but {label}: {' '.join(found) or 'no destination'}, and not for the guest")
    for label, change in contradictions.items():
        try:
            infer(files.get(change, problem), change)
        except OwlReadyInconsistentOntologyError:
            print(f"HERMIT PASS temporary contradiction: {label} detected inconsistent")
        else:
            raise ValueError(f"HermiT missed the intentional contradiction {label}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reason", action="store_true", help="run real HermiT classification")
    parser.add_argument("--negative-test", action="store_true",
                        help="also test unknown facts and temporary contradictions")
    args = parser.parse_args()
    if args.negative_test and not args.reason:
        parser.error("--negative-test requires --reason")
    try:
        static_check()
        if args.reason:
            reasoning_check(args.negative_test)
    except (ValueError, ET.ParseError, RuntimeError, FileNotFoundError) as exc:
        print(f"ONTOLOGY FAIL: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
