# PDDL design

The domain `domain.pddl` describes the sorting task, and Problems 1 to 3 describe three situations. A second domain, `domain_messy.pddl`, adds objects that stand in the way of others. Problems 4 and 5 use it, see [Messy kitchen](#messy-kitchen-problem-4). A third one, `domain_cleaning.pddl`, adds wiping for [Problem 6](#wiping-the-counter-problem-6), and a fourth one, `domain_finding_out.pddl`, adds looking for [Problem 7](#tiago-finds-out-problem-7). A fifth one, `domain_dishwasher.pddl`, adds things that open and close for [Problem 8](#a-used-glass-problem-8), and a sixth one, `domain_serving.pddl`, adds the drink for [Problem 9](#a-cold-drink-problem-9). The seventh, `domain_remembering.pddl`, is for [Problem 7 with a memory](#problem-7-with-a-memory). Fast Downward finds the plans. `scripts/validate_pddl_plan.py` replays every plan independently, and the Behavior Trees execute the plans of all problems.

## Domain

The domain uses STRIPS, typing, equality and action costs. It has three types: `robot`, `movable_object` and `location`.

| Predicates | Meaning |
| --- | --- |
| `robot_at`, `object_at`, `holding`, `hand_empty` | Where the robot and the objects are |
| `connected`, function `distance` | Which drives are possible, and how long they are in cm |
| `recycling_candidate`, `glass_storage_candidate`, `valid_destination` | What kind of object it is, and where it may go. The ontology infers these from material and use |
| `recycling_station`, `glass_storage_station`, `sink_station` | What a place is for |
| `awaiting_classification`, `assigned_destination`, `sorted_at` | How far the sorting of an object is |
| `contains_liquid`, `is_empty` | State of a glass. A can has neither |

| Action | What must be true | What changes |
| --- | --- | --- |
| `classify_for_sorting` | The robot stands at the object with an empty hand, and the object still waits for a decision | The object gets one allowed destination |
| `pick_for_sorting` | Same place, empty hand, destination decided | The object is in the hand |
| `transport_object` | The robot holds the object, and the drive leads to its destination | The robot is there. Costs the distance |
| `return_empty` | Empty hand, and the two places are connected | The robot is there. Costs the distance |
| `recycle_can` | A held recycling candidate at its recycling station | The can is sorted, the hand is empty |
| `empty_glass` | A held glass with liquid at a sink | The glass is empty |
| `store_glass` | A held, empty glass at its storage station | The glass is sorted, the hand is empty |

## Problems and plans

| Problem | What is different | Plan | Steps | Driving |
| --- | --- | --- | ---: | ---: |
| 1 | One can. The basic task | Classify can → pick → transport → recycle | 4 | 2.29 m |
| 2 | A can and a glass with liquid. The planner has to choose the order, and must empty the glass before storing it | Drive to the glass → classify glass → pick → transport → empty → store → drive to the can → classify can → pick → transport → recycle | 11 | 3.67 m |
| 3 | Tiago starts at the recycling station, the glass is already stored, and Tiago has to be back at the can pickup at the end | Drive to the can → classify can → pick → transport → recycle → drive back | 6 | 6.87 m |

The plans are in `pddl/solutions/`. A clean glass in Problem 2 leads to the same plan without `empty_glass`, because that action needs a glass with liquid (`tests/test_pddl_plan.py`).

## Messy kitchen: Problem 4

A plastic bottle stands 12 cm in front of the glass, on the side of the robot. The pose in which Tiago grasps the glass then touches the bottle, so Tiago has to take the bottle away first. The bottle belongs in the recycling tray too.

`domain_messy.pddl` is `domain.pddl` with this:

| New | Meaning |
| --- | --- |
| `(blocks ?front ?behind)` | The arm cannot reach `?behind` as long as `?front` stands there |
| `(reachable ?o)` | Nothing is in the way. Now a precondition of both picks |
| `pick_blocking_object` | The same as `pick_for_sorting`, for an object that blocks another one. Afterwards the other one is reachable |
| `recycle_item` | The new name of `recycle_can`, because it also places the bottle |

Problem 4 is Problem 2 with the bottle. The planner found this by itself:

```text
bottle: drive there, classify, pick_blocking_object, transport, recycle
glass:  drive to the can and on to the glass, classify, pick, transport, empty, store
can:    drive back, classify, pick, transport, recycle
```

| | Problem 2 | The same three objects, nothing blocked | Problem 4 |
| --- | ---: | ---: | ---: |
| Steps | 11 | 16 | 17 |
| Driving | 3.67 m | 8.54 m | 9.36 m |
| First object | Glass | Glass | **Bottle** |

The middle column is a changed copy of Problem 4 in which the glass is reachable. It separates the two effects: a third object costs five steps and 4.87 m, and the blocked glass changes the order and costs one more step and 0.82 m. That extra step is an empty drive that passes the can station, because recycling → can pickup → glass pickup is 9 cm shorter in the measured distances than the direct drive (see below).

**Why an action of its own?** In STRIPS an action always has the same effects. "The glass becomes reachable" is only true if the picked object blocked it, so this needs either a second action or conditional effects. The landmark-cut search does not support conditional effects. An object that blocks two others would need a further action; our kitchen does not have that case.

For the robot both picks are the same work, so they share one SubTree. A test checks that Problem 4 needs no SubTree that Problem 2 does not have.

## A wrong belief: Problem 5

The kitchen is the one of Problem 4, but the facts are wrong: `(reachable glass_1)` instead of `(blocks bottle_1 glass_1)`. The saved plan has 16 steps and starts with the glass. It is a correct plan for the facts, and it does not work in the kitchen.

Tiago notices this at the glass, corrects the two facts and plans again from there. The first plan was followed for three steps. [BT_ARCHITECTURE.md](BT_ARCHITECTURE.md#a-new-plan-during-the-run) explains how.

| | Steps | Driving |
| --- | ---: | ---: |
| First plan, for the wrong facts | 16 | 8.54 m |
| Done of it until the surprise | 3 | 0.51 m |
| New plan, from the glass station | 15 | 9.13 m |
| Problem 5 in total | 18 | 9.64 m |
| Problem 4, with the right facts from the start | 17 | 9.36 m |

`validate_pddl_plan.py` can apply only the first steps of a plan and give the facts after them. A test checks that the facts of Problem 5 become exactly those of Problem 4 after the correction.

## Wiping the counter: Problem 6

After the objects are gone, Tiago wipes the places of the can and the glass with a sponge. `domain_cleaning.pddl` is `domain_messy.pddl` with this:

| New | Meaning |
| --- | --- |
| Type `tool` | The sponge. It is not a `movable_object`, because it is not sorted and has no destination |
| `(dirty ?l)`, `(clean ?l)` | State of a place on the counter |
| `(place_empty ?l)` | The object of this place was taken away. Both picks now have this effect |
| `(tool_at ?t ?l)`, `(holding_tool ?r ?t)`, `(tool_place ?l)` | Where the sponge is and where it belongs |

| Action | What must be true | What changes |
| --- | --- | --- |
| `take_sponge` | The robot stands at the sponge with an empty hand | The sponge is in the hand |
| `carry_sponge` | The robot holds the sponge | The robot is there. Costs the distance |
| `wipe_place` | The robot stands at a dirty and empty place with the sponge | The place is clean |
| `put_back_sponge` | The robot holds the sponge at its place | The sponge is back, the hand is empty |

Problem 6 is Problem 4 with three more goals: both places are clean, and the sponge is back. The plan has 25 steps and 12.62 m of driving:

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

**The order is not written anywhere.** `wipe_place` needs an empty place, and the hand can hold the sponge or an object, not both. From this and the distances the planner finds that it is best to sort everything first, and to fetch the sponge only once.

The sponge has actions of its own for picking and carrying, although the arm does the same as with the can. `transport_object` needs an assigned destination, and a tool has none.

## Tiago finds out: Problem 7

In Problems 1 to 6 the facts and the goals are given. In Problem 7 Tiago shall sort the three objects and look at the places of the can and the glass, but it does not know the kitchen:

| About | What the problem file says | What Tiago may find |
| --- | --- | --- |
| The way to the glass | `(reachable glass_1)`, which is wrong | The bottle blocks it |
| The glass | `(is_empty glass_1)`, only assumed | It holds liquid |
| The two places | Nothing: neither `dirty` nor `clean` | They are dirty or clean |

`domain_finding_out.pddl` is `domain_cleaning.pddl` with this:

| New | Meaning |
| --- | --- |
| `look_into_glass` | The robot stands at the glass with an empty hand. Afterwards `(contents_seen ?o)` holds, and `store_glass` needs that |
| `look_at_place` | The robot stands at a place whose object is gone. Afterwards `(place_seen ?l)` holds |

**A plan cannot say what Tiago will see.** Classical planning needs facts that are known and actions with one result. So the plan assumes the best: the glass is as the facts say, and the places are clean. The planner decides when Tiago looks. It puts both looks where Tiago stands anyway, so they cost no extra drive:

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

These 18 steps and 8.29 m are a correct plan for the facts, and they never work as they are, because the bottle is in the way.

**What follows from a surprise.** Tiago corrects the facts and plans again from there:

| Tiago finds | Facts | Goals | The new plan |
| --- | --- | --- | --- |
| The bottle blocks the glass | `reachable` becomes `blocks` | The same | Takes the bottle first |
| The glass is full | `is_empty` becomes `contains_liquid` | The same | Has `empty_glass` |
| A place is dirty | `dirty` is new | **New:** the place is clean, and the sponge is back | Has the four sponge actions |
| A place is clean, or the glass is empty | `clean` is new, or nothing | The same | No new plan needed |

The third row is the only place in the project where Tiago sets itself a goal. Nobody asked it to clean.

**What it costs not to know.** There are eight kitchens of this kind. Two of them have a file in `config/kitchens/`, called `dirty` and `clean`. The last column is the plan if all facts were known from the start:

| Glass | Its place | Place of the can | New plans | Steps | Driving | All known |
| --- | --- | --- | ---: | ---: | ---: | ---: |
| Full | Dirty | Dirty | 4 | 32 | 14.34 m | 12.62 m |
| **Full** | **Dirty** | **Clean** (`dirty`) | 3 | 27 | 13.44 m | 11.57 m |
| Full | Clean | Dirty | 3 | 26 | 11.74 m | 11.44 m |
| Full | Clean | Clean | 2 | 21 | 10.84 m | 9.11 m |
| Empty | Dirty | Dirty | 3 | 31 | 14.34 m | 12.62 m |
| Empty | Dirty | Clean | 2 | 26 | 13.44 m | 11.57 m |
| Empty | Clean | Dirty | 2 | 25 | 11.74 m | 11.44 m |
| **Empty** | **Clean** | **Clean** (`clean`) | 1 | 20 | 10.84 m | 9.11 m |

Each new plan is the shortest one for what Tiago knows at that moment. The whole way is not: Tiago drives to the glass before it knows about the bottle, and with two dirty places it fetches the sponge twice, because it cannot know that the second one is dirty too. A test plays all eight kitchens through with the real planner (`tests/test_finding_out.py`).

**It always ends.** Every new plan needs a new finding. A wrong fact is corrected once, and each thing is looked at once.

### Problem 7 with a memory

With `--memory` Tiago corrects the facts before the first plan, with what it found in earlier visits. `domain_remembering.pddl` is `domain_finding_out.pddl` with one more condition: `wipe_place` needs `(place_seen ?at)`. A memory may be wrong, so Tiago looks before it wipes. With the right memory it needs no new plan and drives the distance in the last column of the table. See [MEMORY.md](MEMORY.md).

## Goals from a request

With `--request "WORDS"` the goal of a problem is replaced, and the facts stay. Each object that was asked for gives `(sorted_at OBJECT PLACE)` with the place that the ontology inferred. A place to wipe gives `(clean PLACE)`, or `(place_seen PLACE)` if nobody knows yet whether it is dirty, and the sponge has to be back. Two goals are always added: what was closed is closed again, and the hand is empty. Without the last one, a plan to look at the place of the glass could end with the glass in the hand. See [REQUESTS.md](REQUESTS.md).

## A used glass: Problem 8

`domain_dishwasher.pddl` is the basic domain with the type `appliance` and the actions `open_appliance`, `close_appliance` and `load_dishwasher`. The goal also says that the dishwasher is closed at the end. The plan has 15 steps and 4.02 m. The dishwasher is opened first, because opening needs an empty hand. All conditions and the plan are in [APPLIANCES.md](APPLIANCES.md#the-plan).

`store_glass` and the blue tray are not in this domain, because nothing in Problem 8 goes there.

## A cold drink: Problem 9

`domain_serving.pddl` adds `take_out_drink` and `serve_drink`. `pick_for_sorting` needs a `counter_place` here. Without this condition the planner takes the drink through the closed door. The plan is in [APPLIANCES.md](APPLIANCES.md#the-plan-with-the-drink).

## Driving costs

Tiago can drive between all stations in both directions. `scripts/measure_drives.py` planned every drive in Kautham, ten times in each direction, with the first base setting of the Behavior Trees. The distance is the median length of the usable paths, over both directions.

| Drive | Distance | Shortest and longest path | Straight line |
| --- | ---: | ---: | ---: |
| Can pickup ↔ glass pickup | 51 cm | 45 to 62 cm | 45 cm |
| Can pickup ↔ glass storage | 59 cm | 54 to 69 cm | 54 cm |
| Glass pickup ↔ glass storage | 28 cm | 20 to 43 cm | 16 cm |
| Can pickup ↔ recycling | 229 cm | 201 to 306 cm | 181 cm |
| Glass pickup ↔ recycling | 289 cm | 255 to 417 cm | 202 cm |
| Glass storage ↔ recycling | 328 cm | 295 to 380 cm | 218 cm |
| Bottle pickup ↔ can pickup | 49 cm | 40 to 59 cm | 40 cm |
| Bottle pickup ↔ glass pickup | 26 cm | 20 to 36 cm | 20 cm |
| Bottle pickup ↔ glass storage | 26 cm | 17 to 33 cm | 17 cm |
| Bottle pickup ↔ recycling | 291 cm | 247 to 337 cm | 212 cm |
| Sponge ↔ can pickup | 45 cm | 35 to 53 cm | 35 cm |
| Sponge ↔ glass pickup | 83 cm | 78 to 92 cm | 78 cm |
| Sponge ↔ bottle pickup | 79 cm | 75 to 90 cm | 75 cm |
| Sponge ↔ glass storage | 94 cm | 89 to 106 cm | 89 cm |
| Sponge ↔ recycling | 172 cm | 160 to 222 cm | 156 cm |

Of the 120 paths between the first four stations 118 were usable, 78 of the 80 paths from and to the bottle, and all 100 paths from and to the sponge. The others touched the kitchen and were refused, as they would be during the task. The single paths are in `benchmarking/drive_lengths.csv`, `drive_lengths_bottle.csv` and `drive_lengths_sponge.csv`.

The paths are longer than the straight line, because Tiago drives around the furniture and because the motion planner takes the first path that it finds. This also makes the medians uncertain by some centimetres. For example, recycling → can pickup → glass pickup adds up to 280 cm, a little less than the 289 cm of the direct drive. The plans of Problems 1 to 3 do not depend on such small differences. In other situations the planner may stop on the way because of it. Problems 4, 6 and 7 do so between the recycling station and the glass: in Problem 6 Tiago passes the sponge on this way and takes it only later.

## Who decides the order in Problem 2?

The planner, by comparing the driving distance. Both orders solve the problem:

| Goal of the search | Order | Steps | Driving |
| --- | --- | ---: | ---: |
| Fewest steps | Can first | 10 | 5.46 m |
| Shortest drive (used) | Glass first | 11 | 3.67 m |

Glass first needs one more step, because Tiago first has to drive to the glass. But it avoids the long empty drive from the recycling station back to the glass, and saves 33% of the driving. With straight lines instead of measured paths, glass first is shorter as well (2.96 m against 3.99 m).

The decision is made before Tiago starts moving. The robot does not change the order during the run.

## Comparison of search methods

`plan_tasks.py --compare` solves Problem 2 and two larger problems with five search methods of Fast Downward. The larger ones have two cans and two glasses, and five of each. They only compare the planners. The kitchen scene has one can and one glass, so the robot never executes them.

| Search | Problem 2: driving, states | Four objects | Ten objects | Time, ten objects |
| --- | ---: | ---: | ---: | ---: |
| A\*, no estimate (`blind`) | 3.67 m, 39 | 8.81 m, 549 | 24.23 m, 726,983 | 1.01 s |
| A\*, `hmax` | 3.67 m, 25 | 8.81 m, 491 | 24.23 m, 725,088 | 2.19 s |
| A\*, landmark-cut (`lmcut`), **used** | 3.67 m, 19 | 8.81 m, 475 | 24.23 m, 724,988 | 6.25 s |
| Greedy, `ff` | 5.46 m, 27 | 10.60 m, 209 | 26.02 m, 58,585 | 0.35 s |
| Lazy greedy, `ff` | 5.46 m, 33 | 11.71 m, 256 | 30.46 m, 78,431 | 0.38 s |

Each cell shows the length of the drive and the number of states that the search visited. Measured with Fast Downward 24.06.1 in the course image. The time is the median of five runs of the search alone, without the translation of the PDDL files. Problem 2 and four objects take less than 0.01 s with every method. All numbers are in `benchmarking/planner_comparison.csv`.

- **The three A\* searches always find the shortest drive.** The greedy searches do not: in Problem 2 both choose can first, with 49% more driving.
- **Greedy search visits far fewer states**, about 12 times fewer with ten objects, and takes about a third of the time of the fastest A\* search.
- **A better estimate does not help here.** Landmark-cut is the most careful estimate, but it visits almost as many states as search without any estimate, and needs more time for each. Only driving has a cost, and the estimates do not see that Tiago has to come back for the next object.
- **Our choice is A\* with landmark-cut.** It guarantees the shortest drive, visits the fewest states of the three, and needs under 0.01 s for our problems. For ten objects A\* without an estimate would be the better choice.

## Design choices

- **Classifying is an action of its own.** The sorting decision is visible in the plan and in the Behavior Tree, instead of being hidden in the goal. Picking needs a destination, so nothing is picked up without a reason.
- **`recycle_can` and `store_glass` instead of one `place`.** Both check what kind of object it is and what the place is for. A can in the glass storage is impossible, also in a wrong plan.
- **Only driving has a cost.** Every object needs the same handling steps in either order, so only the driving can differ. One unit for everything also avoids an invented exchange rate between metres and grasps.
- **`connected` and `distance` are both kept.** `connected` says which drives are possible, `distance` how long they are. A blocked drive can be removed without touching the costs.
- **Classifying and picking do not need a connection.** They happen at one place. Until 30 December both also required `connected`, which has nothing to do with them.
- **Positive facts only.** Instead of "not empty" the domain has `contains_liquid` and `is_empty`. This keeps the domain in STRIPS. The replay script checks that a glass has exactly one of them.
- **The storage place is also the sink station**, because Tiago reaches both the right basin and the blue tray from there. So emptying needs no extra drive.

Limits: one robot carries one object at a time, drives have a length but no duration, and the planner does not know about collisions. Kautham checks those during the execution.

## Reproduction

In the course container (see [local testing](LOCAL_TESTING_WSL.md)):

```bash
python3 scripts/plan_tasks.py
python3 scripts/plan_tasks.py 2 --fewest-steps
python3 scripts/plan_tasks.py --compare
```

The first command solves all problems and compares the result with the saved plans. `--save` replaces the saved files. After a new plan run `scripts/build_tree.py`, and after a change of a problem file also `scripts/build_ontology.py`.

Outside the container, build [Fast Downward](https://github.com/aibasel/downward/blob/main/BUILD.md) and set `FAST_DOWNWARD` to its `fast-downward.py`. Versions 24.06.1 and 26.6 find the same plans for Problems 1 to 3.

New distances need a running Kautham server. The measurement takes about three minutes, in a second terminal:

```bash
source /opt/ros/jazzy/setup.bash && source /opt/roboticsIII_ws/install/setup.bash
python3 scripts/measure_drives.py --output new_drives.csv
```

The replay script supports the part of PDDL that this project uses, and refuses anything else. It checks argument types, every precondition, that the robot and each object are in one place, that the hand holds at most one object, that each object has one sorting status, the goal, and that the cost under the plan is right. It is a check written for this project, not the general tool VAL, and it does not check geometry.
