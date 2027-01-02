# Autonomous kitchen sorting: project report

**Costin Boiciuc and Omid Kouhifaeghdehkordi** · Robotics III, UPC · Version of 2 January 2027

This report describes the whole project. It follows the parts that the [course page](https://teaching.ioc.upc.edu/muar/robotics-iii/tutorials/course-index/final_work/index.html) asks for. Each part links to the document with the details.

**In short.** Tiago tidies a kitchen counter. It brings a can to the recycling tray, empties a glass over the sink, and puts it into the storage tray. If a bottle stands in the way, Tiago takes it away first, and at the end it can wipe the counter. An ontology finds where each object belongs, a PDDL planner decides the order, Kautham plans the motions, and Behavior Trees run everything and react when something goes wrong. If the kitchen is not as Tiago believed, it plans again, and if it finds a dirty place, it decides to clean it. It can remember what it found, and plan with that the next time. It also takes requests in words, such as "bring me something cold to drink". If its hand misses an object, it tries again, and if something stands in its way, it drives round it. A glass that somebody used goes into the dishwasher, which Tiago opens and closes by its handle, and at the end Tiago serves a cold drink from the fridge. Nine problems run from start to end, in four scenes.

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

One file holds the whole scene, `scenarios/kitchen_sorting/kitchen_sorting_kautham_problem.xml`. The Kautham window and the Behavior Trees of Problems 1 to 3 use it.

**The messy kitchen** is a second scene, `kitchen_sorting_messy_kautham_problem.xml`, for Problems 4 to 7. Everything else is the same:

| Thing | Where | Role |
| --- | --- | --- |
| Plastic bottle | 12 cm in front of the glass | In the way: the hand cannot reach the glass. Belongs into the recycling tray |
| Longer orange tray | Same corner | Can and bottle stand side by side |
| Sponge | Beside the can | Tiago wipes the counter with it |

Bottle, sponge and trays are simple shapes of our own, because the course has no models of them. The bottle and the sponge have a station each.

![The messy kitchen](evidence/behavior_trees/problem_04/rviz_messy_kitchen.png)

**The kitchen with a dishwasher** is a third scene, `kitchen_sorting_serving_kautham_problem.xml`, for Problem 8. In the course model the whole kitchen is one mesh, so nothing in it can move. In our copy the front of the dishwasher is a drawer of its own, with a handle and a rack, which slides out by 28 cm.

For Problem 9 the same kitchen has a full can of drink in the fridge (`kitchen_sorting_drink_kautham_problem.xml`). The fridge is hollow, with a shelf and a door that turns.

Details: [SCENARIO_DESIGN.md](SCENARIO_DESIGN.md) and [APPLIANCES.md](APPLIANCES.md).

## 2. Tasks, actions and goals

| Problem | Start | Goal |
| --- | --- | --- |
| 1 · Single can | Tiago at the can | The can is in the recycling tray |
| 2 · Mixed sorting | Tiago at the can. The glass holds liquid | Can and glass are in their trays. The glass must be emptied before |
| 3 · Alternative start | Tiago at the recycling station. The glass is already stored | The can is in the recycling tray, and Tiago is back at the can pickup |
| 4 · Messy kitchen | As Problem 2, with a bottle in front of the glass | All three objects are in their trays |
| 5 · Wrong belief | The same kitchen, but Tiago believes that the way to the glass is free | As Problem 4 |
| 6 · Wipe the counter | As Problem 4. The places of the can and the glass are dirty | As Problem 4. Both places are clean, and the sponge is back |
| 7 · Tiago finds out | As Problem 5. Tiago also does not know what is in the glass, or whether the places are dirty | All three objects are in their trays, and Tiago has looked at both places. It adds goals itself |
| 8 · Dishwasher | As Problem 2, but somebody used the glass | The can is in the recycling tray, the empty glass in the dishwasher, and the dishwasher is closed |
| 9 · Cold drink | As Problem 8, with a drink in the fridge | As Problem 8. The drink stands in front of the guest, and the fridge is closed |

**Start options** make something go wrong on purpose, in any problem:

| Option | What happens | Example |
| --- | --- | --- |
| `--slips OBJECT=TIMES` | The hand misses this object so many times | `run_bt_problem2.sh --slips glass=3` |
| `--box` | A box appears in front of Tiago during the first long drive | `run_bt_problem3.sh --box` |
| `--kitchen NAME` | Only Problem 7: what Tiago finds when it looks | `run_bt_problem7.sh --kitchen dirty` |

**Two more options** change the plan: with `--memory` Tiago plans with what it found in earlier visits (only Problem 7), and with `--request "WORDS"` somebody tells it what to do.

Problems 1 to 3 need seven actions:

| Action | What Tiago does |
| --- | --- |
| `classify_for_sorting` | Records where the object belongs. Nothing moves |
| `pick_for_sorting` | Approaches, grasps, lifts and pulls the object back |
| `transport_object` | Drives with the object |
| `return_empty` | Drives with an empty hand |
| `empty_glass` | Tips the glass over the sink with the wrist, and turns it back |
| `recycle_can` | Places the can in the orange tray |
| `store_glass` | Places the empty glass upright in the blue tray |

The messy kitchen adds one, wiping adds four, finding out adds two, the dishwasher adds three, and the drink adds two. There `recycle_can` is called `recycle_item`, because it also places the bottle.

| Action | What Tiago does |
| --- | --- |
| `pick_blocking_object` | Picks an object, and so frees the one behind it |
| `take_sponge` | Picks the sponge |
| `carry_sponge` | Drives with it |
| `wipe_place` | Wipes the place of an object that is gone, in two strokes |
| `put_back_sponge` | Puts the sponge back |
| `look_into_glass` | Finds out whether the glass is full. Needed before storing it |
| `look_at_place` | Finds out whether the place of an object that is gone is dirty |
| `open_appliance`, `close_appliance` | Takes the handle and pulls or pushes it |
| `load_dishwasher` | Puts the empty glass into the rack of the open dishwasher |
| `take_out_drink` | Takes the drink out of the open fridge |
| `serve_drink` | Puts it in front of the guest |

The task goes further than Move, Pick and Place. Sorting is a decision of its own and visible in the plan, a full glass needs an extra action, and the two placements have different conditions. One object can block another, wiping uses a tool, and a dishwasher has to be opened before the hand is full.

## 3. Task planning

Details: [PDDL_DESIGN.md](PDDL_DESIGN.md). Files: `scenarios/kitchen_sorting/pddl/`.

**Domains.** There are seven. `domain.pddl` is the basic one. `domain_messy.pddl` adds blocked objects, `domain_cleaning.pddl` adds the sponge to that, and `domain_finding_out.pddl` adds looking. `domain_dishwasher.pddl` adds things that open and close to the basic one, and `domain_serving.pddl` adds the drink to that. `domain_remembering.pddl` is for Problem 7 with a memory: Tiago must look before it wipes. The basic one uses STRIPS, types, equality and action costs. The predicates fall into four groups:

- where things are: `robot_at`, `object_at`, `holding`, `hand_empty`, `connected`
- what things are: `recycling_candidate`, `glass_storage_candidate`, `valid_destination`, `recycling_station`, `glass_storage_station`, `sink_station`
- how far the sorting is: `awaiting_classification`, `assigned_destination`, `sorted_at`
- what is in the glass: `contains_liquid`, `is_empty`

The messy kitchen needs two more, `blocks` and `reachable`. Wiping needs a new type `tool` and predicates for the sponge and for dirty, clean and empty places. Finding out needs `contents_seen` and `place_seen`. The dishwasher needs a type `appliance` with `open`, `closed`, `handle_at` and `inside`.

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

**Plans in the messy kitchen.** The raw files of all seven plans are in `pddl/solutions/`.

| Problem | Steps | Driving | Order |
| --- | ---: | ---: | --- |
| 4 | 17 | 9.36 m | Bottle, glass, can |
| 5 | 16 planned, 18 done | 8.54 m planned, 9.64 m done | Glass first. There Tiago finds the bottle: bottle, glass, can |
| 6 | 25 | 12.62 m | Bottle, glass, can, then the sponge |
| 7, dirty kitchen | 18 planned, 27 done | 8.29 m planned, 13.44 m done | Can, bottle, glass, then the sponge. Three new plans |
| 7, clean kitchen | 18 planned, 20 done | 8.29 m planned, 10.84 m done | Can, bottle, glass. One new plan |

If nothing blocks the glass, the same three objects take 16 steps and 8.54 m, and the glass comes first. So the bottle changes the order, not only the length.

Problem 4, 17 steps, 9.36 m. The bottle goes first, because it blocks the glass:

```text
(return_empty tiago pickup_area bottle_pickup_area)
(classify_for_sorting tiago bottle_1 bottle_pickup_area recycling_area)
(pick_blocking_object tiago bottle_1 glass_1 bottle_pickup_area recycling_area)
(transport_object tiago bottle_1 bottle_pickup_area recycling_area)
(recycle_item tiago bottle_1 recycling_area)
(return_empty tiago recycling_area pickup_area)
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
(recycle_item tiago cokecan_1 recycling_area)
```

Problem 5, first plan for the wrong facts, 16 steps, 8.54 m. Tiago does only the first three steps:

```text
(classify_for_sorting tiago cokecan_1 pickup_area recycling_area)
(return_empty tiago pickup_area glass_pickup_area)
(classify_for_sorting tiago glass_1 glass_pickup_area glass_storage)
(pick_for_sorting tiago glass_1 glass_pickup_area glass_storage)
(transport_object tiago glass_1 glass_pickup_area glass_storage)
(empty_glass tiago glass_1 glass_storage)
(store_glass tiago glass_1 glass_storage)
(return_empty tiago glass_storage bottle_pickup_area)
(classify_for_sorting tiago bottle_1 bottle_pickup_area recycling_area)
(pick_for_sorting tiago bottle_1 bottle_pickup_area recycling_area)
(transport_object tiago bottle_1 bottle_pickup_area recycling_area)
(recycle_item tiago bottle_1 recycling_area)
(return_empty tiago recycling_area pickup_area)
(pick_for_sorting tiago cokecan_1 pickup_area recycling_area)
(transport_object tiago cokecan_1 pickup_area recycling_area)
(recycle_item tiago cokecan_1 recycling_area)
```

Problem 5, new plan made during the run at the glass, 15 steps, 9.13 m:

```text
(return_empty tiago glass_pickup_area bottle_pickup_area)
(classify_for_sorting tiago bottle_1 bottle_pickup_area recycling_area)
(pick_blocking_object tiago bottle_1 glass_1 bottle_pickup_area recycling_area)
(transport_object tiago bottle_1 bottle_pickup_area recycling_area)
(recycle_item tiago bottle_1 recycling_area)
(return_empty tiago recycling_area pickup_area)
(return_empty tiago pickup_area glass_pickup_area)
(pick_for_sorting tiago glass_1 glass_pickup_area glass_storage)
(transport_object tiago glass_1 glass_pickup_area glass_storage)
(empty_glass tiago glass_1 glass_storage)
(store_glass tiago glass_1 glass_storage)
(return_empty tiago glass_storage pickup_area)
(pick_for_sorting tiago cokecan_1 pickup_area recycling_area)
(transport_object tiago cokecan_1 pickup_area recycling_area)
(recycle_item tiago cokecan_1 recycling_area)
```

Problem 6, 25 steps, 12.62 m. Sorting comes first, then Tiago fetches the sponge once for both places:

```text
(classify_for_sorting tiago cokecan_1 pickup_area recycling_area)
(return_empty tiago pickup_area bottle_pickup_area)
(classify_for_sorting tiago bottle_1 bottle_pickup_area recycling_area)
(pick_blocking_object tiago bottle_1 glass_1 bottle_pickup_area recycling_area)
(transport_object tiago bottle_1 bottle_pickup_area recycling_area)
(recycle_item tiago bottle_1 recycling_area)
(return_empty tiago recycling_area sponge_area)
(return_empty tiago sponge_area glass_pickup_area)
(classify_for_sorting tiago glass_1 glass_pickup_area glass_storage)
(pick_for_sorting tiago glass_1 glass_pickup_area glass_storage)
(transport_object tiago glass_1 glass_pickup_area glass_storage)
(empty_glass tiago glass_1 glass_storage)
(store_glass tiago glass_1 glass_storage)
(return_empty tiago glass_storage pickup_area)
(pick_for_sorting tiago cokecan_1 pickup_area recycling_area)
(transport_object tiago cokecan_1 pickup_area recycling_area)
(recycle_item tiago cokecan_1 recycling_area)
(return_empty tiago recycling_area sponge_area)
(take_sponge tiago sponge_1 sponge_area)
(carry_sponge tiago sponge_1 sponge_area pickup_area)
(wipe_place tiago sponge_1 pickup_area)
(carry_sponge tiago sponge_1 pickup_area glass_pickup_area)
(wipe_place tiago sponge_1 glass_pickup_area)
(carry_sponge tiago sponge_1 glass_pickup_area sponge_area)
(put_back_sponge tiago sponge_1 sponge_area)
```

Problem 7, the first plan, 18 steps, 8.29 m. It assumes the best about everything that Tiago has not seen:

```text
(classify_for_sorting tiago cokecan_1 pickup_area recycling_area)
(pick_for_sorting tiago cokecan_1 pickup_area recycling_area)
(look_at_place tiago pickup_area)
(transport_object tiago cokecan_1 pickup_area recycling_area)
(recycle_item tiago cokecan_1 recycling_area)
(return_empty tiago recycling_area sponge_area)
(return_empty tiago sponge_area glass_pickup_area)
(look_into_glass tiago glass_1 glass_pickup_area)
(classify_for_sorting tiago glass_1 glass_pickup_area glass_storage)
(pick_for_sorting tiago glass_1 glass_pickup_area glass_storage)
(look_at_place tiago glass_pickup_area)
(transport_object tiago glass_1 glass_pickup_area glass_storage)
(store_glass tiago glass_1 glass_storage)
(return_empty tiago glass_storage bottle_pickup_area)
(classify_for_sorting tiago bottle_1 bottle_pickup_area recycling_area)
(pick_for_sorting tiago bottle_1 bottle_pickup_area recycling_area)
(transport_object tiago bottle_1 bottle_pickup_area recycling_area)
(recycle_item tiago bottle_1 recycling_area)
```

**Tiago finds out what the plan could not know.** A planner needs known facts, so this plan never works as it is. When Tiago looks, it corrects the facts and plans again from there. What it does depends on what it finds:

| Tiago finds | What it does |
| --- | --- |
| The bottle blocks the glass | New plan, the bottle first |
| The glass is full | New plan with `empty_glass` |
| A place is dirty | Sets itself a new goal, to clean it, and makes a new plan with the sponge |
| A place is clean, or the glass is empty | Goes on. It saves the drive to the sponge |

Not knowing has a price. In the dirty kitchen Tiago drives 13.44 m, and 11.57 m would be enough if it knew everything from the start.

**Tiago remembers.** With `--memory` it writes down every fact that it finds, and the next time it expects what it found most often. These facts correct the problem before the first plan, in the same way as a surprise does during a run. On its second visit to the dirty kitchen Tiago needs no new plan, and it drives the 11.57 m. It still looks, because its memory may be wrong:

| Mean of all eight kitchens | New plans | Driving |
| --- | ---: | ---: |
| Without memory | 2.50 | 12.59 m |
| With the right memory | 0 | 11.18 m |
| With a wrong memory | 1.71 | 11.85 m |

[MEMORY.md](MEMORY.md) has the details, and shows how the memory gets better from visit to visit. [PDDL_DESIGN.md](PDDL_DESIGN.md#tiago-finds-out-problem-7) compares all eight kitchens.

**The new plans in the dirty kitchen.** Tiago does a part of each plan, until the next surprise:

| Plan | Why | Steps | Driving | Done until the next surprise |
| --- | --- | ---: | ---: | --- |
| First | | 18 | 8.29 m | Steps 1 to 8, 4.84 m |
| New plan 1 | The glass is full | 11 | 3.45 m | Step 1, no drive |
| New plan 2 | The bottle is in the way | 12 | 6.00 m | Steps 1 to 9, 5.72 m |
| New plan 3 | A new goal: clean the place of the glass | 9 | 2.88 m | All |

New plan 1 has `empty_glass`. Tiago still believes that it can reach the glass:

```text
(classify_for_sorting tiago glass_1 glass_pickup_area glass_storage)
(pick_for_sorting tiago glass_1 glass_pickup_area glass_storage)
(look_at_place tiago glass_pickup_area)
(transport_object tiago glass_1 glass_pickup_area glass_storage)
(empty_glass tiago glass_1 glass_storage)
(store_glass tiago glass_1 glass_storage)
(return_empty tiago glass_storage bottle_pickup_area)
(classify_for_sorting tiago bottle_1 bottle_pickup_area recycling_area)
(pick_for_sorting tiago bottle_1 bottle_pickup_area recycling_area)
(transport_object tiago bottle_1 bottle_pickup_area recycling_area)
(recycle_item tiago bottle_1 recycling_area)
```

New plan 2 takes the bottle first:

```text
(return_empty tiago glass_pickup_area bottle_pickup_area)
(classify_for_sorting tiago bottle_1 bottle_pickup_area recycling_area)
(pick_blocking_object tiago bottle_1 glass_1 bottle_pickup_area recycling_area)
(transport_object tiago bottle_1 bottle_pickup_area recycling_area)
(recycle_item tiago bottle_1 recycling_area)
(return_empty tiago recycling_area sponge_area)
(return_empty tiago sponge_area glass_pickup_area)
(pick_for_sorting tiago glass_1 glass_pickup_area glass_storage)
(look_at_place tiago glass_pickup_area)
(transport_object tiago glass_1 glass_pickup_area glass_storage)
(empty_glass tiago glass_1 glass_storage)
(store_glass tiago glass_1 glass_storage)
```

New plan 3 starts with the glass in the hand, and ends with the sponge:

```text
(transport_object tiago glass_1 glass_pickup_area glass_storage)
(empty_glass tiago glass_1 glass_storage)
(store_glass tiago glass_1 glass_storage)
(return_empty tiago glass_storage sponge_area)
(take_sponge tiago sponge_1 sponge_area)
(carry_sponge tiago sponge_1 sponge_area glass_pickup_area)
(wipe_place tiago sponge_1 glass_pickup_area)
(carry_sponge tiago sponge_1 glass_pickup_area sponge_area)
(put_back_sponge tiago sponge_1 sponge_area)
```

**The new plan in the clean kitchen.** Here the bottle is the only surprise, after step 9. The new plan has 11 steps and 6.00 m, without `empty_glass` and without the sponge:

```text
(return_empty tiago glass_pickup_area bottle_pickup_area)
(classify_for_sorting tiago bottle_1 bottle_pickup_area recycling_area)
(pick_blocking_object tiago bottle_1 glass_1 bottle_pickup_area recycling_area)
(transport_object tiago bottle_1 bottle_pickup_area recycling_area)
(recycle_item tiago bottle_1 recycling_area)
(return_empty tiago recycling_area sponge_area)
(return_empty tiago sponge_area glass_pickup_area)
(pick_for_sorting tiago glass_1 glass_pickup_area glass_storage)
(look_at_place tiago glass_pickup_area)
(transport_object tiago glass_1 glass_pickup_area glass_storage)
(store_glass tiago glass_1 glass_storage)
```

**A new plan without an object.** If Tiago cannot pick up the glass in Problem 2, even at the third try, it drops this goal. The new plan from there has 5 steps and 2.80 m:

```text
(return_empty tiago glass_pickup_area pickup_area)
(classify_for_sorting tiago cokecan_1 pickup_area recycling_area)
(pick_for_sorting tiago cokecan_1 pickup_area recycling_area)
(transport_object tiago cokecan_1 pickup_area recycling_area)
(recycle_can tiago cokecan_1 recycling_area)
```

**Problem 8**, 15 steps, 4.02 m. Nobody tells the planner to open the dishwasher first. It follows from two conditions: loading needs an open dishwasher, and opening needs an empty hand:

```text
(return_empty tiago pickup_area dishwasher_front)
(open_appliance tiago dishwasher dishwasher_front)
(return_empty tiago dishwasher_front used_glass_area)
(classify_for_sorting tiago glass_1 used_glass_area dishwasher_rack)
(pick_for_sorting tiago glass_1 used_glass_area dishwasher_rack)
(transport_object tiago glass_1 used_glass_area dishwasher_rack)
(empty_glass tiago glass_1 dishwasher_rack)
(load_dishwasher tiago glass_1 dishwasher_rack dishwasher)
(return_empty tiago dishwasher_rack dishwasher_front)
(close_appliance tiago dishwasher dishwasher_front)
(return_empty tiago dishwasher_front pickup_area)
(classify_for_sorting tiago cokecan_1 pickup_area recycling_area)
(pick_for_sorting tiago cokecan_1 pickup_area recycling_area)
(transport_object tiago cokecan_1 pickup_area recycling_area)
(recycle_can tiago cokecan_1 recycling_area)
```

**Problem 9**, 24 steps, 7.54 m. The first 15 steps are those of Problem 8, and then:

```text
(return_empty tiago recycling_area fridge_front)
(open_appliance tiago fridge fridge_front)
(return_empty tiago fridge_front fridge_shelf)
(classify_for_sorting tiago drink_1 fridge_shelf serving_area)
(take_out_drink tiago drink_1 fridge_shelf serving_area fridge)
(transport_object tiago drink_1 fridge_shelf serving_area)
(serve_drink tiago drink_1 serving_area)
(return_empty tiago serving_area fridge_front)
(close_appliance tiago fridge fridge_front)
```

The drink comes last because this is the shortest drive, not because it is written down.

**The planner chooses the order.** In Problem 2 the glass comes first, although the can is right in front of Tiago. This needs one step more than can first, but saves 33% of the driving: 3.67 m against 5.46 m.

**Goals from words.** With `--request "put away everything fragile"` the goal is not in a file. Tiago turns the words into a class of the ontology, `MovableObject and FragileItem`. HermiT finds the objects of this class, and where each of them belongs. This gives the goal `(sorted_at glass_1 dishwasher_rack)`, and the planner finds everything else that is needed, such as opening the dishwasher. There is no language model in it, and a word that Tiago does not know is refused with a list of what it understands. See [REQUESTS.md](REQUESTS.md).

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

### A hand that holds a handle

To open the dishwasher, the hand has to stay on the handle. A planner that tries random arm poses never finds such a path, because nearly every random pose lets go of it. So this part is calculated, not searched: the handle goes along its line in steps of 5 mm, and inverse kinematics finds the arm pose for each step, starting from the pose before. Kautham checks every state for collisions, with the drawer where it is at that moment. Only the ways to the handle and back are planned with RRTConnect. The door of the fridge uses the same program. Its handle goes along an arc of 80 degrees, and the hand turns with the door. Details: [APPLIANCES.md](APPLIANCES.md#opening-with-the-hand).

### Three queries in Kautham

The first drive of Problem 3. The red line is the way of the base:

![Drive in Kautham](evidence/kautham/base_drive_gui/sequence.png)

The approach to the can:

![Arm approach in Kautham](evidence/kautham/arm_approach_gui/sequence.png)

The approach to the bottle in the messy kitchen. The red line is the way of the wrist:

![Approach to the bottle in Kautham](evidence/kautham/messy_bottle_approach_gui/sequence.png)

### Benchmarks

| Benchmark | Trials | Main result |
| --- | ---: | --- |
| Can approach and empty drive, in Kautham itself | 60 | Can approach within 15 s: RRT 0/10, RRTConnect 10/10. This is our challenging query |
| Glass motions in the task | 700 | Kautham also calls paths solved that touch something. Every path is now checked again in small steps |
| Glass and can motions with fixed poses | 1,000 | The seven arm motions near the objects: 140 of 140 paths usable, 50 of 140 before |
| All motions in the order of the present plan, with the empty drives | 1,560 | Arm: 178 of 180 paths usable. Drives: 94 of 100 |
| Can in the simple and in the messy kitchen, and the bottle | 2,120 | Can beside the bottle: placing 16 of 20 paths usable, leaving 12 of 20. With one more arm pose 20 of 20 each |
| Drives of Tiago and Tiago Dual | 240 | With Range 0.05 every path of both robots is usable |
| RRT* against RRTConnect, all drives | 500 | On the long drives 1.9 m instead of 2.2 m, for 30 s of planning instead of 0.1 s |

A path is usable if it touches nothing and spills nothing. Rows 3 to 5 count the first setting that the Behavior Trees use.

What we learned:

- **RRTConnect works for every motion.** RRT often finds no path for the arm in time. PRM is even faster where the way is free, but on the long drive with the can it drove 5.0 m instead of 2.2 m.
- **A small step (Range) is safer and slower.** The arm uses 0.05, motions with liquid 0.02, and the base 0.10.
- **How the motion is described matters more than the planner.** With RRTConnect 0.10 the seven motions near the objects gave 127 of 140 usable paths with fixed poses, and 37 of 140 as one search in which the fingers also move.
- **Fewer joints can be better.** For the pour, the wrist gave a usable path in 20 of 20 runs, and all nine joints in 11 of 20.
- **One obstacle can make an easy motion hard.** Beside the bottle, placing the can took 10.55 s instead of 0.26 s, and 4 of 20 searches failed. One more arm pose on the way solved it: 20 of 20, in 0.23 s.
- **The shortest way is not worth the wait.** RRT* shortens its path until the time is over. On a long drive 30 s of it save about 0.3 m and 20 degrees of turning. So the trees keep RRTConnect. RRT* also needs another Range: with 0.10 it finds hardly any states to join, and no first path got more than 0.7% better. With 2 it works.
- **The base settings also work for another robot.** Tiago Dual has the same base and a second arm. Its drives are as long as those of Tiago. Planning them takes up to 18% longer, because there are more links to check.

![Usable paths of the arm motions](../benchmarking/glass_first_arm_outcomes.png)

![Length of the drives](../benchmarking/glass_first_drives_lengths.png)

![Length of the drives with RRTConnect and RRT*](../benchmarking/star_drives_lengths.png)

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

The main tree of Problem 2. The upper branch is the plan, and the lower one makes a new plan if a fact was wrong or an object has to be left:

![Main tree of Problem 2](evidence/behavior_trees/trees/KitchenSortingProblem2.png)

In all pictures of trees, → is a Sequence, ? is a Fallback, yellow is a condition, blue an action and green a SubTree. They are drawn from the XML files by `scripts/draw_tree.py`.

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

`PickForSortingTask` has the most decisions. Before the grasp it checks four conditions. A glass with liquid is taken back with the careful planner settings:

![SubTree that picks an object](evidence/behavior_trees/trees/PickForSortingTask.png)

**The same SubTrees in both kitchens.** Problem 4 needs a new main tree, which is built from its plan, and no new SubTree. Problem 6 adds three SubTrees for the sponge and uses all others. Problem 7 adds two for looking, Problem 8 adds three for the dishwasher, and Problem 9 adds two small ones for the drink.

**Reactions.** The results of the benchmarks are ports in the XML. If a path is not found or touches something, a Fallback tries the next setting. For the base:

```xml
<Fallback name="base_planner_recovery">
  <PlanMotion name="benchmark_choice" planner="omplRRTConnect" range="0.10" max_time="30" .../>
  <PlanMotion name="finer_range"      planner="omplRRTConnect" range="0.05" max_time="30" .../>
  <PlanMotion name="more_time"        planner="omplRRTConnect" range="0.10" max_time="60" .../>
</Fallback>
```

**Tiago changes its plan.** Before every pick the tree asks Kautham whether the hand can reach the object. In Problem 5 the answer is no, because the bottle is there:

```text
Fallback
├── first plan ... CanReach fails at the glass
└── Sequence
    ├── FoundSurprise      only a finding leads to a new plan, no other failure
    ├── PlanAgain          correct the facts, call Fast Downward, build a new tree
    └── RunNewPlan         tick the new tree inside the running one
```

Tiago plans from where it stands. The three steps that are done are not repeated, and Kautham stays open. Tiago has no camera here: the collision check of Kautham tells what is in the way.

![Tiago finds the bottle and plans again](evidence/behavior_trees/problem_05/rviz_plan_again.png)

**Tiago finds out by itself.** Problem 7 uses the same branch for every surprise. After `LookIntoGlass` and `LookAtPlace` the tree asks `FoundSurprise`. If a fact of the plan was wrong, Tiago plans again. The new tree has this branch too, so Tiago can be surprised several times. In the dirty kitchen it makes three new plans, the last one with the glass in its hand:

![Tiago looks, is surprised and plans again](evidence/behavior_trees/problem_07/rviz_finding_out.png)

The same start in the clean kitchen leads to one new plan, and Tiago never touches the sponge. `scenarios/kitchen_sorting/config/kitchens/` holds what is really there. The robot program reads a line of it only when Tiago looks at that thing.

**A failed grasp is repeated.** After every grasp the tree asks whether the object is really in the hand. What Tiago does depends on what went wrong:

![SubTree that repeats a grasp](evidence/behavior_trees/trees/GraspWithRetries.png)

`GraspObject` follows the path and closes the fingers. `StepBack` opens the hand and goes back on the same path.

| What goes wrong | Answer |
| --- | --- |
| Another object is in the way | No try, because it would fail again. New plan that moves the other object first |
| The grasp misses | Open the hand, go back, try again, up to three times |
| Three misses, or no path | Leave the object, and make a new plan for the others |

Without one object, others may be out of reach too. Tiago asks the planner for every goal on its own, and drops those without a plan. For example, without the bottle it cannot sort the glass behind it. At the end it says which objects need help.

Problem 2 with `--slips glass=3`:

![Three misses at the glass, then a new plan for the can](evidence/behavior_trees/problem_02/rviz_failed_grasp.png)

**Opening and closing.** `OpenApplianceTask` takes the handle with up to three tries, moves it, lets go and asks whether the dishwasher is open. `CloseApplianceTask` is the same the other way round. The name of the appliance is a port, so the same SubTrees open the dishwasher, a drawer, and the fridge, a door:

![SubTree that opens an appliance](evidence/behavior_trees/trees/OpenApplianceTask.png)

If Tiago cannot get hold of the handle, there is no place for the glass. It drops both goals, recycles the can and asks for help with the dishwasher and the glass.

![Tiago opens the dishwasher, loads the glass and closes it](evidence/behavior_trees/problem_08/rviz_dishwasher.png)

Problem 9 with the fridge:

![Tiago opens the fridge, takes the drink out, serves it and closes the fridge](evidence/behavior_trees/problem_09/rviz_cold_drink.png)

**Something in the way of a drive.** Both driving SubTrees follow the same pattern: drive, ask whether Tiago has arrived, and if not plan on from the place where it stands. If a box appears on the way, Tiago stops with the object in its hand and drives round the box. The PDDL plan stays the same, because the task has not changed.

![SubTree that drives with an object](evidence/behavior_trees/trees/TransportObjectTask.png)

Problem 3 with `--box`:

![Tiago stops in front of a box and drives round it](evidence/behavior_trees/problem_03/rviz_box_in_the_way.png)

**What is simulated, and what is real.** Kautham has no friction, no camera and no other people in the kitchen. So something else has to say when a thing goes wrong. Tiago is never told in advance:

| What happens | Who decides it | What Tiago knows before | How it notices |
| --- | --- | --- | --- |
| A grasp misses | `--slips`. The fingers close, but the program leaves out the step that attaches the object to the gripper | Nothing | The condition `IsHolding` finds an empty hand |
| A box stands in the way | `--box`. During the drive the program adds a box to the Kautham scene, on the planned path | Nothing. The path was planned without the box | The collision check of the rest of the way finds the box. The program does this check when the box appears, in place of a laser scanner |
| The bottle blocks the glass, in Problems 5 and 7 | The scene: the bottle really stands there | Its facts say that the way is free | The collision check before the grasp refuses the pose of the hand |
| The glass is full, a place is dirty, in Problem 7 | A file in `config/kitchens/` | It assumes an empty glass, and nothing about dirt | The action that looks reads this one line of the file |

Everything after that is real: the decision in the tree, the corrected facts, the new plan by Fast Downward and the new path by Kautham. Once the box is in the scene, every later drive avoids it without a further message.

**Wiping.** The arm follows two strokes of 20 cm across the place where the object stood. A stroke is refused if the sponge would leave the counter by more than 1 cm.

![Tiago wipes the counter](evidence/behavior_trees/problem_06/rviz_wipe_counter.png)

**Live view.** RViz shows what the robot does. A page beside it shows why: the plan, the SubTree of the present step, what Tiago believes, what it says, and a map. Both programs write their events into files, and the page only reads them. So it can also play a saved run again. Here Tiago has just found the bottle in front of the glass in Problem 7. The yellow fact is new, and the plan changed:

![The live view after a surprise in Problem 7](evidence/live_view/problem_07_new_plan.png)

Details: [LIVE_VIEW.md](LIVE_VIEW.md).

**Design choices:**

- The planner decides the order, and the tree decides how to react during the run.
- Planning and moving are separate nodes. Planning may be repeated. A started motion never is, except a grasp that missed, after the hand went back. A drive that was stopped goes on with a new path.
- Every step is checked twice: the conditions look at the scene, and the server checks that the step is the next one of the plan.
- While the glass holds liquid it may tilt at most 5°. During the pour its rim has to stay over the basin.

**Problem 2 in RViz.** Tiago picks the glass first, empties it at the sink, stores it, and then takes the can:

![Problem 2 in RViz](evidence/behavior_trees/problem_02/rviz_glass_first.png)

The pour, seen closer:

![The pour in RViz](evidence/behavior_trees/empty_glass/rviz_empty_glass_sequence.png)

**Problem 3 in RViz:**

![Problem 3 in RViz](evidence/behavior_trees/problem_03/rviz_alternative_start.png)

**Results.** All nine problems end with SUCCESS in the course environment, Problem 7 with all eight possible kitchens, and Problems 8 and 9 in 10 of 10 runs each. Problems 2 to 9 also ran in RViz on the Windows laptop: Problem 2 with the glass first, once with a clean glass and with one and three missed grasps, Problem 3 also with the box, and Problem 7 with the dirty and the clean kitchen. Problem 7 also ran there with three missed grasps, the box and the dirty kitchen in one run. Problem 1 ran on the laptop without graphics, in the reliability test described below. All runs are in the [validation log](VALIDATION_LOG.md).

**How often does it work?** 210 complete runs of Problems 1 to 7, with missed grasps, boxes and kitchens drawn at random. A run counts as right only if it ends as it should: with SUCCESS and nothing forgotten, or, where a tree cannot plan again, with FAILURE for the planned reason.

205 of 210 runs did, 97.6%, with a 95% interval from 95 to 99%. Without trouble it was 49 of 49. Four of the five wrong runs had the same cause, which no test by hand had found: Tiago could not give up the sponge. This is corrected, and the four cases ended right when they were repeated. In the fifth a box stood so close to the sponge that three paths in a row touched it.

![Share of the runs that ended as they should](../benchmarking/reliability.png)

Method, table and every failure: [RELIABILITY.md](RELIABILITY.md).

## 6. Ontology

Details: [ONTOLOGY_DESIGN.md](ONTOLOGY_DESIGN.md) and [ONTOLOGY_REASONING_TESTS.md](ONTOLOGY_REASONING_TESTS.md). Files: `ontologies/`.

The ontology says what things are. HermiT finds where they belong.

### Classes, properties and individuals

There are 55 classes. Eleven have a definition, so HermiT can put objects into them:

| Class | Stated subclasses | Classes with a definition |
| --- | --- | --- |
| `MovableObject` | Use: `SingleUseItem` with `Can`, `Bottle`; `ReusableItem` with `DrinkingGlass`, `Mug`, `CookingPot`. Condition: `IntactItem`, `BrokenItem`. State: `AwaitingClassification`, `ReachableItem`, `ContainsLiquid`, `EmptyGlass`, `InspectedGlass` | Destination: `RecyclingCandidate`, `GlassStorageCandidate`, `DishStorageCandidate`, `WasteCandidate`. Handling: `NeedsEmptying`, `BlockedItem`, `FragileItem`, `LiftableItem`, `TooHeavyItem` |
| `Material` | `RecyclableMaterial` with `Metal`, `Plastic`, `GlassMaterial`; `BrittleMaterial` with `GlassMaterial`, `CeramicMaterial` | |
| `Location` | `PickupLocation`, `RecyclingLocation`, `GlassStorageLocation`, `DishStorageLocation`, `WasteLocation`. For wiping: `ToolPlace`, `ClearedPlace`, `DirtyPlace`, `CleanPlace`, `InspectedPlace` | `SinkLocation` |
| `KitchenFixture` | `Counter`, `Sink`, `Appliance` with `Fridge`, `Oven`, `Hob` | |
| `Robot` | | `HandEmptyRobot` |
| `CleaningTool`, `Drive` | `Sponge` is a `CleaningTool` | |

The class list in Protégé, on the left in two parts as written, on the right as HermiT sees it. Classes with three lines in the circle have a definition:

![Class list in Protégé](evidence/ontology/protege_classes_20270102.png)

18 object properties and 3 data properties connect them. HermiT adds the values of the two in bold:

| Properties | From → to | Meaning |
| --- | --- | --- |
| `robot_at`, `object_at`, `tool_at` | robot, object, tool → location | Where things are |
| `holding`, `holding_tool` | robot → object, tool | What is in the hand |
| `assigned_destination`, `sorted_at` | object → location | How far the sorting is |
| **`valid_destination`** | object → location | Where an object belongs, from the rules |
| `blocks` | object → object | Stands in front of the other one |
| `made_of`, and the number `mass` | object → material, kilograms | What decides about place and handling |
| `on_counter`, `in_front_of` | location → counter, fixture | The layout of the kitchen |
| `part_of`, transitive | fixture → fixture | The sink is part of its counter, the counter part of the kitchen |
| **`located_at`** | object → fixture | On which counter and in which room, from two property chains |
| `connected` | location → location | Where Tiago can drive |
| `drive_from`, `drive_to`, and the number `distance` | drive → location, centimetres | One individual for each drive, because a distance needs a start, an end and a number |
| `marksLocation`, and the text `modelPath` | tray → location, thing → file | Links to the scene |

Most are functional: an object has one position, one material and one mass. The main individuals, as in the file of Problem 6:

| Individuals | Class |
| --- | --- |
| `tiago` | `Robot` |
| `cokecan_1`, `bottle_1`, `glass_1`, `sponge_1` | `Can`, `Bottle`, `DrinkingGlass`, `Sponge` |
| `aluminium`, `pet_plastic`, `ordinary_glass` | `Metal`, `Plastic`, `GlassMaterial` |
| `pickup_area`, `bottle_pickup_area`, `glass_pickup_area`, `sponge_area`, `recycling_area`, `glass_storage` | Locations |
| `island`, `sink_counter`, `sink`, `fridge`, `oven`, `hob`, `kitchen`, `recycling_tray`, `glass_storage_tray` | Fixtures of the kitchen |
| 30 drives, such as `drive_pickup_area_to_recycling_area` | `Drive` |

Each of the nine problems has a file of its own with its initial state, and `more_objects.owl` has objects that Tiago does not know.

### Reasoning

For a destination we state only what the object is, its material, whether it is intact, and what each place is for:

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

**Used or not.** In the files of Problems 8 and 9 the use also counts. Nobody states where the used glass belongs. The file says that there is something in it, and the rest follows:

```text
UsedGlass           ≡ DrinkingGlass and ContainsLiquid, and is a UsedItem
DishwasherCandidate ≡ ReusableItem and UsedItem and IntactItem and (made_of some DishwasherSafeMaterial)
```

A used can goes to the recycling tray, a used glass into the dishwasher, and the same glass, stated as unused, to the blue tray.

**Two cans, two places.** In Problem 9 an empty can stands on the island and a full one in the fridge. Both are made of aluminium. HermiT finds that the full one is cold, because its place is inside a fridge, and that it is for the guest, because it is cold and unused:

```text
ColdDrink        ≡ Drink and (object_at some (inside some Fridge))
ServingCandidate ≡ ColdDrink and UnusedItem
```

**What stands in the way.** In the messy kitchen the file states only that the bottle blocks the glass. HermiT finds from the definition `BlockedItem ≡ MovableObject and (inverse(blocks) some MovableObject)` that the glass is blocked. A glass that is blocked and reachable is a contradiction.

**Where things are, what is fragile, what is too heavy.** The planner knows none of this. The file states that each place is on a counter, that a counter is part of the kitchen, what each object is made of and what it weighs. HermiT finds the rest:

| Mechanism | Axiom | Result |
| --- | --- | --- |
| Property chains | `object_at o on_counter -> located_at`, `located_at o part_of -> located_at` | The glass is on the island and in the kitchen |
| Transitive property | `part_of` | The sink is part of its counter, so it is part of the kitchen |
| Definition over the class of the material | `FragileItem ≡ MovableObject and (made_of some BrittleMaterial)` | The glass is fragile, and everything for the glass or dish storage |
| Definition with a limit for a number | `LiftableItem ≡ MovableObject and (mass some float[<= 2.0])` | One arm can lift the can, the glass and the bottle, but not an iron pot of 4 kg |

The robot program uses this too. It does not start with an object that may be too heavy, and Tiago puts a fragile object down at half speed.

![The glass is in the kitchen, and the explanation by Protégé](evidence/ontology/protege_glass_located_at_20270102.png)

**Questions to the ontology.** Five questions in SPARQL ask for facts that the reasoner found. Without it, they have no answer:

| Question | Answer |
| --- | --- |
| What is fragile and still stands on the island? | The glass |
| What in the kitchen can Tiago lift with one arm, and how heavy is it? | Bottle 0.03 kg, can and glass 0.05 kg |
| Where is each object, where does it belong, and how long is the drive? | Bottle 291 cm, can 229 cm, glass 28 cm |
| What stands in front of something else, and where can Tiago put it? | The bottle, in front of the glass; recycling area |
| What is too heavy for one arm? | The pot, 4 kg |

![The five questions in Protégé](evidence/ontology/protege_queries_20270102.png)

**More objects than the planner knows.** A file of its own also has a mug, a broken glass and a pot, which Tiago does not move, with two more definitions and rules. Two drinking glasses of the same material end in different places, because one is broken:

| Object | Stated | Inferred destination |
| --- | --- | --- |
| Plastic bottle | Single-use, plastic | `recycling_area` |
| Mug | Reusable, intact, ceramic | `cupboard` |
| Broken glass | Reusable, broken, glass | `waste_bin` |

`scripts/ask_ontology.py` answers the same question for any object in about a second, for example:

```bash
python3 scripts/ask_ontology.py single-use plastic --name "plastic cup"
```

### Reasoning tests

| Test | Result |
| --- | --- |
| Reasoning on all eleven files | Consistent, with the expected destinations |
| Comparison with the PDDL | Stated and inferred facts together are exactly the initial facts of each problem |
| Can of unknown material, or glass of unknown condition | No destination |
| Glass that is intact and broken | Contradiction found |
| Glass marked as single-use | Contradiction found |
| Empty glass that holds liquid | Contradiction found |
| Glass that is blocked and reachable, place that is dirty and clean | Contradiction found |
| Can that is also a glass, empty hand that holds something | Contradiction found |
| Glass that is used and unused, dishwasher that is open and closed | Contradiction found |
| The glass of Problem 8, stated as unused | The blue tray instead of the dishwasher |
| The drink, but on the counter | No destination: it is not cold |
| The drink, but already used | Recycling, and not for the guest |
| Tiago holds the pot, which is too heavy | Contradiction found |
| The five questions, in Protégé and with our script | The same answers |

The can in Protégé after reasoning. The lines on yellow were inferred:

![The can after reasoning](evidence/ontology/protege_can_after_reasoning_20261229.png)

Why the can goes to the recycling area:

![Explanation of the destination](evidence/ontology/protege_can_explanation_20261229.png)

The glass in the messy kitchen. HermiT adds the class `BlockedItem`, although the file states only that the bottle blocks the glass:

![The blocked glass before and after reasoning](evidence/ontology/protege_messy_glass_before_after_20261230.png)

Why it is blocked. Protégé shows several explanations; this is the first one:

![Explanation of the blocked glass](evidence/ontology/protege_messy_glass_blocked_explanation_20261230.png)

## 7. Limits

- **Kautham checks geometry only.** There is no gravity, grip force or real liquid. An object is attached to the gripper, and emptying means the right angle at the right place.
- **Tiago has no camera here.** The positions of the objects are known. In Problem 7 a file says what Tiago sees when it looks. An object in another place would need a new station and new arm poses.
- **Tiago reacts only to what we prepared:** an object in the way, a full glass, a dirty place, an object that it cannot pick up, something on the way of a drive. If every setting of another motion fails, the run stops. A grasp misses, or a box appears, only if a start option says so, and every grasp of an object is the same.
- **A handle has no weight.** The program moves the drawer or the door together with the hand. In every state it measures that the handle is still between the fingers, but no force pulls it.
- **Dirt is only a fact in the PDDL.** Kautham knows no dirt, and the sponge stays a few millimetres above the counter, because real contact would count as a collision.
- **The base can also move sideways** in Kautham. A real Tiago with two driven wheels cannot.
- **One robot carries one object at a time.**

## 8. Beyond the minimum

For the supplementary part, the project already has:

- benchmarks for all motions, for different control modes, and for base and arm
- recoveries for failed actions: other planner settings, up to three tries for a grasp, a new way round an obstacle, and a new plan without an object that Tiago cannot pick up
- SubTrees that are shared by nine main trees
- a dishwasher and a fridge that Tiago opens and closes with the same SubTrees, one a drawer and the other a door
- a second kitchen in which one object blocks another, with its own domain and a longer plan
- the same Behavior Trees in both kitchens, and a benchmark of both
- a new plan during the run, when the facts turn out to be wrong
- a robot that looks, corrects its facts, sets itself new goals and plans again, up to four times in one run
- a memory: Tiago plans with what it found in earlier visits, and still checks it
- requests in words, which become a class of the ontology, then a goal, a plan and a tree
- a new task with a tool, wiping the counter
- a benchmark with a second robot, Tiago Dual
- a reliability test of the whole system: 210 complete runs with random trouble, which can be repeated
- trees built from the plan, also for a changed problem
- a live view of plan, tree, beliefs and reasons in the browser, which can also play a saved run
- driving costs measured in Kautham, and a comparison of five search methods
- an extra action, `empty_glass`, with conditions of its own
- ontology knowledge that the PDDL does not have, such as condition, material, mass and the layout of the room, with more objects, reasons in words, and questions in SPARQL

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

Problem 7 with everything that can go wrong in one run:

```bash
./scripts/run_bt_problem7.sh --visualize --delay 0.02 --playback fast --box --slips glass=1,can=2
```

Problem 7 with a memory. Run it twice:

```bash
./scripts/run_bt_problem7.sh --visualize --delay 0.02 --playback fast --memory
```

A request in words. The number of the problem is the kitchen:

```bash
./scripts/run_bt_problem9.sh --visualize --delay 0.02 --playback fast --request "put away everything fragile"
```

The dishwasher, and the same with a cold drink at the end:

```bash
./scripts/run_bt_problem8.sh --visualize --delay 0.02 --playback fast
./scripts/run_bt_problem9.sh --visualize --delay 0.02 --playback fast
```

The live view, in a normal terminal outside the container, then `http://localhost:8765` in the browser:

```bash
python3 scripts/live_view.py
```

The scene, the robot and the example files come from the course repository `kautham_demos`; see the [source inventory](SOURCE_INVENTORY.md).
