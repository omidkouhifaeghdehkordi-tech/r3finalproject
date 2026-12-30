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

from ontology_contract import (BASE, CONDITION, EXPECTED_FUNCTIONS, EXPECTED_SIGNATURES,
                               INFERRED_CLASSES, INFERRED_PREDICATES, KITCHEN_PARTS, LOCATIONS,
                               MADE_OF, MORE_OBJECTS, MORE_OBJECTS_FILE, MORE_THINGS,
                               ONTOLOGY_ONLY, OUT, PROBLEMS, ROOT, RULES, SCENE, SCENE_IDS,
                               UNARY_CLASSES, drive_name, inferred_facts, saved_results,
                               sorting_reasons, sorting_routes)
from validate_pddl_plan import (domain_data, function_data, initial_state, invariants, read_expr,
                                sections, typed)

RDF = "http://www.w3.org/1999/02/22-rdf-syntax-ns#"
OWL = "http://www.w3.org/2002/07/owl#"
RDFS = "http://www.w3.org/2000/01/rdf-schema#"
SWRL = "http://www.w3.org/2003/11/swrl#"
SUBCLASS = {"SingleUseItem": "MovableObject", "ReusableItem": "MovableObject",
            "Can": "SingleUseItem", "Bottle": "SingleUseItem", "DrinkingGlass": "ReusableItem",
            "Mug": "ReusableItem", "IntactItem": "MovableObject", "BrokenItem": "MovableObject",
            "RecyclableMaterial": "Material", "Metal": "RecyclableMaterial",
            "GlassMaterial": "RecyclableMaterial", "Plastic": "RecyclableMaterial",
            "CeramicMaterial": "Material",
            "PickupLocation": "Location", "RecyclingLocation": "Location",
            "GlassStorageLocation": "Location", "DishStorageLocation": "Location",
            "WasteLocation": "Location", "SinkLocation": "Location",
            "Appliance": "KitchenFixture", "Fridge": "Appliance", "Oven": "Appliance",
            "Hob": "Appliance", "Sink": "KitchenFixture", "HandEmptyRobot": "Robot",
            "AwaitingClassification": "MovableObject", "RecyclingCandidate": "MovableObject",
            "GlassStorageCandidate": "MovableObject", "DishStorageCandidate": "MovableObject",
            "WasteCandidate": "MovableObject", "ContainsLiquid": "MovableObject",
            "EmptyGlass": "DrinkingGlass", "NeedsEmptying": "MovableObject"}
CLASSES = SUBCLASS.keys() | {"Robot", "MovableObject", "Location", "KitchenFixture", "Material",
                             "Drive"}
PROPERTIES = set(EXPECTED_SIGNATURES) - UNARY_CLASSES.keys() - INFERRED_CLASSES.keys()
ROLE = {"tiago": "Robot", "cokecan_1": "Can", "glass_1": "DrinkingGlass",
        "kitchen": "KitchenFixture", "recycling_tray": "KitchenFixture",
        "glass_storage_tray": "KitchenFixture", "pickup_area": "PickupLocation",
        "glass_pickup_area": "PickupLocation",
        "recycling_area": "RecyclingLocation", "glass_storage": "GlassStorageLocation",
        "aluminium": "Metal", "ordinary_glass": "GlassMaterial", **KITCHEN_PARTS}
MORE_ROLES = {**MORE_THINGS, **{obj: classes[0] for obj, (classes, _) in MORE_OBJECTS.items()}}
OWL_SIGNATURES = {"robot_at": ("Robot", "Location"),
                  "object_at": ("MovableObject", "Location"),
                  "holding": ("Robot", "MovableObject"),
                  "connected": ("Location", "Location"),
                  "drive_from": ("Drive", "Location"),
                  "drive_to": ("Drive", "Location"),
                  "valid_destination": ("MovableObject", "Location"),
                  "assigned_destination": ("MovableObject", "Location"),
                  "sorted_at": ("MovableObject", "Location"),
                  "made_of": ("MovableObject", "Material"),
                  "part_of": ("KitchenFixture", "KitchenFixture"),
                  "in_front_of": ("Location", "KitchenFixture"),
                  "marksLocation": ("KitchenFixture", "Location")}
FUNCTIONAL = {"robot_at", "object_at", "holding", "assigned_destination", "sorted_at", "made_of",
              "drive_from", "drive_to"}
DRIVE_PROPERTIES = {"drive_from", "drive_to"}
# Scene knowledge without a PDDL counterpart, the same in every file.
SCENE_FACTS = ({("made_of", obj, material) for obj, material in MADE_OF.items()} |
               {("part_of", part, "kitchen") for part in KITCHEN_PARTS} |
               {("in_front_of", "glass_storage", "sink"),
                ("marksLocation", "recycling_tray", "recycling_area"),
                ("marksLocation", "glass_storage_tray", "glass_storage")})
