"""Run HermiT on the project's OWL files and collect the facts that it adds.

Needs owlready2 and Java. The course image has both. The results are saved, so the
Behavior Tree server and the static checks need neither.
"""

import json
from pathlib import Path
from zipfile import ZipFile

import owlready2
from owlready2 import World, sync_reasoner_hermit

from ontology_contract import INFERRED, INFERRED_CLASSES, OUT, PROBLEMS, fingerprint

TESTED_VERSIONS = ("0.46", "0.51")  # course image, pip install
FILES = ("kitchen_sorting.owl", *PROBLEMS)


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
    """Destinations and inferred classes that currently hold, in PDDL notation."""
    classes = {**INFERRED_CLASSES, "needs_emptying": "NeedsEmptying"}
    facts = {("valid_destination", obj.name, place.name)
             for obj in onto.MovableObject.instances() for place in obj.valid_destination}
    return facts | {(fact, thing.name) for fact, name in classes.items()
                    for thing in onto[name].instances()}


def infer(path, change=None):
    """The facts HermiT adds to one file. `change` edits the loaded copy first, for tests."""
    world = World()
    onto = world.get_ontology(Path(path).resolve().as_uri()).load()
    stated = known_facts(onto)
    if stated:
        raise ValueError(f"{Path(path).name}: stated although it should be inferred: {sorted(stated)}")
    if change:
        with onto:
            change(onto)
    sync_reasoner_hermit(world, infer_property_values=True, debug=0)
    return known_facts(onto)


def save_inferences():
    files = {name: {"sha256": fingerprint(OUT / name), "facts": sorted(" ".join(fact) for fact in infer(OUT / name))}
             for name in FILES}
    (OUT / INFERRED).write_text(json.dumps({
        "about": "Facts inferred by HermiT from each OWL file. Written by scripts/build_ontology.py.",
        "reasoner": reasoner_name(), "files": files}, indent=2) + "\n")
    print(f"Saved the HermiT results in {INFERRED}")
