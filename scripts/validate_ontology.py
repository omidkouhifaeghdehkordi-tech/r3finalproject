#!/usr/bin/env python3
"""Check OWL syntax/PDDL coverage; optionally run genuine HermiT reasoning.

Static checks use only the Python standard library. --reason requires the
separately installed owlready2==0.51 and Java; it does not fake inference.
"""

import argparse
from pathlib import Path
import sys
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from ontology_contract import (BASE, EXPECTED_SIGNATURES, LOCATIONS, OUT,
                               PROBLEMS, ROOT, SCENE, SCENE_IDS, UNARY_CLASSES, CANDIDATE_STATIONS, SORTING_ROUTES)
from validate_pddl_plan import atom, domain_data, invariants, read_expr, sections, typed

RDF = "http://www.w3.org/1999/02/22-rdf-syntax-ns#"
OWL = "http://www.w3.org/2002/07/owl#"
RDFS = "http://www.w3.org/2000/01/rdf-schema#"
CLASSES = {"Robot", "MovableObject", "Can", "DrinkingGlass", "Location",
           "PickupLocation", "RecyclingLocation", "GlassStorageLocation",
    "KitchenFixture", "HandEmptyRobot", "RecyclingCandidate",
           "GlassStorageCandidate", "AwaitingClassification",
           "SinkLocation", "ContainsLiquid", "EmptyGlass", "NeedsEmptying"}
PROPERTIES = set(EXPECTED_SIGNATURES) - UNARY_CLASSES.keys() - CANDIDATE_STATIONS.keys()
ROLE = {"tiago": "Robot", "cokecan_1": "Can", "glass_1": "DrinkingGlass",
        "kitchen": "KitchenFixture", "recycling_tray": "KitchenFixture",
        "glass_storage_tray": "KitchenFixture", "pickup_area": "PickupLocation",
        "glass_pickup_area": "PickupLocation",
        "recycling_area": "RecyclingLocation", "glass_storage": "GlassStorageLocation"}
SUBCLASS = {"Can": "MovableObject", "DrinkingGlass": "MovableObject",
            "PickupLocation": "Location", "RecyclingLocation": "Location",
            "GlassStorageLocation": "Location", "HandEmptyRobot": "Robot",
            "AwaitingClassification": "MovableObject", "RecyclingCandidate": "MovableObject", "GlassStorageCandidate": "MovableObject",
            "SinkLocation": "Location", "ContainsLiquid": "MovableObject",
            "EmptyGlass": "DrinkingGlass", "NeedsEmptying": "MovableObject"}
OWL_SIGNATURES = {"robot_at": ("Robot", "Location"),
                  "object_at": ("MovableObject", "Location"),
                  "holding": ("Robot", "MovableObject"),
                  "connected": ("Location", "Location"),
                  "valid_destination": ("MovableObject", "Location"),
                  "assigned_destination": ("MovableObject", "Location"),
                  "sorted_at": ("MovableObject", "Location"),
                  "marksLocation": ("KitchenFixture", "Location")}
# Never asserted in the files; HermiT has to find them.
INFERRED = ("RecyclingCandidate", "GlassStorageCandidate", "NeedsEmptying")
EXPECTED_REASONING = {
    "kitchen_sorting.owl": set(),
    "problem_01_initial.owl": {("cokecan_1", "RecyclingCandidate")},
    "problem_02_initial.owl": {("cokecan_1", "RecyclingCandidate"),
                               ("glass_1", "GlassStorageCandidate"),
                               ("glass_1", "NeedsEmptying")},
    "problem_03_initial.owl": {("cokecan_1", "RecyclingCandidate"),
                               ("glass_1", "GlassStorageCandidate")},
}


def local_ref(element, attribute):
    value = element.attrib.get("{" + RDF + "}" + attribute, "")
    return value.rsplit("#", 1)[-1] if value else ""


