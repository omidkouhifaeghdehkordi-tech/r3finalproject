# Kitchen sorting ontology design

## Purpose and files

The ontology states what the things in the kitchen **are**: their material, their use and their position. A reasoner then finds where each object **belongs**. The robot uses that result as its sorting table. The ontology does not move Tiago and does not replace the PDDL planner.

| File in `ontologies/` | Contents |
| --- | --- |
| `kitchen_sorting.owl` | Classes, properties, rules and scene, without any task state |
| `problem_01_initial.owl`, `problem_02_initial.owl`, `problem_03_initial.owl` | The same, plus the initial state of one PDDL problem. Each file is complete and can be opened alone in Protégé |
| `inferred_facts.json` | What HermiT inferred from each file |

`scripts/build_ontology.py` writes all five files from the PDDL problems and the Kautham scene. The IRI prefix is `https://github.com/omidkouhifaeghdehkordi-tech/Robotics-3-final-work-/ontologies/`.

## From material to destination

Two steps lead to the destination. The first uses definitions, the second uses rules:

```text
RecyclingCandidate    ≡ SingleUseItem and (made_of some RecyclableMaterial)
GlassStorageCandidate ≡ ReusableItem  and (made_of some GlassMaterial)

RecyclingCandidate(?o),    RecyclingLocation(?l)    -> valid_destination(?o, ?l)
GlassStorageCandidate(?o), GlassStorageLocation(?l) -> valid_destination(?o, ?l)
```

| | Can | Glass |
| --- | --- | --- |
| Stated | `Can(cokecan_1)`, `made_of aluminium` | `DrinkingGlass(glass_1)`, `made_of ordinary_glass` |
| From the class list | a can is a single-use item, aluminium is a metal, metals are recyclable | a drinking glass is reusable, its material is glass |
| Inferred class | `RecyclingCandidate` | `GlassStorageCandidate` |
| Inferred destination | `recycling_area` | `glass_storage` |

**Why material alone is not enough:** glass is recyclable too. With the material as the only criterion, the drinking glass would be thrown away. The use decides: something reusable is kept. A drinking glass marked as single-use is therefore a contradiction, and HermiT reports it.

Two more classes are inferred:

```text
SinkLocation  ≡ Location and (in_front_of some Sink)
NeedsEmptying ≡ GlassStorageCandidate and ContainsLiquid
```

- `glass_storage` is stated to be in front of the sink, so it is a place where a glass can be emptied. This is the PDDL fact `sink_station`.
- `NeedsEmptying` builds on another inferred class. It holds for the full glass in Problem 2, and not for the empty glass in Problem 3. This matches the precondition of the PDDL action `empty_glass`.

These inferences combine three methods from the course: the class hierarchy, equivalent classes with property restrictions, and SWRL rules. Rules are used for the last step because a definition can only put an object into a class. It cannot link the object to whichever location has the matching role.

## Classes, properties and individuals

```text
owl:Thing
├── Robot
│   └── HandEmptyRobot *
├── MovableObject
│   ├── SingleUseItem
│   │   └── Can
│   ├── ReusableItem
│   │   └── DrinkingGlass
│   │       └── EmptyGlass
│   ├── AwaitingClassification
│   ├── ContainsLiquid
│   ├── RecyclingCandidate *
│   ├── GlassStorageCandidate *
│   └── NeedsEmptying *
├── Material
│   └── RecyclableMaterial
│       ├── Metal
│       └── GlassMaterial
├── Location
│   ├── PickupLocation
│   ├── RecyclingLocation
│   ├── GlassStorageLocation
│   └── SinkLocation *
├── Drive
└── KitchenFixture
    ├── Appliance
    │   ├── Fridge
    │   ├── Oven
    │   └── Hob
    └── Sink

* defined by a condition
```

Disjoint: `SingleUseItem` and `ReusableItem`, `Can` and `DrinkingGlass`, `EmptyGlass` and `ContainsLiquid`.

