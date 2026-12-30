# Autonomous kitchen sorting: project report

**Costin Boiciuc and Omid Kouhifaeghdehkordi** · Robotics III, UPC · Working version of 30 December 2026

This is the short text about the whole project, for our own reference. It follows the six parts that the [course page](https://teaching.ioc.upc.edu/muar/robotics-iii/tutorials/course-index/final_work/index.html) asks for. Each part links to the document with the details.

**In short.** Tiago tidies a kitchen counter. It brings a can to the recycling tray, empties a glass over the sink, and puts it into the storage tray. An ontology finds where each object belongs, a PDDL planner decides the order, Kautham plans the motions, and Behavior Trees run everything and react when something goes wrong. The three problems run from start to end in one Kautham scene.

| Part | Tool |
| --- | --- |
| Where does an object belong? | OWL ontology, HermiT reasoner |
| Which steps, in which order? | PDDL, Fast Downward |
| How does the robot move? | Kautham 5.3.0 with OMPL |
| Who runs it and reacts? | BehaviorTree.CPP 4.11, ROS 2 Jazzy |

## 1. Scenario

The scene is the Tiago kitchen of the course examples. We removed the second can and the second glass and added two trays.

| Thing | Where | Role |
| --- | --- | --- |
| Tiago | Drives between four stations | Mobile base, lifting torso, arm with 7 joints, gripper |
| Can | On the counter | Belongs into the orange recycling tray, on the corner of the counter |
| Glass | On the counter, may hold liquid | Belongs into the blue storage tray, beside the sink |
| Sink | Next to the blue tray | The place to empty a glass |

The four stations are the places where Tiago stands: can pickup, glass pickup, recycling, and glass storage. From glass storage Tiago reaches both the sink and the blue tray.

One file holds the whole scene, `scenarios/kitchen_sorting/kitchen_sorting_kautham_problem.xml`. The Kautham window and all three Behavior Trees use it.

## 2. Tasks, actions and goals

| Problem | Start | Goal |
| --- | --- | --- |
| 1 · Single can | Tiago at the can | The can is in the recycling tray |
| 2 · Mixed sorting | Tiago at the can. The glass holds liquid | Can and glass are in their trays. The glass must be emptied before |
| 3 · Alternative start | Tiago at the recycling station. The glass is already stored | The can is in the recycling tray, and Tiago is back at the can pickup |

Tiago has seven actions:

| Action | What Tiago does |
| --- | --- |
| `classify_for_sorting` | Records where the object belongs. Nothing moves |
| `pick_for_sorting` | Approaches, grasps, lifts and pulls the object back |
| `transport_object` | Drives with the object |
| `return_empty` | Drives with an empty hand |
| `empty_glass` | Tips the glass over the sink with the wrist, and turns it back |
| `recycle_can` | Places the can in the orange tray |
| `store_glass` | Places the empty glass upright in the blue tray |

The task goes further than Move, Pick and Place. Sorting is a decision of its own and visible in the plan, a full glass needs an extra action, and the two placements have different conditions.

## 3. Task planning

Details: [PDDL_DESIGN.md](PDDL_DESIGN.md). Files: `scenarios/kitchen_sorting/pddl/`.

**Domain.** It uses STRIPS, types, equality and action costs. The predicates fall into four groups:

- where things are: `robot_at`, `object_at`, `holding`, `hand_empty`, `connected`
- what things are: `recycling_candidate`, `glass_storage_candidate`, `valid_destination`, `recycling_station`, `glass_storage_station`, `sink_station`
- how far the sorting is: `awaiting_classification`, `assigned_destination`, `sorted_at`
- what is in the glass: `contains_liquid`, `is_empty`

**Costs.** Only driving costs something. Each distance is the median of up to 20 paths planned in Kautham, so the planner compares real detours and not straight lines.

**Plans found by Fast Downward.** The search is A\* with landmark-cut, which guarantees the shortest drive.

Problem 1, 4 steps, 2.29 m:

```text
(classify_for_sorting tiago cokecan_1 pickup_area recycling_area)
(pick_for_sorting tiago cokecan_1 pickup_area recycling_area)
(transport_object tiago cokecan_1 pickup_area recycling_area)
(recycle_can tiago cokecan_1 recycling_area)
```

Problem 2, 11 steps, 3.67 m:

```text
(return_empty tiago pickup_area glass_pickup_area)
(classify_for_sorting tiago glass_1 glass_pickup_area glass_storage)
(pick_for_sorting tiago glass_1 glass_pickup_area glass_storage)
(transport_object tiago glass_1 glass_pickup_area glass_storage)
(empty_glass tiago glass_1 glass_storage)
(store_glass tiago glass_1 glass_storage)
(return_empty tiago glass_storage pickup_area)
(classify_for_sorting tiago cokecan_1 pickup_area recycling_area)
(pick_for_sorting tiago cokecan_1 pickup_area recycling_area)
(transport_object tiago cokecan_1 pickup_area recycling_area)
(recycle_can tiago cokecan_1 recycling_area)
```

Problem 3, 6 steps, 6.87 m:

```text
(return_empty tiago recycling_area pickup_area)
(classify_for_sorting tiago cokecan_1 pickup_area recycling_area)
(pick_for_sorting tiago cokecan_1 pickup_area recycling_area)
(transport_object tiago cokecan_1 pickup_area recycling_area)
(recycle_can tiago cokecan_1 recycling_area)
(return_empty tiago recycling_area pickup_area)
```

**The planner chooses the order.** In Problem 2 the glass comes first, although the can is right in front of Tiago. This needs one step more than can first, but saves 33% of the driving: 3.67 m against 5.46 m.

**Comparison of searches.** Three A\* searches always found the shortest drive. Two greedy searches were faster on a problem with ten objects, but drove 49% further in Problem 2.

## 4. Motion planning

Details: [CONTROL_MODES.md](CONTROL_MODES.md) and [BENCHMARK_RESULTS.md](BENCHMARK_RESULTS.md).

### Which joints move

| Motion | Free joints | Why |
| --- | --- | --- |
| Every drive | Base, 3 | The arm is folded, or holds the glass upright. No drive can spill |
| Arm motions with open hand | Torso and arm, 8 | The fingers have only one useful position near an object |
| Lifting and placing the glass | Torso, arm and fingers, 9 | The glass is held |
| Pour | Last three arm joints, 3 | Enough to tip the glass, and nothing else can swing |

Base and arm never move at the same time. Near the objects the arm passes fixed poses, and each short leg is planned alone.

### Two queries in Kautham

The first drive of Problem 3. The red line is the way of the base:

![Drive in Kautham](evidence/kautham/base_drive_gui/sequence.png)

The approach to the can:

![Arm approach in Kautham](evidence/kautham/arm_approach_gui/sequence.png)

### Benchmarks

| Benchmark | Trials | Main result |
| --- | ---: | --- |
| Can approach and empty drive, in Kautham itself | 60 | Can approach within 15 s: RRT 0/10, RRTConnect 10/10. This is our challenging query |
| Glass motions in the task | 700 | Kautham also calls paths solved that touch something. Every path is now checked again in small steps |
| Glass and can motions with fixed poses | 1,000 | The seven arm motions near the objects: 140 of 140 paths usable, 50 of 140 before |
| All motions in the order of the present plan, with the empty drives | 1,560 | Arm: 178 of 180 paths usable. Drives: 94 of 100 |

A path is usable if it touches nothing and spills nothing. The last two rows count the first setting that the Behavior Trees use.

What we learned:

- **RRTConnect works for every motion.** RRT often finds no path for the arm in time. PRM is even faster where the way is free, but on the long drive with the can it drove 5.0 m instead of 2.2 m.
- **A small step (Range) is safer and slower.** The arm uses 0.05, motions with liquid 0.02, and the base 0.10.
- **How the motion is described matters more than the planner.** With RRTConnect 0.10 the seven motions near the objects gave 127 of 140 usable paths with fixed poses, and 37 of 140 as one search in which the fingers also move.
- **Fewer joints can be better.** For the pour, the wrist gave a usable path in 20 of 20 runs, and all nine joints in 11 of 20.

![Usable paths of the arm motions](../benchmarking/glass_first_arm_outcomes.png)

![Length of the drives](../benchmarking/glass_first_drives_lengths.png)

## 5. Task and motion planning with Behavior Trees

Details: [BT_ARCHITECTURE.md](BT_ARCHITECTURE.md) and [PDDL_TO_BT_MAPPING.md](PDDL_TO_BT_MAPPING.md). Files: `scenarios/kitchen_sorting/BTs/`.

**From the plan to the robot:**

```text
PDDL problem → Fast Downward → check of the plan → main tree → execution in Kautham
```

Each PDDL action has one SubTree, and the arguments of the action become its ports. So `build_tree.py` can write the main tree from any plan:

```xml
<SubTree ID="TransportObjectTask" robot="tiago" object_id="glass_1"
         destination="glass_storage" source="glass_pickup_area"/>
<SubTree ID="EmptyGlassTask" robot="tiago" object_id="glass_1" destination="glass_storage"/>
```

**Plan and go.** The start script can also plan first and then run the new tree. If the problem says that the glass is already clean, the plan and the tree have no emptying. No tree has to be edited.

**Inside a SubTree.** All follow the same pattern: already done? → check the conditions → plan → move → check the result.

```text
EmptyGlassTask
└── Fallback
    ├── IsEmpty                          already empty? then nothing to do
    └── Sequence
        ├── IsHolding, RobotAt           conditions
        ├── PlanCarefulMotion "tip"      wrist only, tries several settings
        └── EmptyGlass                   tip, turn back, mark it empty
```

**Reactions.** The results of the benchmarks are ports in the XML. If a path is not found or touches something, a Fallback tries the next setting. For the base:

```xml
<Fallback name="base_planner_recovery">
  <PlanMotion name="benchmark_choice" planner="omplRRTConnect" range="0.10" max_time="30" .../>
  <PlanMotion name="finer_range"      planner="omplRRTConnect" range="0.05" max_time="30" .../>
  <PlanMotion name="more_time"        planner="omplRRTConnect" range="0.10" max_time="60" .../>
</Fallback>
```

**Design choices:**

- The planner decides the order, and the tree decides how to react during the run.
- Planning and moving are separate nodes. Planning may be repeated, a started motion never is.
- Every step is checked twice: the conditions look at the scene, and the server checks that the step is the next one of the plan.
- While the glass holds liquid it may tilt at most 5°. During the pour its rim has to stay over the basin.

**Problem 2 in RViz.** Tiago picks the glass first, empties it at the sink, stores it, and then takes the can:

![Problem 2 in RViz](evidence/behavior_trees/problem_02/rviz_glass_first.png)

The pour, seen closer:

![The pour in RViz](evidence/behavior_trees/empty_glass/rviz_empty_glass_sequence.png)

**Problem 3 in RViz:**

![Problem 3 in RViz](evidence/behavior_trees/problem_03/rviz_alternative_start.png)

**Results.** All three problems end with SUCCESS in the course environment. Problems 2 and 3 also ran in RViz on the Windows laptop, Problem 2 with the glass first and once with a clean glass. Problem 1 ran on the laptop in an earlier version. All runs are in the [validation log](VALIDATION_LOG.md).

## 6. Ontology

Details: [ONTOLOGY_DESIGN.md](ONTOLOGY_DESIGN.md) and [ONTOLOGY_REASONING_TESTS.md](ONTOLOGY_REASONING_TESTS.md). Files: `ontologies/`.

The ontology says what things are. HermiT finds where they belong. For a destination we state only what the object is, its material, whether it is intact, and what each place is for:

```text
RecyclingCandidate    ≡ SingleUseItem and (made_of some RecyclableMaterial)
GlassStorageCandidate ≡ ReusableItem  and IntactItem and (made_of some GlassMaterial)

RecyclingCandidate(?o),    RecyclingLocation(?l)    -> valid_destination(?o, ?l)
GlassStorageCandidate(?o), GlassStorageLocation(?l) -> valid_destination(?o, ?l)
```

| | Can | Glass |
| --- | --- | --- |
| Stated | A can, made of aluminium | A drinking glass, intact, made of glass |
| Inferred class | `RecyclingCandidate` | `GlassStorageCandidate`; with liquid also `NeedsEmptying` |
| Inferred destination | `recycling_area` | `glass_storage` |

Material alone is not enough, because glass can be recycled too. The use decides: a drinking glass is reusable, so it is kept.

**The robot uses the result.** The server of the Behavior Trees reads the inferred destinations. No sorting table is written by hand.

**Tiago explains its decision.** The sentence is built from the definition and the facts of the object, not written by hand. It appears in the terminal and above Tiago in RViz:

![Tiago explains where the glass and the can belong](evidence/behavior_trees/problem_02/rviz_tiago_explains.png)

**More objects than the planner knows.** A file of its own has three objects that Tiago does not move, with two more definitions and rules. Two drinking glasses of the same material end in different places, because one is broken:

| Object | Stated | Inferred destination |
| --- | --- | --- |
| Plastic bottle | Single-use, plastic | `recycling_area` |
| Mug | Reusable, intact, ceramic | `cupboard` |
| Broken glass | Reusable, broken, glass | `waste_bin` |

`scripts/ask_ontology.py` answers the same question for any object in about a second, for example:

```bash
python3 scripts/ask_ontology.py single-use plastic --name "plastic cup"
```

**Reasoning tests:**

| Test | Result |
| --- | --- |
| Reasoning on all five files | Consistent, with the expected destinations |
| Comparison with the PDDL | Stated and inferred facts together are exactly the initial facts of each problem |
| Can of unknown material, or glass of unknown condition | No destination |
| Glass that is intact and broken | Contradiction found |
| Glass marked as single-use | Contradiction found |
| Empty glass that holds liquid | Contradiction found |
| Can that is also a glass, empty hand that holds something | Contradiction found |

The can in Protégé after reasoning. The lines on yellow were inferred:

![The can after reasoning](evidence/ontology/protege_can_after_reasoning_20261229.png)

Why the can goes to the recycling area:

![Explanation of the destination](evidence/ontology/protege_can_explanation_20261229.png)

## 7. Limits

- **Kautham checks geometry only.** There is no gravity, grip force or real liquid. An object is attached to the gripper, and emptying means the right angle at the right place.
- **Positions are known.** Tiago has no camera here. An object in another place would need a new station and new arm poses.
- **The plan is made before Tiago moves.** If every setting of a motion fails, the run stops. It does not make a new plan on the way.
- **The base can also move sideways** in Kautham. A real Tiago with two driven wheels cannot.
- **One robot carries one object at a time.**

## 8. Beyond the minimum

For the supplementary part, the project already has:

- benchmarks for all motions, for different control modes, and for base and arm
- recoveries inside the trees, and SubTrees that are shared by three main trees
- trees built from the plan, also for a changed problem
- driving costs measured in Kautham, and a comparison of five search methods
- an extra action, `empty_glass`, with conditions of its own
- ontology knowledge that the PDDL does not have, such as condition and material, with more objects and reasons in words

Ideas and next steps are in [PROJECT_PLAN.md](PROJECT_PLAN.md).

## 9. How to run it

[LOCAL_TESTING_WSL.md](LOCAL_TESTING_WSL.md) explains every step for Windows with the course image. In short, with the Kautham server running in one terminal:

```bash
./scripts/run_kautham_ros_server.sh
```

start a problem in a second one:

```bash
./scripts/run_bt_problem2.sh --visualize --delay 0.02 --playback smooth
```

The scene, the robot and the example files come from the course repository `kautham_demos`; see the [source inventory](SOURCE_INVENTORY.md).