def parse_owl(path):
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
    if set(classes) != CLASSES or obj_props != PROPERTIES | {"marksLocation"} or data_props != {"modelPath"}:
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
        if ("FunctionalProperty" in property_types) != (name in {"robot_at", "object_at", "holding", "assigned_destination", "sorted_at"}):
            raise ValueError(f"{path.name}: {name} functionality differs from task model")
        if name == "connected" and "SymmetricProperty" in property_types:
            raise ValueError(f"{path.name}: directed PDDL connection became symmetric")
    empty_axiom = classes["HandEmptyRobot"].find("{" + OWL + "}equivalentClass")
    if empty_axiom is None:
        raise ValueError(f"{path.name}: hand_empty class has no equivalence axiom")
    if ({local_ref(e, "resource") for e in empty_axiom.iter("{" + OWL + "}onProperty")} != {"holding"}
            or {local_ref(e, "resource") for e in empty_axiom.iter("{" + OWL + "}someValuesFrom")} != {"MovableObject"}
            or empty_axiom.find(".//{" + OWL + "}complementOf") is None):
        raise ValueError(f"{path.name}: hand_empty class no longer means no held object")
    for candidate, destination in (("RecyclingCandidate", "RecyclingLocation"),
                                   ("GlassStorageCandidate", "GlassStorageLocation")):
        equivalent = classes[candidate].find("{" + OWL + "}equivalentClass")
        if equivalent is None:
            raise ValueError(f"{path.name}: {candidate} has no equivalent-class axiom")
        props = {local_ref(e, "resource") for e in equivalent.iter("{" + OWL + "}onProperty")}
        values = {local_ref(e, "resource") for e in equivalent.iter("{" + OWL + "}someValuesFrom")}
        if props != {"valid_destination"} or values != {destination}:
            raise ValueError(f"{path.name}: {candidate} axiom does not match destination role")
        if not any(local_ref(e, "about") == "MovableObject"
                   for e in equivalent.iter("{" + RDF + "}Description")):
            raise ValueError(f"{path.name}: {candidate} axiom omits MovableObject")
    needs = classes["NeedsEmptying"].find("{" + OWL + "}equivalentClass")
    parts = set() if needs is None else {local_ref(e, "about")
                                         for e in needs.iter("{" + RDF + "}Description")}
    if parts != {"GlassStorageCandidate", "ContainsLiquid"}:
        raise ValueError(f"{path.name}: NeedsEmptying no longer means a storable glass with liquid")
    individuals = {}
    facts = set()
    markers = {}
    for node in root.findall("{" + OWL + "}NamedIndividual"):
        name = local_ref(node, "about")
        if name in individuals:
            raise ValueError(f"{path.name}: duplicate individual {name}")
        individuals[name] = node
        types = {local_ref(child, "resource") for child in node.findall("{" + RDF + "}type")}
        if ROLE.get(name) not in types:
            raise ValueError(f"{path.name}: {name} lacks expected direct type")
        if types & set(INFERRED):
            raise ValueError(f"{path.name}: inferred candidate was explicitly asserted")
        for predicate, cls in UNARY_CLASSES.items():
            if cls in types and (path.name != "kitchen_sorting.owl" or
                                 predicate not in {"recycling_station", "glass_storage_station", "sink_station"}):
                facts.add((predicate, name))
        for child in node:
            predicate = child.tag.rsplit("}", 1)[-1]
            if predicate in PROPERTIES:
                target = local_ref(child, "resource")
                if not target:
                    raise ValueError(f"{path.name}: empty {predicate} target")
                facts.add((predicate, name, target))
            elif predicate == "marksLocation":
                markers.setdefault(name, set()).add(local_ref(child, "resource"))
            elif predicate == "modelPath":
                model = child.text or ""
                if not model.startswith("models/") or not (ROOT / model).is_file():
                    raise ValueError(f"{path.name}: invalid local model path {model}")
    if set(individuals) != set(ROLE):
        raise ValueError(f"{path.name}: scene/PDDL individual coverage differs")
    if markers != {"recycling_tray": {"recycling_area"},
                   "glass_storage_tray": {"glass_storage"}}:
        raise ValueError(f"{path.name}: tray-to-PDDL location mapping differs")
    all_different = root.find("{" + OWL + "}AllDifferent")
    if all_different is None:
        raise ValueError(f"{path.name}: missing distinct-name axiom")
    distinct = {local_ref(e, "about") for e in all_different.iter("{" + RDF + "}Description")}
    if distinct != set(ROLE):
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
    permissions = [(fact[1], fact[2]) for fact in facts if fact[0] == "valid_destination"]
    facts.update((candidate, obj)
                 for obj, destination in permissions
                 for candidate, station in CANDIDATE_STATIONS.items()
                 if (station, destination) in facts)
    return facts


