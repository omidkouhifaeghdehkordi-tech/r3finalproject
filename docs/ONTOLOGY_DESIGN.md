# Kitchen sorting ontology design

## Purpose and files

The ontology states what the things in the kitchen **are**: their material, use, condition and position. A reasoner then finds where each object **belongs**. The robot uses that result as its sorting table and explains it in words. The ontology does not move Tiago and does not replace the PDDL planner.

| File in `ontologies/` | Contents |
| --- | --- |
| `kitchen_sorting.owl` | Classes, properties, rules and scene, without any task state |
| `problem_0N_initial.owl` | The same, plus the initial state of PDDL Problem N. Each file is complete and can be opened alone in Protégé |
| `more_objects.owl` | The same as `kitchen_sorting.owl`, plus a bottle, a mug, a broken glass and a pot, which are not in the main scene |
| `QUERIES.md` | Five questions in SPARQL |
| `inferred_facts.json` | What HermiT inferred from each file, and the reasons in words |

`scripts/build_ontology.py` writes all files from the PDDL problems and the Kautham scenes. The settings file of a problem says which scene belongs to it. The IRI prefix is `https://github.com/omidkouhifaeghdehkordi-tech/Robotics-3-final-work-/ontologies/`.

## From material to destination

Two steps lead to the destination. The first uses definitions, the second uses rules:

```text
RecyclingCandidate    ≡ SingleUseItem and (made_of some RecyclableMaterial)
GlassStorageCandidate ≡ ReusableItem  and IntactItem and (made_of some GlassMaterial)
DishStorageCandidate  ≡ ReusableItem  and IntactItem and (made_of some CeramicMaterial)
WasteCandidate        ≡ ReusableItem  and BrokenItem

RecyclingCandidate(?o),    RecyclingLocation(?l)    -> valid_destination(?o, ?l)
GlassStorageCandidate(?o), GlassStorageLocation(?l) -> valid_destination(?o, ?l)
DishStorageCandidate(?o),  DishStorageLocation(?l)  -> valid_destination(?o, ?l)
WasteCandidate(?o),        WasteLocation(?l)        -> valid_destination(?o, ?l)
```

| | Can | Glass |
| --- | --- | --- |
| Stated | `Can(cokecan_1)`, `made_of aluminium` | `DrinkingGlass(glass_1)`, `IntactItem(glass_1)`, `made_of ordinary_glass` |
| From the class list | a can is a single-use item, aluminium is a metal, metals are recyclable | a drinking glass is reusable, its material is glass |
| Inferred class | `RecyclingCandidate` | `GlassStorageCandidate` |
| Inferred destination | `recycling_area` | `glass_storage` |

**Why material alone is not enough:** glass is recyclable too. With the material as the only criterion, the drinking glass would be thrown away. The use decides: something reusable is kept. A drinking glass marked as single-use is therefore a contradiction, and HermiT reports it.

**Why the condition matters:** a broken drinking glass must not go into the cupboard with the others, and we do not put it into recycling either. So only intact things are stored, and broken reusable things go to the waste bin. A single-use item is recycled in any condition.

Two more classes are inferred:

```text
SinkLocation  ≡ Location and (in_front_of some Sink)
NeedsEmptying ≡ GlassStorageCandidate and ContainsLiquid
```

- `glass_storage` is stated to be in front of the sink, so it is a place where a glass can be emptied. This is the PDDL fact `sink_station`.
- `NeedsEmptying` builds on another inferred class. It holds for the full glass in Problem 2, and not for the empty glass in Problem 3. This matches the precondition of the PDDL action `empty_glass`.

These inferences combine three methods from the course: the class hierarchy, equivalent classes with property restrictions, and SWRL rules. Rules are used for the last step because a definition can only put an object into a class. It cannot link the object to whichever location has the matching role.

## What stands in the way

Problem 4 has a bottle in front of the glass. Only the position is stated, as `blocks(bottle_1, glass_1)`. One more definition gives the consequence:

```text
BlockedItem ≡ MovableObject and (inverse(blocks) some MovableObject)
```

HermiT finds `BlockedItem(glass_1)`: something stands in front of the glass. Nothing says this about the glass itself. The definition uses the property backwards, which the others do not.

`ReachableItem` is the PDDL fact `reachable`. It is disjoint with `BlockedItem`, so an object that is stated to be both is a contradiction, and HermiT reports it. The ontology does not infer `ReachableItem` for everything that is not blocked. It would need to know that nothing else stands there, and OWL does not assume that something is false only because it is not written.

