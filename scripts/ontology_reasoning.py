"""Run HermiT on the project's OWL files, collect the facts that it adds and explain them.

Needs owlready2 and Java. The course image has both. The results are saved, so the
Behavior Tree server and the static checks need neither.
"""

import json
from pathlib import Path
from zipfile import ZipFile

import owlready2
from owlready2 import And, Restriction, World, sync_reasoner_hermit

from ontology_contract import (INFERRED, INFERRED_CLASSES, MORE_OBJECTS_FILE, ONTOLOGY_ONLY, OUT,
                               PROBLEMS, SCHEMA_FILE, UNARY_CLASSES, fingerprint, plain_words)

TESTED_VERSIONS = ("0.46", "0.51")  # course image, pip install
FILES = (SCHEMA_FILE, MORE_OBJECTS_FILE, *PROBLEMS)


def reasoner_name():
    if owlready2.VERSION not in TESTED_VERSIONS:
        raise RuntimeError(f"tested with owlready2 {' and '.join(TESTED_VERSIONS)}, "
                           f"found {owlready2.VERSION}")
    with ZipFile(Path(owlready2.__file__).parent / "hermit/HermiT.jar") as archive:
        manifest = archive.read("META-INF/MANIFEST.MF").decode("utf-8", errors="replace")
    version = next((line.split(":", 1)[1].strip() for line in manifest.splitlines()
                    if line.startswith("Implementation-Version:")), None)
    if version is None:
        raise RuntimeError("bundled HermiT version not available")
    return f"HermiT {version}, called through Owlready2 {owlready2.VERSION}"


def known_facts(onto):
    """Destinations, positions and inferred classes that currently hold, in PDDL notation."""
    classes = {**INFERRED_CLASSES, **ONTOLOGY_ONLY}
    facts = {(relation, obj.name, place.name) for relation in ("valid_destination", "located_at")
             for obj in onto.MovableObject.instances() for place in getattr(obj, relation)}
    return facts | {(fact, thing.name) for fact, name in classes.items() if onto[name]
                    for thing in onto[name].instances()}


def reasoned(path, change=None):
    """One file after HermiT. `change` edits the loaded copy first; the file stays as it is."""
    world = World()
    onto = world.get_ontology(Path(path).resolve().as_uri()).load()
    stated = known_facts(onto)
    if stated:
        raise ValueError(f"{Path(path).name}: stated although it should be inferred: {sorted(stated)}")
    if change:
        with onto:
            change(onto)
    sync_reasoner_hermit(world, infer_property_values=True, debug=0)
    return onto


def infer(path, change=None):
    """The facts HermiT adds to one file."""
    return known_facts(reasoned(path, change))


def words(entity):
    """Plain words for a name of the ontology: SingleUseItem -> single-use item."""
    return plain_words(entity.name)


def an(text):
    return f"{'an' if text[0] in 'aeiou' and not text.startswith('use') else 'a'} {text}"


def kind_of(thing):
    """What to call an object: its most specific kind.

    A state, such as empty, can change, and an inferred class is what the sentence explains.
    """
    onto = thing.namespace.ontology
    not_a_kind = {*UNARY_CLASSES.values(), *INFERRED_CLASSES.values(), *ONTOLOGY_ONLY.values()}
    kinds = {kind for use in (onto.SingleUseItem, onto.ReusableItem)
             for kind in use.descendants(include_self=False).intersection(thing.INDIRECT_is_a)
             if kind.name not in not_a_kind}
    most_specific = [kind for kind in kinds if not kinds & kind.descendants(include_self=False)]
    return words(min(most_specific, key=words)) if kinds else "object"


def reasons(thing, candidate):
    """The parts of a definition, each with the fact about this object that fulfils it."""
    definition = candidate.equivalent_to[0]
    for part in definition.Classes if isinstance(definition, And) else [definition]:
        if isinstance(part, Restriction):  # property some class
            values = getattr(thing, part.property.name)
            value = next(v for v in (values if isinstance(values, list) else [values])
                         if part.value in v.INDIRECT_is_a)
            yield (f"it is {words(part.property)} {words(value)}, "
                   f"which is {an(words(part.value))}")
        else:
            yield f"it is {an(words(part))}"


def explain(onto, thing, name=None):
    """One sentence with the inferred destination and why, or None without a destination."""
    for rule in onto.world.rules():
        candidate, location = (atom.class_predicate for atom in rule.body)
        places = [place for place in thing.valid_destination if location in place.INDIRECT_is_a]
        if candidate in thing.INDIRECT_is_a and places:
            *first, last = reasons(thing, candidate)
            return (f"The {name or kind_of(thing)} belongs in the {words(places[0])}, because "
                    f"{', '.join(first)}, and {last}.")
    return None


def explanations(onto):
    found = {thing.name: explain(onto, thing) for thing in onto.MovableObject.instances()}
    return {name: found[name] for name in sorted(found) if found[name]}


def results(path):
    """What is saved for one file."""
    onto = reasoned(path)
    return {"facts": sorted(" ".join(fact) for fact in known_facts(onto)),
            "reasons": explanations(onto)}


def save_inferences():
    files = {name: {"sha256": fingerprint(OUT / name), **results(OUT / name)} for name in FILES}
    (OUT / INFERRED).write_text(json.dumps({
        "about": "Facts inferred by HermiT from each OWL file, and the reasons in words. "
                 "Written by scripts/build_ontology.py.",
        "reasoner": reasoner_name(), "files": files}, indent=2) + "\n")
    print(f"Saved the HermiT results in {INFERRED}")