def static_check():
    domain_name, types, signatures, _ = domain_data(read_expr(
        ROOT / "scenarios/kitchen_sorting/pddl/domain.pddl"))
    if domain_name != "kitchen_sorting" or types != {"robot", "movable_object", "location"}:
        raise ValueError("PDDL types/name changed")
    if signatures != EXPECTED_SIGNATURES:
        raise ValueError("PDDL predicate signature changed")
    scene = ET.parse(SCENE)
    scene_names = {e.find("KauthamName").attrib["name"]
                   for tag in ("Robot", "Obstacle") for e in scene.iter(tag)}
    if scene_names != SCENE_IDS:
        raise ValueError("custom scene object IDs changed")
    shared = parse_owl(OUT / "kitchen_sorting.owl")
    if shared:
        raise ValueError("shared ontology contains a dynamic PDDL state fact")
    for filename, source in PROBLEMS.items():
        data = sections(read_expr(ROOT / "scenarios/kitchen_sorting/pddl" / source))
        objects = typed(data[":objects"])
        if {x for x, t in objects.items() if t == "location"} != LOCATIONS:
            raise ValueError(f"{source}: location set changed")
        expected = {atom(f, {}, objects, signatures) for f in data[":init"]}
        actual = parse_owl(OUT / filename)
        for permission in (fact for fact in expected if fact[0] == "valid_destination"):
            _, obj, destination = permission
            expected_destination, candidate, station = SORTING_ROUTES[obj]
            if destination != expected_destination or not {(candidate, obj),
                                                           (station, destination)} <= expected:
                raise ValueError(f"{filename}: runtime semantic route disagrees with {permission}")
        if actual != expected:
            raise ValueError(f"{filename}: PDDL initial facts differ; missing={expected-actual}, extra={actual-expected}")
        invariants(actual, objects)
        print(f"STATIC PASS {filename}: {len(actual)} exact PDDL initial facts")
    print("STATIC PASS schema, RDF/XML, scene models, mappings and snapshot separation")


def reasoning_check(negative_test=False):
    try:
        from owlready2 import World, sync_reasoner, OwlReadyInconsistentOntologyError
        import owlready2
    except ImportError as error:
        raise RuntimeError("--reason requires owlready2==0.51 (set PYTHONPATH to local install)") from error
    if owlready2.VERSION != "0.51":
        raise RuntimeError(f"reasoning validated with owlready2 0.51, found {owlready2.VERSION}")
    hermit_jar = Path(owlready2.__file__).parent / "hermit/HermiT.jar"
    with ZipFile(hermit_jar) as archive:
        manifest = archive.read("META-INF/MANIFEST.MF").decode("utf-8", errors="replace")
    version_line = next((line for line in manifest.splitlines()
                         if line.startswith("Implementation-Version:")), "")
    if not version_line:
        raise RuntimeError("bundled HermiT version not available")
    print(f"REASONER Owlready2 {owlready2.VERSION}; HermiT {version_line.split(':', 1)[1].strip()}")
    for filename, expected in EXPECTED_REASONING.items():
        world = World()
        onto = world.get_ontology((OUT / filename).resolve().as_uri()).load()
        for name, candidate in expected:
            if onto[candidate] in onto[name].is_a:
                raise ValueError(f"{filename}: {candidate} was already asserted on {name}")
        sync_reasoner([onto], debug=0)
        actual = {(name, candidate)
                  for name in ("cokecan_1", "glass_1")
                  for candidate in INFERRED
                  if onto[candidate] in onto[name].INDIRECT_is_a}
        if actual != expected:
            raise ValueError(f"{filename}: HermiT inferred {actual}, expected {expected}")
        print(f"HERMIT PASS {filename}: consistent; newly inferred {sorted(actual)}")
    if negative_test:
        world = World()
        onto = world.get_ontology((OUT / "problem_02_initial.owl").resolve().as_uri()).load()
        onto.cokecan_1.is_a.append(onto.DrinkingGlass)
        try:
            sync_reasoner([onto], debug=0)
        except OwlReadyInconsistentOntologyError:
            print("HERMIT PASS temporary contradiction: Can + DrinkingGlass detected inconsistent")
        else:
            raise ValueError("HermiT missed intentional Can/DrinkingGlass contradiction")
        world = World()
        onto = world.get_ontology((OUT / "problem_02_initial.owl").resolve().as_uri()).load()
        onto.tiago.holding = onto.cokecan_1
        try:
            sync_reasoner([onto], debug=0)
        except OwlReadyInconsistentOntologyError:
            print("HERMIT PASS temporary contradiction: hand_empty + holding detected inconsistent")
        else:
            raise ValueError("HermiT missed intentional hand_empty/holding contradiction")
        world = World()
        onto = world.get_ontology((OUT / "problem_02_initial.owl").resolve().as_uri()).load()
        onto.glass_1.is_a.append(onto.EmptyGlass)
        try:
            sync_reasoner([onto], debug=0)
        except OwlReadyInconsistentOntologyError:
            print("HERMIT PASS temporary contradiction: EmptyGlass + ContainsLiquid detected inconsistent")
        else:
            raise ValueError("HermiT missed intentional empty/liquid contradiction")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reason", action="store_true", help="run real HermiT classification")
    parser.add_argument("--negative-test", action="store_true",
                        help="also reject a temporary contradictory individual")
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