| Individuals | Class | Used by the planner |
| --- | --- | --- |
| `tiago` | `Robot` | yes |
| `cokecan_1`, `glass_1` | `Can`, `DrinkingGlass` | yes |
| `pickup_area`, `glass_pickup_area`, `recycling_area`, `glass_storage` | the matching location classes | yes |
| `drive_pickup_area_to_recycling_area` and 11 more, only in the problem files | `Drive` | yes, as costs |
| `aluminium`, `ordinary_glass` | `Metal`, `GlassMaterial` | no, only through the inferred destinations |
| `sink` | `Sink` | no, only through the inferred `sink_station` |
| `fridge`, `oven`, `hob` | `Fridge`, `Oven`, `Hob` | no |
| `kitchen`, `recycling_tray`, `glass_storage_tray` | `KitchenFixture` | no |

The fridge, oven, hob and sink are visible in the kitchen model but are not separate Kautham obstacles. The ontology states them as `part_of` the kitchen. The kitchen, trays, objects and robot have a `modelPath` to their model file.

`AllDifferent` states that different names mean different things, because OWL does not assume it.

## PDDL and OWL

| PDDL | OWL | In the files |
| --- | --- | --- |
| Types `robot`, `movable_object`, `location` | `Robot`, `MovableObject`, `Location` | stated through subclasses |
| `robot_at`, `object_at`, `holding`, `assigned_destination`, `sorted_at` | Object properties with the same names, at most one value each | stated |
| `connected(from,to)` | `connected`; the way back is a separate fact, as in the PDDL | stated |
| `(= (distance from to) cm)` | an individual of the class `Drive` with `drive_from`, `drive_to` and the number `distance` | stated |
| `hand_empty` | `HandEmptyRobot` ≡ `Robot` and not (`holding` some `MovableObject`) | stated. Holding something as well is a contradiction |
| `awaiting_classification`, `contains_liquid`, `is_empty` | `AwaitingClassification`, `ContainsLiquid`, `EmptyGlass` | stated |
| `recycling_station`, `glass_storage_station` | `RecyclingLocation`, `GlassStorageLocation` | stated |
| `sink_station` | `SinkLocation` | **inferred** |
| `recycling_candidate`, `glass_storage_candidate` | `RecyclingCandidate`, `GlassStorageCandidate` | **inferred** |
| `valid_destination` | `valid_destination` | **inferred** |

`marksLocation` (tray to location), `made_of`, `part_of` and `in_front_of` have no PDDL counterpart.

`scripts/validate_ontology.py` checks that stated and inferred facts together are exactly the initial state of each PDDL problem:

| Problem | Initial facts | Stated in OWL | Inferred |
| --- | ---: | ---: | ---: |
| 1 | 21 | 18 | 3 |
| 2 | 26 | 21 | 5 |
| 3 | 26 | 21 | 5 |

It also compares the 12 distances of each problem. An OWL property joins two things, but a distance belongs to a start, an end and a number. So every drive is an individual, for example `drive_glass_storage_to_pickup_area`. The reasoner does not add up costs: choosing the shortest drive is the planner's work. `(total-cost)` is left out, because it is a counter of the planner and not knowledge about the kitchen.

Problem 1 does not mention the glass. The ontology still knows its destination, because the glass stands in the scene. The check compares only the objects that the problem uses.

## Use by the robot

The Behavior Tree server reads the destinations from `inferred_facts.json`. Nobody writes a sorting table by hand. The file keeps a fingerprint of each OWL file, so if an OWL file changes without new reasoning, the server stops before anything moves.

HermiT runs when the files are built, not while the robot moves: the material of an object does not change during the task. What does change, such as positions, is checked in the Kautham scene.

## Limits

- **Open world:** a missing fact in OWL is unknown, not false. A can of unknown material gets no destination, but this does not prove that it must not be recycled. PDDL treats a missing fact as false.
- The files describe initial states. They do not follow the task step by step.
- Material and use are stated by us. No camera recognises them.
