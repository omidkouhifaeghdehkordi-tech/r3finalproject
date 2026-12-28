# Kitchen sorting ontology design

## Purpose and files

The OWL 2 ontology records the task symbols and identifiable Kautham scene entities. It supports reasoning about where an object is **permitted** to be sorted. It does not execute Tiago or replace the PDDL planner.

The project-specific IRI prefix is `https://github.com/omidkouhifaeghdehkordi-tech/Robotics-3-final-work-/ontologies/`. Each committed `.owl` file has its own ontology IRI with that prefix and filename. `ontologies/kitchen_sorting.owl` contains shared classes, properties and scene individuals without PDDL state facts. `problem_01_initial.owl`, `problem_02_initial.owl` and `problem_03_initial.owl` are complete standalone snapshots, each with the same schema and the initial PDDL facts and candidate entailments for that problem. Repeating the small schema avoids fragile file/online imports in Protégé. `scripts/build_ontology.py` derives the snapshots from the current PDDL files; `scripts/validate_ontology.py` compares their RDF/XML assertions and candidate mapping back against PDDL.

## Classes, properties and individuals

```text
owl:Thing
├── Robot
│   └── HandEmptyRobot
├── MovableObject
│   ├── AwaitingClassification
│   ├── Can
│   ├── ContainsLiquid
│   ├── DrinkingGlass
│   │   └── EmptyGlass
│   ├── RecyclingCandidate
│   ├── GlassStorageCandidate
│   └── NeedsEmptying
├── Location
│   ├── PickupLocation
│   ├── RecyclingLocation
│   ├── GlassStorageLocation
│   └── SinkLocation
└── KitchenFixture
```

`Can` and `DrinkingGlass` are disjoint, and so are `EmptyGlass` and `ContainsLiquid`. The direct individual types are `Robot(tiago)`, `Can(cokecan_1)`, `DrinkingGlass(glass_1)`, `KitchenFixture(kitchen)`, `KitchenFixture(recycling_tray)`, `KitchenFixture(glass_storage_tray)`, `PickupLocation(pickup_area)`, `PickupLocation(glass_pickup_area)`, `RecyclingLocation(recycling_area)`, and `GlassStorageLocation(glass_storage)`. The `kitchen` individual points to the **one composite** `kitchen.urdf`/`kitchen_simple.dae` obstacle in the active custom scene. The two tray individuals point to the added URDF obstacles. The scene does not identify separate sink, countertop or cabinet objects, so none is invented. The commented-out `kitchenfloor` and removed second can/glass are not active scene individuals.

Object properties mirror the binary PDDL predicates. In addition, `marksLocation` links each physical tray fixture to its existing symbolic destination. `robot_at`, `object_at`, `holding`, `assigned_destination` and `sorted_at` are functional, reflecting the project's single-location/one-held-object state invariants. `connected` is **directed**, with no symmetry axiom. The data property `modelPath` stores paths relative to the project root for the kitchen, can, glass and two trays; it is not a PDDL predicate. An `AllDifferent` axiom records PDDL's distinct object names because OWL otherwise has no unique-name assumption.

| PDDL declaration | OWL representation | Direction / scope |
| --- | --- | --- |
| `robot` | `Robot` | `tiago` is an instance. |
| `movable_object` | `MovableObject`; `Can` and `DrinkingGlass` subclasses | Both simulated objects are movable objects. |
| `location` | `Location`; three role subclasses | Same IDs as the PDDL files. |
| `robot_at(robot,location)` | `robot_at` object property | Robot → location; initial-state snapshot only. |
| `object_at(movable_object,location)` | `object_at` object property | Object → location; absent while held. |
| `hand_empty(robot)` | `HandEmptyRobot(robot)` class assertion | Asserted exactly when PDDL says so. `HandEmptyRobot ≡ Robot ⊓ ¬(holding some MovableObject)` makes it inconsistent to assert both empty hand and a held object. Absence alone never proves an empty hand. |
| `holding(robot,movable_object)` | `holding` object property | Robot → object; none of the three initial states contains this fact. |
| `connected(from,to)` | `connected` object property | From → to; each reverse edge appears only where PDDL asserts it. |
| `valid_destination(movable_object,location)` | `valid_destination` object property | Object → allowed location, not a current object pose. |
| `awaiting_classification` | `AwaitingClassification` | Asserted for each pending object. |
| `recycling_station`, `glass_storage_station` | `RecyclingLocation`, `GlassStorageLocation` | Static station roles. |
| `recycling_candidate`, `glass_storage_candidate` | Inferred `RecyclingCandidate`, `GlassStorageCandidate` | Materialized as static PDDL facts and checked against the snapshots. |
| `contains_liquid`, `is_empty` | `ContainsLiquid`, `EmptyGlass` | Asserted from the initial state. Disjoint, so a glass cannot be both. |
| `sink_station` | `SinkLocation` | Static role of `glass_storage`, in addition to `GlassStorageLocation`. |
| `assigned_destination`, `sorted_at` | Functional object properties | Active assignment and completed sorting destination. |

Problem 1 has 11 initial facts and a pending can. Problem 2 has 17, with both objects pending at separate pickup stations. Problem 3 has 16, with a pending can and `sorted_at(glass_1,glass_storage)` already present. The alternative initial state is symbolic. The BT uses a checked semantic route table and PDDL permissions. HermiT runs offline for validation.

## Reasoning and semantic limits

The two sorting classifications and the emptying need are equivalent-class axioms:

```text
RecyclingCandidate ≡ MovableObject and (valid_destination some RecyclingLocation)
GlassStorageCandidate ≡ MovableObject and (valid_destination some GlassStorageLocation)
NeedsEmptying ≡ GlassStorageCandidate and ContainsLiquid
```

`NeedsEmptying` builds on an inferred class, so HermiT needs two steps: first `GlassStorageCandidate(glass_1)` from the destination, then `NeedsEmptying(glass_1)`. It holds in Problem 2 and not in Problem 3, where the glass is already empty. It matches the PDDL condition for `empty_glass`.

OWL reasoning infers candidate types from allowed-destination edges and location roles without directly asserting those types. A permission does **not** imply that the object is currently at the destination. PDDL uses a closed-world planning state and action add/delete effects. OWL uses open-world, monotonic reasoning: an omitted fact does not mean its negation, and the four OWL files do not encode a temporal action history. Their initial-state facts remain isolated. In particular, failure to infer `GlassStorageCandidate(glass_1)` in Problem 1 is not a proof that glass storage is forbidden there; Problem 1 simply does not state a glass permission.
