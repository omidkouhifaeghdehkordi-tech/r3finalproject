# Ontology reasoning tests and Protégé evidence

## Questions and answers — 2027-01-02

New are the property chain `located_at`, the transitive `part_of`, the classes `FragileItem`, `LiftableItem` and `TooHeavyItem`, and five questions. See [the design](ONTOLOGY_DESIGN.md#where-things-are). The pictures are from Protégé 5 with HermiT 1.4.3.456, from the course image.

**The chain.** The file states where the glass stands. HermiT adds the two lines `located_at`. Below is the explanation by Protégé why the glass is in the kitchen: two chains and three stated facts.

![The glass is in the kitchen, and why](evidence/ontology/protege_glass_located_at_20270102.png)

The property with its two chains, and the list of all object properties:

![The property located_at with two chains](evidence/ontology/protege_located_at_chain_20270102.png)

**The five questions** of [QUERIES.md](../ontologies/QUERIES.md) in the view Snap SPARQL Query, with HermiT running:

![Five queries and their answers in Protégé](evidence/ontology/protege_queries_20270102.png)

**The class list.** On the left in two parts as written, on the right as HermiT sees it. There `GlassStorageCandidate` and `DishStorageCandidate` are also under `FragileItem`, which nobody wrote:

![Class list, asserted and inferred](evidence/ontology/protege_classes_20270102.png)

| Test | Result |
| --- | --- |
| Reasoning on all nine files | Consistent. The destinations did not change |
| Comparison with the PDDL | As before for all seven problems |
| Position of every object, compared with the PDDL | Each one is on the right counter and in the kitchen |
| Fragile objects in `more_objects.owl` | The glass, the broken glass and the mug |
| Too heavy | Only the pot |
| Tiago holds the pot | Contradiction found |
| The two cases with an unknown fact and the eight earlier contradictions | As before |
| The five questions with `scripts/query_ontology.py` and in Protégé | The same answers |
| The five questions without the reasoner | No answer to any of them |

Output: [questions_reasoning_20270102.txt](evidence/ontology/questions_reasoning_20270102.txt), from the course image with Owlready2 0.46. Version 0.51 gives the same results.

To ask the questions in the course container:

```bash
python3 scripts/query_ontology.py
```

To ask them in Protégé, the plugin Snap SPARQL Query is needed, as in the course tutorial. The image does not have it:

1. **File > Check for plugins…**, select **Snap SPARQL Query**, install it, and start Protégé again. A new container needs this again.
2. Open `ontologies/problem_06_initial.owl` and start HermiT with **Ctrl+R**.
3. **Window > Create new tab…**, then **Window > Views > Query views > Snap SPARQL Query**, and click into the empty tab.
4. Paste a query and press **Execute**. Question 5 needs `ontologies/more_objects.owl`.

## What Tiago does not know yet — 2026-12-31

New are `problem_07_initial.owl` and the classes `InspectedGlass` and `InspectedPlace`. See [the design](ONTOLOGY_DESIGN.md#the-sponge). HermiT 1.3.8.1099 with Owlready2 0.46 in the course image:

| Test | Result |
| --- | --- |
| Problem 7: Tiago believes that the glass is empty and can be reached | No `NeedsEmptying` and no `BlockedItem`. The destinations are the same as in the other files |
| Reasoning on all nine files | Consistent. The destinations did not change |
| Comparison with the PDDL | Stated and inferred facts together are exactly the initial facts of all seven problems, and the distances match |
| The two cases with an unknown fact and the eight contradictions | As before |

One text changed. The reasons called the glass "the empty glass" if the file said that it is empty. Tiago then repeated this after it had found the glass full. Now the reasons name only the kind of an object, "the drinking glass", and never a state.

Output: [finding_out_reasoning_20261231.txt](evidence/ontology/finding_out_reasoning_20261231.txt). Version 0.51 of Owlready2 gives the same results.

## What stands in the way — 2026-12-30

New are the messy kitchen in `problem_04_initial.owl`, the property `blocks`, and the classes `ReachableItem` and `BlockedItem`. See [the design](ONTOLOGY_DESIGN.md#what-stands-in-the-way). HermiT 1.3.8.1099 with Owlready2 0.46 in the course image:

| Test | Result |
| --- | --- |
| Problem 4: the file states only that the bottle blocks the glass | HermiT finds that the glass is a `BlockedItem`, and that the bottle belongs in the recycling area |
| Reasoning on all six files | Consistent. The results of the older files did not change |
| Comparison with the PDDL | Stated and inferred facts together are exactly the initial facts of all four problems, and the distances match |
| A glass that is blocked and reachable | Contradiction found |
| The two cases with an unknown fact and the five earlier contradictions | As before |

Output: [messy_kitchen_reasoning_20261230.txt](evidence/ontology/messy_kitchen_reasoning_20261230.txt). Version 0.51 of Owlready2 gives the same results.

## More objects and reasons — 2026-12-30

New are the condition of an object (intact or broken), two more destinations, the file `more_objects.owl`, and a sentence that explains each destination. See [the design](ONTOLOGY_DESIGN.md#more-objects). HermiT 1.3.8.1099 with Owlready2 0.46 in the course image:

| Object | Stated facts | What HermiT finds, in words |
| --- | --- | --- |
| `bottle_1` | single-use, PET plastic | The bottle belongs in the recycling area, because it is a single-use item, and it is made of pet plastic, which is a recyclable material. |
| `mug_1` | reusable, intact, stoneware | The mug belongs in the cupboard, because it is a reusable item, it is an intact item, and it is made of stoneware, which is a ceramic material. |
| `broken_glass_1` | reusable, broken, glass | The drinking glass belongs in the waste bin, because it is a reusable item, and it is a broken item. |

| Test | Result |
| --- | --- |
| Reasoning on all five files | Consistent. The destinations of the can and the glass did not change |
| Comparison with the PDDL | Stated and inferred facts together are still exactly the initial facts of each problem |
| Glass whose condition is unknown | No destination: it may be broken |
| Glass that is intact and broken | Contradiction found |
| Can of unknown material, and the four earlier contradictions | As before |
| Definition changed in a test copy | The sentence changes with it |
| Objects that no file contains, with `scripts/ask_ontology.py` | Right place for four examples; "I do not know" when a fact is missing |

Output: [more_objects_reasoning_20261230.txt](evidence/ontology/more_objects_reasoning_20261230.txt). Version 0.51 of Owlready2 gives the same results. The Protégé pictures below were taken before this change, so the new classes are missing in them.

Tiago says the sentence when it assigns an object to its place, here in Problem 2:

![Tiago explains where the glass and the can belong](evidence/behavior_trees/problem_02/rviz_tiago_explains.png)

## The messy kitchen in Protégé — 2026-12-30

`problem_06_initial.owl` in Protégé 5 with HermiT 1.4.3.456, from the course image. This file has the blocked glass and the sponge. Lines on yellow were inferred.

![The glass before and after reasoning](evidence/ontology/protege_messy_glass_before_after_20261230.png)

| Individual | Stated | Inferred |
| --- | --- | --- |
| Glass ([before](evidence/ontology/protege_messy_glass_before_reasoning_20261230.png), [after](evidence/ontology/protege_messy_glass_after_reasoning_20261230.png)) | A drinking glass, intact, with liquid, made of glass | `BlockedItem`, `NeedsEmptying`, `valid_destination glass_storage` |
| Bottle ([after](evidence/ontology/protege_messy_bottle_after_reasoning_20261230.png)) | A bottle, reachable, made of PET plastic, `blocks glass_1` | `RecyclingCandidate`, `valid_destination recycling_area` |
| Sponge and place of the can ([after](evidence/ontology/protege_messy_sponge_and_dirty_place_20261230.png)) | `Sponge`, `DirtyPlace` | Nothing, as intended: a tool has no destination |

Why the glass is blocked. Protégé finds many explanations, because several facts show that glass and bottle are movable objects. This is the first one:

![Explanation of the blocked glass](evidence/ontology/protege_messy_glass_blocked_explanation_20261230.png)

The present class list, in two columns. Classes with three lines in the circle have a definition, so HermiT can find their members:

![Class list with the classes of the messy kitchen](evidence/ontology/protege_messy_classes_20261230.png)

## Destination from material and use — 2026-12-29

HermiT finds the destination of each object from its material and its use. The files no longer state it. See [the design](ONTOLOGY_DESIGN.md) for the definitions and rules.

### Before and after reasoning

`problem_02_initial.owl` in Protégé 5 with HermiT 1.4.3.456, from the course image. Bold lines are stated in the file. Lines on yellow were inferred.

| | Before | After |
| --- | --- | --- |
| Can | [picture](evidence/ontology/protege_can_before_reasoning_20261229.png) | [picture](evidence/ontology/protege_can_after_reasoning_20261229.png): `RecyclingCandidate`, `valid_destination recycling_area` |
| Glass | [picture](evidence/ontology/protege_glass_before_reasoning_20261229.png) | [picture](evidence/ontology/protege_glass_after_reasoning_20261229.png): `NeedsEmptying`, `valid_destination glass_storage` |
| Glass storage place | `GlassStorageLocation`, `in_front_of sink` | [picture](evidence/ontology/protege_glass_storage_after_reasoning_20261229.png): `SinkLocation` |

The class list, with the definition of `RecyclingCandidate` on the right. The pictures are from 29 December. The class `Drive` for the driving distances came a day later and does not change any inference:

![Class list in Protégé](evidence/ontology/protege_classes_20261229.png)

The can after reasoning:

![The can after reasoning](evidence/ontology/protege_can_after_reasoning_20261229.png)

Why the can goes to the recycling area, as explained by Protégé:

![Explanation of the destination of the can](evidence/ontology/protege_can_explanation_20261229.png)

Protégé lists only the most specific class. `GlassStorageCandidate` also holds for the glass in Problem 2, because `NeedsEmptying` includes it.

### Tests from the command line

| Test | Result |
| --- | --- |
| Reasoning on all four files | Consistent. The destinations of can and glass, both candidate classes and the sink station are inferred in all four, and `NeedsEmptying` only in Problem 2 |
| Comparison with the PDDL | Stated and inferred facts together are exactly the 11, 17 and 16 initial facts |
| Can of unknown material | No destination. The glass keeps its own |
| Glass marked as single-use | Contradiction found |
| `Can` that is also a `DrinkingGlass`, empty hand that holds something, empty glass with liquid | Contradiction found in each |
| Second method: deny each possible destination and look for a contradiction | Only the two correct destinations cannot be denied, in all four files |

Output: [materials_reasoning_20261229.txt](evidence/ontology/materials_reasoning_20261229.txt). It was run in the course image with Owlready2 0.46. Version 0.51 gives the same results.

To repeat it inside the course container:

```bash
python3 scripts/validate_ontology.py --reason --negative-test
```

**A mistake on the way.** At first no destination appeared in the three problem files, neither here nor in Protégé, although the shared file was correct. All files had been built in one Owlready2 world. Only the first one then declared `?o` and `?l` as variables, so in the others the rules were about two unknown individuals named `o` and `l`. Each file now has its own world, and a check rejects rules with undeclared variables.

## Earlier versions

The sections below are kept as a record. They describe files that stated `valid_destination` and inferred only the candidate classes from it.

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

**Update, 2026-12-30:** the pictures that were pending here exist now. See the first sections of this page.