MORE_FACTS = {("made_of", obj, material) for obj, (_, material) in MORE_OBJECTS.items()}
SCENE_PROPERTIES = {fact[0] for fact in SCENE_FACTS}
CONDITIONS = {"IntactItem", "BrokenItem"}
# class: (classes, property, kind of value) in its definition
DEFINITIONS = {
    "RecyclingCandidate": ({"SingleUseItem"}, {"made_of"}, {"RecyclableMaterial"}),
    "GlassStorageCandidate": ({"ReusableItem", "IntactItem"}, {"made_of"}, {"GlassMaterial"}),
    "DishStorageCandidate": ({"ReusableItem", "IntactItem"}, {"made_of"}, {"CeramicMaterial"}),
    "WasteCandidate": ({"ReusableItem", "BrokenItem"}, set(), set()),
    "NeedsEmptying": ({"GlassStorageCandidate", "ContainsLiquid"}, set(), set()),
    "SinkLocation": ({"Location"}, {"in_front_of"}, {"Sink"})}
# Never stated in the files; HermiT has to find them.
INFERRED = {*INFERRED_CLASSES.values(), *ONTOLOGY_ONLY.values()}


def local_ref(element, attribute):
    value = element.attrib.get("{" + RDF + "}" + attribute, "")
    return value.rsplit("#", 1)[-1] if value else ""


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
    if found != set(RULES):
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
    if (set(classes) != CLASSES or obj_props != PROPERTIES | SCENE_PROPERTIES | DRIVE_PROPERTIES
            or data_props != {"modelPath", "distance"}):
        raise ValueError(f"{path.name}: missing or unexpected classes/properties")
    for name, parent in SUBCLASS.items():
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
        if name == "connected" and "SymmetricProperty" in property_types:
            # Both ways are open now, but the PDDL still states each way as its own fact.
            raise ValueError(f"{path.name}: directed PDDL connection became symmetric")
    empty_axiom = classes["HandEmptyRobot"].find("{" + OWL + "}equivalentClass")
    if empty_axiom is None:
        raise ValueError(f"{path.name}: hand_empty class has no equivalence axiom")
    if ({local_ref(e, "resource") for e in empty_axiom.iter("{" + OWL + "}onProperty")} != {"holding"}
            or {local_ref(e, "resource") for e in empty_axiom.iter("{" + OWL + "}someValuesFrom")} != {"MovableObject"}
            or empty_axiom.find(".//{" + OWL + "}complementOf") is None):
        raise ValueError(f"{path.name}: hand_empty class no longer means no held object")
    for name, expected in DEFINITIONS.items():
        definition = classes[name].find("{" + OWL + "}equivalentClass")
        found = () if definition is None else (
            {local_ref(e, "about") for e in definition.iter("{" + RDF + "}Description")},
            {local_ref(e, "resource") for e in definition.iter("{" + OWL + "}onProperty")},
            {local_ref(e, "resource") for e in definition.iter("{" + OWL + "}someValuesFrom")})
        if found != expected:
            raise ValueError(f"{path.name}: the definition of {name} changed: {found}, not {expected}")
    check_rules(root, path.name)
    more = path.name == MORE_OBJECTS_FILE
    roles = {**ROLE, **MORE_ROLES} if more else ROLE
    conditions = {name: {kind} for name, kind in CONDITION.items()}
    if more:
        conditions |= {obj: CONDITIONS & set(kinds) for obj, (kinds, _) in MORE_OBJECTS.items()}
    individuals, drives = {}, {}
    facts = set()
    scene_facts = set()
    for node in root.findall("{" + OWL + "}NamedIndividual"):
        name = local_ref(node, "about")
        if name in individuals or name in drives:
            raise ValueError(f"{path.name}: duplicate individual {name}")
        types = {local_ref(child, "resource") for child in node.findall("{" + RDF + "}type")}
        if "Drive" in types:
            drives[name] = node
            continue
        individuals[name] = node
        if roles.get(name) not in types:
            raise ValueError(f"{path.name}: {name} lacks expected direct type")
        if types & CONDITIONS != conditions.get(name, set()):
            raise ValueError(f"{path.name}: {name} has another condition: {sorted(types & CONDITIONS)}")
        if types & INFERRED:
            raise ValueError(f"{path.name}: {name} states an inferred class: {sorted(types & INFERRED)}")
        for predicate, cls in UNARY_CLASSES.items():
            if cls in types and (path.name in PROBLEMS or
                                 predicate not in {"recycling_station", "glass_storage_station"}):
                facts.add((predicate, name))
        for child in node:
            predicate = child.tag.rsplit("}", 1)[-1]
            if predicate == "valid_destination":
                raise ValueError(f"{path.name}: the destination of {name} is stated, not inferred")
            if predicate in PROPERTIES:
                target = local_ref(child, "resource")
                if not target:
                    raise ValueError(f"{path.name}: empty {predicate} target")
                facts.add((predicate, name, target))
            elif predicate in SCENE_PROPERTIES:
                scene_facts.add((predicate, name, local_ref(child, "resource")))
            elif predicate == "modelPath":
                model = child.text or ""
                if not model.startswith("models/") or not (ROOT / model).is_file():
                    raise ValueError(f"{path.name}: invalid local model path {model}")
    if set(individuals) != set(roles):
        raise ValueError(f"{path.name}: scene/PDDL individual coverage differs")
    expected_facts = SCENE_FACTS | MORE_FACTS if more else SCENE_FACTS
    if scene_facts != expected_facts:
        raise ValueError(f"{path.name}: scene facts differ: {sorted(scene_facts ^ expected_facts)}")
    all_different = root.find("{" + OWL + "}AllDifferent")
    if all_different is None:
        raise ValueError(f"{path.name}: missing distinct-name axiom")
    distinct = {local_ref(e, "about") for e in all_different.iter("{" + RDF + "}Description")}
    if distinct != set(roles) | set(drives):
        raise ValueError(f"{path.name}: PDDL individuals are not all distinct")
    for name in SCENE_IDS:
        paths = [e for e in individuals[name] if e.tag.rsplit("}", 1)[-1] == "modelPath"]
        if len(paths) != 1:
            raise ValueError(f"{path.name}: {name} needs one modelPath")
        scene_node = next(e for tag in ("Robot", "Obstacle") for e in ET.parse(SCENE).iter(tag)
                          if e.find("KauthamName").attrib["name"] == name)
        expected_model = "models" + scene_node.attrib[scene_node.tag.lower()]
        if paths[0].text != expected_model:
            raise ValueError(f"{path.name}: {name} modelPath differs from scene")
    return facts, parse_drives(drives, path.name)


