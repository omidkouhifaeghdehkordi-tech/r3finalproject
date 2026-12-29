# Ontology reasoning tests and Protégé evidence

## Real programmatic reasoning — 2026-11-26

`scripts/validate_ontology.py --reason --negative-test` ran **HermiT 1.3.8.1099** bundled with temporary, locally installed Owlready2 **0.51** on **OpenJDK 21.0.13.1**. It classified each complete RDF/XML file; all four were consistent. This was actual OWL 2 reasoning, not a Python rule or RDF query. The script checks that no candidate type is directly asserted before reasoning and checks the complete set of inferred candidate types afterward. Raw output is in `docs/evidence/ontology/milestone7_reasoning_20261126.txt`.

| File | Input assertions and axiom | Newly inferred type | Actual result |
| --- | --- | --- | --- |
| `problem_01_initial.owl` | `Can(cokecan_1)`, `valid_destination(cokecan_1,recycling_area)`, `RecyclingLocation(recycling_area)`; `RecyclingCandidate ≡ MovableObject ⊓ ∃valid_destination.RecyclingLocation` | `RecyclingCandidate(cokecan_1)` | HermiT PASS; consistent. |
| `problem_02_initial.owl` | Same can facts plus `DrinkingGlass(glass_1)`, `valid_destination(glass_1,glass_storage)`, `GlassStorageLocation(glass_storage)`; corresponding glass-storage equivalent class | Both can and glass candidate types | HermiT PASS; consistent. |
| `problem_03_initial.owl` | Same static permissions but different robot/glass initial locations | Both candidate types | HermiT PASS; consistent. |
| `kitchen_sorting.owl` | Schema and scene individuals, without destination permissions | No candidate type | HermiT PASS; consistent. |

Two extra consistency tests loaded **temporary copies** of Problem 2. HermiT reported a copy inconsistent when `DrinkingGlass(cokecan_1)` was asserted alongside `Can(cokecan_1)`; it also reported a different copy inconsistent when `holding(tiago,cokecan_1)` was added while `HandEmptyRobot(tiago)` remained asserted. The committed ontology files were not changed. These tests show that contradictory typing and gripper-state assertions are detectable. They are not additional sorting results.

These inferences are useful because the permitted destination from PDDL, together with the destination's role, classifies the item without hardcoding the class membership. They do **not** select a motion path or prove that an item has already been sorted. No SWRL rule was needed; no SWRL engine was run.

## Reproduce command-line validation

From the project root:

```bash
python3 scripts/validate_ontology.py
python3 -m unittest discover -s tests -q

# Temporary local install; no system packages or repository dependency vendored.
python3 -m pip install --disable-pip-version-check --no-deps \
  --target /tmp/rob3_m7_owlready2 owlready2==0.51
PYTHONPATH=/tmp/rob3_m7_owlready2 python3 scripts/validate_ontology.py --reason --negative-test
```

The first command uses only the Python standard library and checks RDF/XML parsing, IRI/schema, PDDL types and every exact initial fact, model references, equivalent-class axioms, and snapshot separation. The last command invokes Java HermiT for classification and consistency. To regenerate the OWL files after a reviewed PDDL/scene change, run `PYTHONPATH=/tmp/rob3_m7_owlready2 python3 scripts/build_ontology.py`, then rerun both checks. No package installation is needed merely to open the committed `.owl` files in Protégé.

## Protégé Desktop demonstration

**Update, 2026-12-29:** Protégé from the course image was used with HermiT on the target laptop.

| Snapshot | `glass_1` in Protégé | Picture |
| --- | --- | --- |
| Problem 2, glass with liquid | Asserted `ContainsLiquid`, inferred `NeedsEmptying` | [types](evidence/ontology/protege_problem02_glass_20261229.png), [explanation](evidence/ontology/protege_problem02_explanation_20261229.png) |
| Problem 3, empty glass | Asserted `EmptyGlass`, inferred `GlassStorageCandidate`, no `NeedsEmptying` | [types](evidence/ontology/protege_problem03_glass_20261229.png) |

In Problem 2 Protégé shows only the most specific inferred type. `GlassStorageCandidate` also holds there, because it is part of the definition of `NeedsEmptying`. The class hierarchy and the inferred type of the can have not been captured yet.

During the original milestone Protégé Desktop was not installed or opened. The [official Protégé getting-started guide](https://protegeproject.github.io/protege/getting-started/) describes the Entities views, HermiT selection, `Ctrl+R` classification, and asserted/inferred hierarchy switch. On a computer with Protégé Desktop and HermiT:

1. In **File → Open…**, select `ontologies/problem_02_initial.owl` from this project. It is standalone; do not open the schema file as a separate import.
2. In **Entities → Classes**, inspect the **asserted** hierarchy. Select `RecyclingCandidate` and `GlassStorageCandidate`; capture the equivalent-class descriptions on the right.
3. In **Entities → Object properties**, inspect `valid_destination`, `connected`, `robot_at`, `object_at`, `holding`, and `marksLocation`. In **Individuals**, inspect `cokecan_1`, `glass_1`, `recycling_area`, `glass_storage`, `kitchen`, `recycling_tray`, and `glass_storage_tray` and their asserted facts.
4. In **Reasoner → HermiT**, select HermiT, then choose **Reasoner → Start reasoner** or press **Ctrl+R**. Wait for classification to finish. Check that Protégé reports a consistent ontology.
5. In the Classes view, switch the hierarchy selector from **Asserted** to **Inferred**. In the Individuals view, select `cokecan_1` and `glass_1`; inspect their **inferred types**. Confirm `RecyclingCandidate` on the can and `NeedsEmptying` on the glass (`GlassStorageCandidate` in Problem 3). The inferred entries are distinct from their asserted direct types (`Can`, `DrinkingGlass`).
6. Repeat with `problem_01_initial.owl` to show that can classification survives a different PDDL problem; repeat with `problem_03_initial.owl` to show changed initial location facts. Do not save inferred types back as asserted types in the committed source.

Save genuine screenshots under `ontologies/evidence/` or `docs/evidence/ontology/` with descriptive names. Required capture checklist: asserted class hierarchy; object property and individual assertions; equivalent-class definition; inferred can and glass types after HermiT; consistency status. An optional screenshot may show Problem 3's changed robot/glass start. Record the actual Protégé and HermiT versions shown on the GUI host. The pictures listed above cover the glass; the remaining items are pending, and complete professor rubric compliance cannot yet be claimed.