In `problem_04_initial.owl` the bottle is an object of the scene like the can and the glass, with a model file, a pickup place and drives.

## Used or not

`problem_08_initial.owl` has more classes than the other files, because there the use decides too: `UsedItem` and `UnusedItem`, `UsedGlass`, `DishwasherCandidate`, `DishwasherSafeMaterial`, `DishwasherLocation`, `Dishwasher`, `OpenAppliance` and `ClosedAppliance`. The definitions are in [APPLIANCES.md](APPLIANCES.md#the-ontology). In this file `RecyclingCandidate` also needs a `UsedItem`, and `GlassStorageCandidate` an `UnusedItem`. So the same glass gets another destination if somebody drank from it. The files of Problems 1 to 7 did not change.

`problem_09_initial.owl` also has `Drink`, `ColdDrink`, `ServingCandidate`, `CounterPlace` and `ServingLocation`. HermiT finds that the drink is cold from its place in the fridge, see [APPLIANCES.md](APPLIANCES.md#what-the-ontology-knows-about-the-drink).

## Where things are

The PDDL says only at which place an object stands, for example `object_at(glass_1, glass_pickup_area)`. That this place is on the island, and the island in the kitchen, is clear to us but not to a planner. Three properties say it:

```text
on_counter: Location -> Counter               stated:  glass_pickup_area is on the island
part_of:    transitive                        stated:  the island is part of the kitchen
located_at: object_at o on_counter            -> located_at
            located_at o part_of              -> located_at
```

`located_at` is a **property chain** and never stated. HermiT follows the chain and finds `located_at(glass_1, island)` and `located_at(glass_1, kitchen)`. Because `part_of` is **transitive**, the sink is part of the kitchen, although the file says only that it is part of its counter.

## Fragile and heavy

```text
FragileItem  ≡ MovableObject and (made_of some BrittleMaterial)
LiftableItem ≡ MovableObject and (mass some float[<= 2.0])
TooHeavyItem ≡ MovableObject and (mass some float[> 2.0])
TooHeavyItem ⊑ not (inverse(holding) some Robot)
```

- **Fragile:** glass and ceramic are brittle materials. No object is stated to be fragile. HermiT also finds that every `GlassStorageCandidate` and every `DishStorageCandidate` is fragile, because their definitions ask for glass or ceramic.
- **Mass:** the number comes from the model file of each object. The bottle weighs 0.03 kg, the can and the glass 0.05 kg. Only the mug (0.35 kg, as the cup in the course tutorial), the broken glass and the pot (4 kg) have no model, so their mass is an assumption.
- **Limit:** one arm lifts 2 kg, the value of the course tutorial. Tiago cannot hold something too heavy, so `holding(tiago, pot_1)` is a contradiction.
- **Why no rule:** the tutorial compares mass and limit with a SWRL rule and `lessThanOrEqual`, which needs the reasoner Pellet. HermiT does not compute such built-ins. With the limit inside the definition, one reasoner does everything.
- An object of unknown mass is neither liftable nor too heavy.

**What the robot does with it.** The Behavior Trees are unchanged, but the server reads both results:

- It refuses to start if an object of the task is not known to be light enough.
- Tiago puts fragile objects down at half speed and says so: "I put the drinking glass down slowly, because it is fragile."

## Questions

[QUERIES.md](../ontologies/QUERIES.md) has five questions in SPARQL. `scripts/query_ontology.py` runs HermiT and answers them, and they give the same answers in Protégé. Each needs inferred facts, so without the reasoner all five find nothing:

| Question | Answer | Uses |
| --- | --- | --- |
| What is fragile and still stands on the island? | The glass | definition, chain |
| What in the kitchen can Tiago lift with one arm, and how heavy is it? | Bottle 0.03 kg, can 0.05 kg, glass 0.05 kg | both chains, limit |
| Where is each object, where does it belong, and how long is the drive? | Bottle 291 cm, can 229 cm, glass 28 cm | rules, distances |
| What stands in front of something else, and where can Tiago put it? | The bottle stands in front of the glass and goes to the recycling area | inverse property, rules |
| What is too heavy for one arm? | The pot, 4 kg | limit |

## The sponge

`CleaningTool` is a class beside `MovableObject`, so the sponge gets no destination and needs no reason. `HandEmptyRobot` now also means that no tool is held. `DirtyPlace` and `CleanPlace` are disjoint. These classes only repeat the PDDL facts of Problem 6. Nothing is inferred from them.

`InspectedGlass` and `InspectedPlace` say in the same way what Tiago has looked at. Problem 7 needs them. No file states them, because at the start Tiago has not looked at anything. The class list in the pictures of 30 December does not have these two yet.

`problem_07_initial.owl` describes what Tiago believes, not what is true. It shows a difference between PDDL and OWL: the PDDL file simply has no fact about dirt, and a planner takes a missing fact as false. For OWL a missing fact is unknown, which is what is meant here.

## More objects

`more_objects.owl` has four objects that are not in the main scene. Only their facts are written; HermiT finds the place:

| Object | Stated | Inferred class | Inferred destination |
| --- | --- | --- | --- |
| `bottle_1` | `Bottle` (single-use), `made_of pet_plastic` | `RecyclingCandidate` | `recycling_area` |
| `mug_1` | `Mug` (reusable), `IntactItem`, `made_of stoneware` | `DishStorageCandidate` | `cupboard` |
| `broken_glass_1` | `DrinkingGlass` (reusable), `BrokenItem`, `made_of ordinary_glass` | `WasteCandidate` | `waste_bin` |
| `pot_1` | `CookingPot` (reusable), `IntactItem`, `made_of cast_iron`, 4 kg | `TooHeavyItem` | none: no definition fits a metal pot |

`glass_1` and `broken_glass_1` have the same kind and the same material. Only the condition differs, and it leads to another place.

This goes beyond the PDDL, which has no condition, no material, no cupboard and no waste bin. Tiago moves only the bottle, in the messy kitchen.

## Reasons in words

`scripts/ontology_reasoning.py` turns each result into a sentence. It takes the definition of the inferred class and puts in the facts of the object:

```text
RecyclingCandidate ≡ SingleUseItem   and (made_of some RecyclableMaterial)
                     a single-use item    aluminium, which is a recyclable material
```

> The can belongs in the recycling area, because it is a single-use item, and it is made of aluminium, which is a recyclable material.

No sentence is written by hand. If a definition changes, the sentence changes with it, and a test checks this.

`scripts/ask_ontology.py` does the same for any object, with HermiT running live. It needs about a second in the course image:

```bash
python3 scripts/ask_ontology.py single-use plastic --name "plastic cup"
python3 scripts/ask_ontology.py reusable glass
```

The second one answers "I do not know", because it was not told whether the glass is broken. For a fragile object the answer ends with a warning and its reason.

## Classes, properties and individuals

```text
owl:Thing
├── Robot
│   └── HandEmptyRobot *
├── MovableObject
│   ├── SingleUseItem
│   │   ├── Can
│   │   └── Bottle
│   ├── ReusableItem
│   │   ├── DrinkingGlass
│   │   │   ├── EmptyGlass
│   │   │   └── InspectedGlass
│   │   ├── Mug
│   │   └── CookingPot
│   ├── IntactItem
│   ├── BrokenItem
│   ├── AwaitingClassification
│   ├── ContainsLiquid
│   ├── RecyclingCandidate *
│   ├── GlassStorageCandidate *
│   ├── DishStorageCandidate *
│   ├── WasteCandidate *
│   ├── NeedsEmptying *
│   ├── ReachableItem
│   ├── BlockedItem *
│   ├── FragileItem *
│   ├── LiftableItem *
│   └── TooHeavyItem *
├── Material
│   ├── RecyclableMaterial
│   │   ├── Metal
│   │   ├── Plastic
│   │   └── GlassMaterial
│   └── BrittleMaterial
│       ├── GlassMaterial
│       └── CeramicMaterial
├── Location
│   ├── PickupLocation
│   ├── RecyclingLocation
│   ├── GlassStorageLocation
│   ├── DishStorageLocation
│   ├── WasteLocation
│   ├── ToolPlace, ClearedPlace, DirtyPlace, CleanPlace, InspectedPlace
│   └── SinkLocation *
├── CleaningTool
│   └── Sponge
├── Drive
└── KitchenFixture
    ├── Counter
    ├── Appliance
    │   ├── Fridge
    │   ├── Oven
    │   └── Hob
    └── Sink

* defined by a condition
```

Disjoint: `SingleUseItem` and `ReusableItem`, `IntactItem` and `BrokenItem`, `Can` and `DrinkingGlass`, `EmptyGlass` and `ContainsLiquid`.

| Individuals | Class | Used by the planner |
| --- | --- | --- |
| `tiago` | `Robot` | yes |
| `cokecan_1`, `glass_1` | `Can`, `DrinkingGlass` | yes |
| `pickup_area`, `glass_pickup_area`, `recycling_area`, `glass_storage` | the matching location classes | yes |
| `drive_pickup_area_to_recycling_area` and 11 more, only in the problem files | `Drive` | yes, as costs |
| `aluminium`, `ordinary_glass` | `Metal`, `GlassMaterial` | no, only through the inferred destinations |
| `sink` | `Sink` | no, only through the inferred `sink_station` |
| `island`, `sink_counter` | `Counter` | no |
| `fridge`, `oven`, `hob` | `Fridge`, `Oven`, `Hob` | no |
| `kitchen`, `recycling_tray`, `glass_storage_tray` | `KitchenFixture` | no |
| `bottle_1` and `bottle_pickup_area`, in the files of the messy kitchen | `Bottle`, `PickupLocation` | yes, in Problems 4 to 7 |
| `sponge_1`, in the files of the messy kitchen, and `sponge_area`, in the files of Problems 6 and 7 | `Sponge`, `ToolPlace` | yes, in Problems 6 and 7 |
| `mug_1`, `broken_glass_1`, `pot_1`, `stoneware`, `cast_iron`, `cupboard`, `waste_bin`, only in `more_objects.owl` | see [More objects](#more-objects) | no |

The fridge, oven, hob, sink and counters are visible in the kitchen model but are not separate Kautham obstacles. The ontology states them as `part_of` the kitchen, and the sink as part of its counter. The kitchen, trays, objects and robot have a `modelPath` to their model file.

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
| `blocks`, `reachable`, only in the messy kitchen | `blocks`, `ReachableItem`. The opposite, `BlockedItem`, is inferred | stated |
| Type `tool`, `tool_at`, `holding_tool`, only in Problems 6 and 7 | `CleaningTool`, and properties with the same names | stated |
| `tool_place`, `place_empty`, `dirty`, `clean`, only in Problems 6 and 7 | `ToolPlace`, `ClearedPlace`, `DirtyPlace`, `CleanPlace` | stated |
| `contents_seen`, `place_seen`, only in Problem 7 | `InspectedGlass`, `InspectedPlace` | true only after Tiago has looked, so in no file |

`marksLocation` (tray to location), `made_of`, `mass`, `part_of`, `on_counter`, `located_at`, `in_front_of`, `IntactItem` and `BrokenItem` have no PDDL counterpart.

`scripts/validate_ontology.py` checks that stated and inferred facts together are exactly the initial state of each PDDL problem:

| Problem | Initial facts | Stated in OWL | Inferred |
| --- | ---: | ---: | ---: |
| 1 | 21 | 18 | 3 |
| 2 | 26 | 21 | 5 |
| 3 | 26 | 21 | 5 |

It also compares the 12 distances of each problem. An OWL property joins two things, but a distance belongs to a start, an end and a number. So every drive is an individual, for example `drive_glass_storage_to_pickup_area`. The reasoner does not add up costs: choosing the shortest drive is the planner's work. `(total-cost)` is left out, because it is a counter of the planner and not knowledge about the kitchen.

Problem 1 does not mention the glass. The ontology still knows its destination, because the glass stands in the scene. The check compares only the objects that the problem uses.

## Use by the robot

The Behavior Tree server reads the destinations from `inferred_facts.json`. Nobody writes a sorting table by hand. When Tiago assigns an object to its place, it says the reason: `TIAGO SAYS: ...` in the terminal, and as text above the robot in RViz. The file keeps a fingerprint of each OWL file, so if an OWL file changes without new reasoning, the server stops before anything moves.

HermiT runs when the files are built, not while the robot moves: the material of an object does not change during the task. What does change, such as positions, is checked in the Kautham scene.

## Requests in words

With `--request "put away everything fragile"` the words become a class expression, here `MovableObject and FragileItem`. HermiT finds its members before the plan is made. So the classes above, such as `FragileItem`, `BlockedItem` or `ColdDrink`, and the relations `made_of` and `located_at` are the vocabulary in which a person can talk to Tiago. See [REQUESTS.md](REQUESTS.md).

## Limits

- **Open world:** a missing fact in OWL is unknown, not false. A can of unknown material gets no destination, but this does not prove that it must not be recycled. PDDL treats a missing fact as false.
- The files describe initial states. They do not follow the task step by step.
- Material, use and condition are stated by us. No camera recognises them. The masses are those of the model files, and the limit of 2 kg is the number of the course tutorial, not a measurement.
- `located_at` describes the start. Only requests such as "everything on the island" use it.
- The reasons cover the classes that decide a destination. `NeedsEmptying` and `SinkLocation` are inferred, but Tiago does not explain them.