def static_check():
    domain = read_expr(ROOT / "scenarios/kitchen_sorting/pddl/domain.pddl")
    domain_name, types, signatures, _ = domain_data(domain)
    if domain_name != "kitchen_sorting" or types != {"robot", "movable_object", "location"}:
        raise ValueError("PDDL types/name changed")
    if signatures != EXPECTED_SIGNATURES or function_data(domain) != EXPECTED_FUNCTIONS:
        raise ValueError("PDDL predicate or function signature changed")
    scene = ET.parse(SCENE)
    scene_names = {e.find("KauthamName").attrib["name"]
                   for tag in ("Robot", "Obstacle") for e in scene.iter(tag)}
    if scene_names != SCENE_IDS:
        raise ValueError("custom scene object IDs changed")
    for filename in ("kitchen_sorting.owl", MORE_OBJECTS_FILE):
        if any(parse_owl(OUT / filename)):
            raise ValueError(f"{filename} contains a dynamic PDDL state fact")
    for filename, source in PROBLEMS.items():
        data = sections(read_expr(ROOT / "scenarios/kitchen_sorting/pddl" / source))
        objects = typed(data[":objects"])
        if {x for x, t in objects.items() if t == "location"} != LOCATIONS:
            raise ValueError(f"{source}: location set changed")
        expected, values = initial_state(data, objects, signatures, EXPECTED_FUNCTIONS)
        del values[("total-cost",)]  # a counter of the planner, not knowledge about the kitchen
        (stated, distances), inferred = parse_owl(OUT / filename), inferred_facts(filename, OUT)
        if distances != values:
            raise ValueError(f"{filename}: distances differ from the PDDL: "
                             f"{sorted(distances.items() ^ values.items())}")
        # The scene can hold more objects than the problem, so compare what the problem uses.
        found = {fact for fact in inferred if fact[0] in INFERRED_PREDICATES and fact[1] in objects}
        actual = stated | found
        if actual != expected:
            raise ValueError(f"{filename}: PDDL initial facts differ; missing={expected-actual}, extra={actual-expected}")
        liquid = {fact[1] for fact in expected if fact[0] == "contains_liquid"}
        if {fact[1] for fact in inferred if fact[0] == "needs_emptying"} != liquid:
            raise ValueError(f"{filename}: NeedsEmptying differs from the glasses with liquid: {liquid}")
        invariants(actual, objects)
        print(f"STATIC PASS {filename}: PDDL initial facts match, {len(stated)} stated and "
              f"{len(found)} inferred by HermiT; {len(distances)} distances match")
    for obj, (destination, *_) in sorted(sorting_routes().items()):
        if obj not in sorting_reasons():
            raise ValueError(f"no saved reason for the destination of {obj}")
        print(f"STATIC PASS destination used by the robot: {obj} -> {destination}")
    print("STATIC PASS schema, definitions, rules, scene models, mappings and snapshot separation")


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
    if any("cokecan_1" in fact for fact in without) or ("valid_destination", "glass_1", "glass_storage") not in without:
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
        "hand_empty + holding": lambda onto: setattr(onto.tiago, "holding", onto.cokecan_1),
        "EmptyGlass + ContainsLiquid": lambda onto: onto.glass_1.is_a.append(onto.EmptyGlass),
    }
    for label, change in contradictions.items():
        try:
            infer(problem, change)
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
