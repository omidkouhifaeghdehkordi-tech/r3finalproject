# Write-up for the final report

Status on 2 January 2027. This is material for the final report, not the final report itself. [REPORT.md](REPORT.md) describes the whole project in short. This page adds what is not there:

- [Part 1](#part-1-problem-7-in-full): Problem 7, "Tiago finds out by itself", with every detail.
- [Part 2](#part-2-where-everything-is): where the details, pictures and results of all other parts are.
- [Part 3](#part-3-what-changed-after-finds-out): the four improvements after branch `finds-out`.
- [Part 4](#part-4-how-often-does-it-work): 210 complete runs with random trouble.
- [Part 5](#part-5-the-dishwasher-problem-8): the dishwasher.
- [Part 6](#part-6-a-cold-drink-problem-9): the cold drink.
- [Part 7](#part-7-the-live-view): the live view.
- [Part 8](#part-8-tiago-remembers): the memory.
- [Part 9](#part-9-requests-in-words): requests in words.
- [Still open](#still-open).

Only for our preparation, and not for the final report: the spoken text in 1.1, the questions in 1.14 and 3.6, everything from Part 4 on, and the open points.

## Part 1: Problem 7 in full

### 1.1 In short

Tiago tidies a kitchen that it does not fully know. It looks while it works, corrects its facts, sets itself new goals and plans again. The same start leads to different behaviour in different kitchens.

**To say it aloud, about 40 seconds:** "In Problems 1 to 6 we tell the robot the facts and the goals. A real robot does not know everything. In Problem 7, Tiago assumes that the glass is empty and nothing is in the way. Then it looks. If the glass is full, it plans to empty it. If the bottle blocks the glass, it takes the bottle first. If a place is dirty, it gives itself the goal to clean it. We start it the same way in two different kitchens, and it behaves differently. Nobody programmed those two behaviours: they come from the facts and the planner."

### 1.2 The aim

The aim is decision making, not new motions. A classical planner needs all facts before it starts. Problem 7 joins planning and acting in a loop: plan, act, look, correct, plan again.

| | Problems 1 to 4 and 6 | Problem 5 | Problem 7 |
| --- | --- | --- | --- |
| Facts | All given and right | One is wrong | One is wrong, one is only assumed, two are missing |
| Goals | Given | Given | Given, and Tiago adds its own |
| New plans in one run | None | One | One to four |

### 1.3 What Tiago does not know

| About | What the problem file says | What is possible |
| --- | --- | --- |
| The way to the glass | `(reachable glass_1)`. This is always wrong | The bottle stands in front of the glass |
| The glass | `(is_empty glass_1)`. Only assumed | Full or empty |
| The place of the glass | Nothing | Dirty or clean |
| The place of the can | Nothing | Dirty or clean |

So there are 2 × 2 × 2 = 8 possible kitchens. Two of them have a file in `scenarios/kitchen_sorting/config/kitchens/`:

| File | Glass | Place of the glass | Place of the can |
| --- | --- | --- | --- |
| `dirty.xml` | Full | Dirty | Clean |
| `clean.xml` | Empty | Clean | Clean |

The given goals are: the can and the bottle are in the recycling tray, the glass is in the glass tray, and Tiago has looked at both places. Nothing in the goals asks for cleaning.

### 1.4 PDDL

`domain_finding_out.pddl` is `domain_cleaning.pddl` with two predicates and two actions more. It has 26 predicates and 4 types.

```text
(:action look_into_glass
  :parameters (?r - robot ?o - movable_object ?at - location)
  :precondition (and (robot_at ?r ?at) (object_at ?o ?at) (hand_empty ?r)
                     (glass_storage_candidate ?o))
  :effect (contents_seen ?o))

(:action look_at_place
  :parameters (?r - robot ?at - location)
  :precondition (and (robot_at ?r ?at) (place_empty ?at))
  :effect (place_seen ?at))
```

- `store_glass` also needs `(contents_seen ?o)`. So no plan can store a glass that Tiago has not looked into.
- A place can only be seen when its object is gone.
- Looking costs nothing, because only driving has a cost. The planner puts both looks where Tiago stands anyway.
- The effect says only **that** Tiago has looked. **What** it sees cannot be in the plan, because a classical action has one fixed result.

### 1.5 The plans

All plans are from Fast Downward with `astar(lmcut())`, so each one has the shortest drive for the facts that Tiago has at that moment.

**The first plan, the same in every kitchen.** 18 steps, 8.29 m:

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

It is correct for the facts, and it never works as it is, because the bottle is in the way.

**Dirty kitchen.** Tiago makes three new plans:

| Plan | Why | Steps | Length | Done until the next surprise |
| --- | --- | ---: | ---: | --- |
| First | | 18 | 8.29 m | Steps 1 to 8, 4.84 m. The look into the glass is the surprise |
| New plan 1 | The glass is full | 11 | 3.45 m | Step 1, no drive. Tiago cannot reach the glass |
| New plan 2 | The bottle is in the way | 12 | 6.00 m | Steps 1 to 9, 5.72 m. The place of the glass is dirty |
| New plan 3 | A new goal: clean this place | 9 | 2.88 m | All |
| **Done** | | **27** | **13.44 m** | |

New plan 1 now has `empty_glass`. Tiago still believes that it can reach the glass:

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

**Clean kitchen.** Tiago makes one new plan:

| Plan | Why | Steps | Length | Done until the next surprise |
| --- | --- | ---: | ---: | --- |
| First | | 18 | 8.29 m | Steps 1 to 9, 4.84 m. Tiago cannot reach the glass |
| New plan 1 | The bottle is in the way | 11 | 6.00 m | All |
| **Done** | | **20** | **10.84 m** | |

There is no `empty_glass` and no sponge:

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

The lengths are sums of the driving costs in the PDDL problem. These costs are medians of paths that were planned in Kautham ([Driving costs](PDDL_DESIGN.md#driving-costs)). They are not the measured length of one run.

### 1.6 From a finding to a new plan

| Tiago finds | Fact removed | Fact added | New goal |
| --- | --- | --- | --- |
| The bottle blocks the glass | `(reachable glass_1)` | `(blocks bottle_1 glass_1)` | None |
| The glass is full | `(is_empty glass_1)` | `(contains_liquid glass_1)` | None |
| The glass is empty | None | None | None. No surprise |
| A place is dirty | None | `(dirty place)` | `(clean place)` and `(tool_at sponge_1 sponge_area)` |
| A place is clean | None | `(clean place)` | None. No surprise |

The steps, with the code that does them:

1. A look or a reach check finds something. `finding_out.py`, class `Findings`, keeps it and decides whether it is a surprise.
2. The SubTree fails because of the surprise, and with it the sequence of the plan.
3. The condition `FoundSurprise` is true, so the second branch of the main tree starts. After any other failure it is false, and the run ends.
4. `PlanAgain` calls `plan_again` in `bt_stage_server.py`. It follows the PDDL facts along the finished steps and applies the corrections.
5. It writes a new problem file with the facts of this moment and the goals, old and new.
6. `build_tree.py` runs Fast Downward and builds a new main tree. `validate_pddl_plan.py` checks the plan independently.
7. `RunNewPlan` in `bt_runtime/main.cpp` loads the new tree and ticks it inside the running one.

Nothing that is done is done again. Kautham, the scene and the server stay open. The files of the last run are in `build/new_plans/`.

**Steps 4 to 6 take about 0.2 s.** Over the 23 new plans of nine runs without graphics, the median was 0.20 s and the longest 1.0 s, measured in the course environment and not on the laptop. In RViz, Tiago waits four seconds more, so that one can read the reason.

**It always ends.** Each new plan needs a new finding. A wrong fact is corrected once, and each thing is looked at once. The program refuses to correct the same fact twice.

### 1.7 The Behavior Trees

Each look is one SubTree in `sorting_subtrees.xml`:

```text
LookAtPlaceTask
└── Sequence
    ├── Fallback
    │   ├── WasSeen               already looked? then nothing to do
    │   └── Sequence
    │       ├── conditions        Tiago stands there, and the place is empty
    │       └── LookAtPlace       see, correct the own facts, say it
    └── Inverter
        └── FoundSurprise         the plan was wrong: this SubTree fails
```

The main tree has two branches. Every new tree has them too, so the trees sit inside each other:

```text
KitchenSortingProblem7      looks into the glass: full
└── NewPlan1                cannot reach the glass: the bottle is in the way
    └── NewPlan2            looks at the place of the glass: dirty
        └── NewPlan3        stores the glass, cleans the place, goal reached
```

- `build_tree.py` writes all main trees from the plans. Nobody writes them by hand.
- A new plan may start with an empty hand or with an object in the hand, but never in the middle of an action.
- `VerifyGoal` at the end checks the given goals and the new ones. It also compares the result with the kitchen file: nothing may still be dirty, and the glass must be empty.
- Problem 5 uses the same mechanism. Its condition was called `WayIsBlocked` and is now `FoundSurprise`.

### 1.8 How Tiago sees

| What | How |
| --- | --- |
| The bottle in the way | Kautham checks whether the open hand would touch something at the grasp pose. It names the object that is touched. The robot does not move for this |
| Liquid in the glass, dirt on a place | A file in `config/kitchens/` says it. The server reads one line when Tiago looks at that thing |

This is a simplification. The project has no camera, and Kautham knows neither liquid nor dirt. The course page accepts such simplifications if the report states and explains them. A real camera could take the place of the file. The class `Kitchen` in `finding_out.py` is the only one that reads it.

In RViz the brown spots are visible from the start. They are for the person who watches. Tiago does not use them.

### 1.9 Motion planning and ontology

**Motion planning:** Problem 7 has no new motion. Picking, driving, emptying, storing and wiping are those of Problems 4 to 6, with the same planners and settings from the benchmarks.

**Ontology:** `problem_07_initial.owl` describes what Tiago believes at the start: 46 facts are stated, 7 are inferred, and 30 distances match the PDDL. The classes `InspectedGlass` and `InspectedPlace` stand for the two new predicates. No file states them, because at the start Tiago has not looked at anything.

Here PDDL and OWL differ: for a planner a missing fact is false, for OWL it is unknown. Nothing is stated about dirt, and unknown is what is meant.

### 1.10 Results

**All eight kitchens.** Each one ran on the simulated robot in Kautham, and a unit test plays all eight through with the real planner. Both agree on the number of new plans.

| Glass | Its place | Place of the can | New plans | Steps done | Driving | If all were known |
| --- | --- | --- | ---: | ---: | ---: | ---: |
| Full | Dirty | Dirty | 4 | 32 | 14.34 m | 12.62 m |
| **Full** | **Dirty** | **Clean** (`dirty`) | 3 | 27 | 13.44 m | 11.57 m |
| Full | Clean | Dirty | 3 | 26 | 11.74 m | 11.44 m |
| Full | Clean | Clean | 2 | 21 | 10.84 m | 9.11 m |
| Empty | Dirty | Dirty | 3 | 31 | 14.34 m | 12.62 m |
| Empty | Dirty | Clean | 2 | 26 | 13.44 m | 11.57 m |
| Empty | Clean | Dirty | 2 | 25 | 11.74 m | 11.44 m |
| **Empty** | **Clean** | **Clean** (`clean`) | 1 | 20 | 10.84 m | 9.11 m |

**What the table shows:**

- The number of new plans is one for the bottle, one for a full glass, and one for each dirty place.
- Not knowing costs 0.30 to 1.87 m of driving. In the dirty kitchen it is 1.87 m, or 16%.
- In the clean kitchen the bottle is the only surprise, and it alone costs 1.73 m: Tiago drives to the glass before it knows that the bottle is in the way.
- With two dirty places Tiago fetches the sponge twice. After the first one it cannot know that the second one is dirty too.

**Runs:**

| Where | What | Result |
| --- | --- | --- |
| Course environment, without graphics, fast | All eight kitchens | BT SUCCESS in all eight, 50 to 112 s |
| Course environment, RViz, fast | Dirty kitchen | BT SUCCESS in 256 s |
| Fresh clone as a normal user | Problems 1 to 7 | BT SUCCESS in all seven |
| **Windows laptop, RViz, fast** | **Dirty and clean kitchen** | **Both worked** |
| Unit tests | 57, of which 7 are about finding out | All passed |
| Wrong kitchen name, or a kitchen for another problem | | Refused before anything moves |

![Glass full, bottle in the way, new plan; place dirty, emptying, wiping](evidence/behavior_trees/problem_07/rviz_finding_out.png)

What Tiago said in the dirty kitchen:

```text
I look at the place of the can: it is clean. I do not have to clean it.
I look into the drinking glass: it is full. I have to empty it before I store it.
I corrected my facts and made a new plan with 11 steps: first the drinking glass, then the bottle.
I cannot reach the drinking glass, because the bottle is in the way.
I corrected my facts and made a new plan with 12 steps: first the bottle, then the drinking glass.
I look at the place of the drinking glass: it is dirty. I set myself a new goal: to clean it.
I corrected my facts and made a new plan with 9 steps: first the drinking glass, then I clean the place of the drinking glass.
```

And in the clean one:

```text
I look at the place of the can: it is clean. I do not have to clean it.
I look into the drinking glass: it is empty, as I thought.
I cannot reach the drinking glass, because the bottle is in the way.
I corrected my facts and made a new plan with 11 steps: first the bottle, then the drinking glass.
I look at the place of the drinking glass: it is clean. I do not have to clean it.
```

### 1.11 Design choices

| Choice | Why | What else was possible |
| --- | --- | --- |
| Assume the best, then correct | Works with Fast Downward and the domains that we already had | A planner for unknown facts. It would need another planner and another kind of domain |
| Look only where Tiago works anyway | Costs no extra drive | Look at everything first, then plan once. This needs extra drives, and the place under an object cannot be seen before the object is gone |
| One mechanism for all surprises | Each finding only changes facts and goals. The planner does the rest | One recovery branch per surprise. The tree would grow with every new kind |
| The new tree runs inside the old one | Kautham, the scene and the finished work stay | Start again from the beginning |
| A dirty place is a goal, not a fixed reaction | The planner decides when to clean, and can combine it with the other work | Always clean at once. Tiago would need a free hand for it |

### 1.12 Limits

- **No camera.** See [1.8](#18-how-tiago-sees).
- **Tiago reacts only to facts that turn out to be wrong.** A failed grasp is repeated since part B1, see [BT_ARCHITECTURE.md](BT_ARCHITECTURE.md#a-grasp-that-misses). If every setting of another motion fails, the run stops.
- **The whole way is not the shortest one.** Only each single plan is.
- **Tiago looks only at what the plan tells it to:** one glass and two places. It does not notice other changes.
- **The positions of all objects are known.**

### 1.13 What it adds to the requirements

Problems 1 to 6 already cover the expected parts. Problem 7 adds to the supplementary part:

| Course page, supplementary | Problem 7 |
| --- | --- |
| Different domain files with variations | A fourth domain with two new actions and one more precondition |
| Different initial states leading to different solutions | What Tiago finds changes the plan |
| Complex Behavior Tree structures | Trees that are built during the run and run inside each other, up to four deep |
| Reusable and modular SubTrees | It reuses the SubTrees for picking, driving, emptying, storing and wiping |
| The same BT in different scenarios, showing the differences | One tree, two kitchens, two behaviours |
| BTs with recoveries for failed actions | If the bottle blocks the glass, the pick SubTree fails, and the tree recovers with a new plan |

**Oriol's feedback** on the earlier proposal was that Move, Pick and Place come from the course examples and have to be extended, for example with new actions and their own SubTrees, and that the sorting should be explicit. The main answers are `empty_glass` in Problem 2 and wiping in Problem 6, because these are new motions. `classify_for_sorting` and the ontology make the sorting explicit. Problem 7 adds two actions that are not pick and place, and Tiago decides when emptying and wiping are needed.

### 1.14 Questions that may come

| Question | Answer |
| --- | --- |
| Why does the plan not include all cases? | Our planner needs known facts, and an action has one result. So the plan assumes the best, and Tiago corrects it |
| Is this not just Problem 5 again? | Problem 5 has one surprise and fixed goals. Problem 7 has up to four surprises, actions for looking, and goals that Tiago sets itself |
| Did you program the two behaviours? | No. Both kitchens use the same tree and the same first plan. The differences come from the facts and the planner |
| How does Tiago see the dirt? | It does not. A file says it, because there is no camera. Only the bottle is found by a check in Kautham |
| Can it plan again forever? | No. Each new plan needs a new finding, and each thing is looked at once. In our kitchens four is the most |
| What does not knowing cost? | In the dirty kitchen 13.44 m of driving instead of 11.57 m |
| How long does a new plan take? | About 0.2 s, with Fast Downward, the check and the new tree |
| What if something else goes wrong? | Planning of a motion is tried again with other settings. If all fail, the run stops with the reason |

### 1.15 Files and commands

| File | Content |
| --- | --- |
| `scenarios/kitchen_sorting/pddl/domain_finding_out.pddl` | The domain |
| `scenarios/kitchen_sorting/pddl/problem_07_finding_out.pddl` | What Tiago believes at the start |
| `scenarios/kitchen_sorting/pddl/solutions/problem_07_plan.txt` | The first plan |
| `scenarios/kitchen_sorting/BTs/problem_07_finding_out.xml` | The main tree, built from the plan |
| `scenarios/kitchen_sorting/BTs/sorting_subtrees.xml` | `LookIntoGlassTask`, `LookAtPlaceTask` and all other SubTrees |
| `scenarios/kitchen_sorting/config/problem_07_tampconfig.xml` | The settings |
| `scenarios/kitchen_sorting/config/kitchens/` | What is really there |
| `scripts/finding_out.py` | What a finding does to facts and goals |
| `scripts/bt_stage_server.py` | Looking, planning again, checking the goal |
| `scripts/bt_runtime/main.cpp` | `RunNewPlan` and the conditions |
| `ontologies/problem_07_initial.owl` | The same start in the ontology |
| `tests/test_finding_out.py` | The tests, with all eight kitchens |
| `docs/evidence/behavior_trees/problem_07/` | Picture and logs of both kitchens |

With the Kautham server running in another terminal:

```bash
./scripts/run_bt_problem7.sh --visualize --delay 0.02 --playback fast --kitchen dirty
./scripts/run_bt_problem7.sh --visualize --delay 0.02 --playback fast --kitchen clean
```

Another kitchen needs a copy of `dirty.xml` with other words, and its path after `--kitchen`. [LOCAL_TESTING_WSL.md](LOCAL_TESTING_WSL.md#10-messy-kitchen-new-plan-wiping-and-finding-out) explains the test step by step.

## Part 2: where everything is

### 2.1 What the course page asks for

| Part of the report | In `REPORT.md` | All details | Evidence |
| --- | --- | --- | --- |
| Scenario | [Section 1](REPORT.md#1-scenario) | [SCENARIO_DESIGN.md](SCENARIO_DESIGN.md) | [Messy kitchen in RViz](evidence/behavior_trees/problem_04/rviz_messy_kitchen.png) |
| Tasks, actions, goals | [Section 2](REPORT.md#2-tasks-actions-and-goals) | [PDDL_DESIGN.md](PDDL_DESIGN.md) | |
| PDDL with the solutions | [Section 3](REPORT.md#3-task-planning) | [PDDL_DESIGN.md](PDDL_DESIGN.md) | `scenarios/kitchen_sorting/pddl/solutions/`, `benchmarking/planner_comparison.csv` |
| Motion planning and benchmarks | [Section 4](REPORT.md#4-motion-planning) | [BENCHMARK_RESULTS.md](BENCHMARK_RESULTS.md), [CONTROL_MODES.md](CONTROL_MODES.md) | `benchmarking/`, `docs/evidence/kautham/` |
| TAMP with Behavior Trees | [Section 5](REPORT.md#5-task-and-motion-planning-with-behavior-trees) | [BT_ARCHITECTURE.md](BT_ARCHITECTURE.md), [PDDL_TO_BT_MAPPING.md](PDDL_TO_BT_MAPPING.md) | `docs/evidence/behavior_trees/` |
| Ontology and reasoning | [Section 6](REPORT.md#6-ontology) | [ONTOLOGY_DESIGN.md](ONTOLOGY_DESIGN.md), [ONTOLOGY_REASONING_TESTS.md](ONTOLOGY_REASONING_TESTS.md) | `docs/evidence/ontology/` |
| Limits and simplifications | [Section 7](REPORT.md#7-limits) | The design documents above | |
| Supplementary tasks | [Section 8](REPORT.md#8-beyond-the-minimum) | [REQUIREMENTS_MATRIX.md](REQUIREMENTS_MATRIX.md) | [VALIDATION_LOG.md](VALIDATION_LOG.md) |

### 2.2 The problems

| Problem | Shows | First plan | Driving | Ran on the laptop |
| --- | --- | ---: | ---: | --- |
| 1 · Single can | The basic task | 4 steps | 2.29 m | Yes, without graphics |
| 2 · Mixed sorting | The planner chooses the order; emptying the glass | 11 steps | 3.67 m | Yes, in RViz, also with a clean glass and with missed grasps |
| 3 · Alternative start | Another start and another goal | 6 steps | 6.87 m | Yes, in RViz, also with the box |
| 4 · Messy kitchen | One object blocks another | 17 steps | 9.36 m | Yes, in RViz |
| 5 · Wrong belief | A new plan during the run | 16 steps | 8.54 m | Yes, in RViz |
| 6 · Wipe the counter | A tool, and a task that is not pick and place | 25 steps | 12.62 m | Yes, in RViz |
| 7 · Tiago finds out | Looking, own goals, several new plans | 18 steps | 8.29 m | Yes, in RViz, both kitchens, also with missed grasps and the box together |
| 8 · Dishwasher | Something that opens and closes; the planner finds out what has to be open before | 15 steps | 4.02 m | Yes, in RViz |
| 9 · Cold drink | The same SubTrees for a drawer and a door; two cans that belong in different places | 24 steps | 7.54 m | Yes, in RViz |

Only in the course environment, not on the laptop: the full benchmarks (the quick versions ran there), the benchmarks of the messy kitchen and of Tiago Dual, the Kautham query with the bottle, all 210 runs of the reliability test (seven ran there), and Problems 8 and 9 with missed grasps or the box.

## Part 3: what changed after `finds-out`

### 3.1 In short

| | `finds-out` | Now | Branch |
| --- | --- | --- | --- |
| A grasp misses | The run ends with FAILURE | Up to three tries. Then Tiago leaves the object, plans again for the others and asks for help | `failed-grasp` |
| The ontology knows | Kind, material, condition and destination of each object | Also where it is, what is fragile and what is too heavy. Five questions with answers | `ontology-queries` |
| RRT* | Not measured | 500 trials against RRTConnect | `rrt-star` |
| Something appears on the way | The run ends with FAILURE | Tiago stops, plans on from there and drives round it | `obstacle` |

Each branch contains the one before. All four ran on the laptop on 2 January, see the [validation log](VALIDATION_LOG.md#the-four-improvements-on-the-target-laptop--2027-01-02). The PDDL files, the saved plans, the two kitchens and the settings of the planners are the same as before. Without the new options the seven problems run as before, with one difference: fragile objects are put down at half speed, and Tiago says so.

### 3.2 A grasp that misses

- The SubTree `GraspWithRetries` in `sorting_subtrees.xml` is used for every object, also for the sponge. It plans the approach once, then tries up to three times: grasp, ask `IsHolding`, and after a miss `StepBack`.
- `StepBack` opens the hand and goes back on the same path. So the next try needs no new plan for the arm.
- After the third miss, or if there is no path at all, `GiveUpObject` takes the object out of the work. `PlanAgain` then asks the planner for each goal alone and drops the goals without a plan. This needs a tree that can plan again, which Problems 2, 5 and 7 have. In the others the run ends with FAILURE, as before.
- Kautham has no friction, so a grasp always works there. The option `--slips glass=1` says which grasps miss.
- Details and results: [BT_ARCHITECTURE.md](BT_ARCHITECTURE.md#a-grasp-that-misses), [VALIDATION_LOG.md](VALIDATION_LOG.md#a-grasp-that-misses--2027-01-02).

### 3.3 The ontology

- **Where.** `part_of` is transitive, and `located_at` follows from a property chain: the glass is on a place, the place is on the island, the island is part of the kitchen. So HermiT infers that the glass is in the kitchen.
- **Fragile.** An object is fragile if its material is brittle. The robot uses this: it puts the glass down slowly.
- **Too heavy.** Each object has a mass. Up to 2 kg it is a `LiftableItem`. The pot of 4 kg is a `TooHeavyItem`, and an ontology in which Tiago holds it is a contradiction. The server picks up only objects that are known to be light enough.
- **Questions.** `ontologies/QUERIES.md` has five SPARQL questions. `scripts/query_ontology.py` answers them, and so does Protégé with the plugin Snap SPARQL. Without the reasoner they have no answers, because they ask for inferred facts.
- Details and results: [ONTOLOGY_DESIGN.md](ONTOLOGY_DESIGN.md#where-things-are), [ONTOLOGY_REASONING_TESTS.md](ONTOLOGY_REASONING_TESTS.md#questions-and-answers--2027-01-02).

### 3.4 RRT*

On the long drives RRT* finds a way of 1.9 m instead of 2.2 m, but it needs 30 s instead of 0.1 s. So no tree was changed. With the usual Range of 0.10 RRT* hardly improves its first path, by 0.7% at most. With 2 it does. Details: [BENCHMARK_RESULTS.md](BENCHMARK_RESULTS.md#rrt-for-the-drives--2027-01-02).

### 3.5 A box in the way

- `TransportObjectTask` and `ReturnEmptyTask` use the same pattern as the grasp: drive, ask `RobotAt`, and after a stop plan on from the place where Tiago stands, up to three times. The object stays in the hand, and the PDDL plan stays the same.
- The option `--box` puts a box 85 cm in front of Tiago during the first long drive. It is added to the running Kautham scene, so all later drives go round it too.
- After any other error during a drive the run ends, because nobody knows where Tiago is.
- Details and results: [BT_ARCHITECTURE.md](BT_ARCHITECTURE.md#something-in-the-way-of-a-drive), [VALIDATION_LOG.md](VALIDATION_LOG.md#a-box-in-the-way-of-a-drive--2027-01-02).

### 3.6 Questions that may come

- **Is the miss real? Where does it come from?** Not from the tree, and not from physics. Kautham has no friction, so a grasp there always works. The option `--slips glass=1` tells the server of the robot how often this object is missed. The hand does the same motion and the fingers close, but the program leaves out the one call that attaches the object to the gripper. So the glass stays on the counter. The tree does not know the option. It asks `IsHolding`, gets the answer no, and reacts.
- **Does Tiago know that the box will come?** No. The drive is planned in a scene without the box. The program waits until Tiago is 85 cm from a point on this path, adds the box there with Kautham's service `AddObstacle`, and checks the rest of the way. Kautham finds the collision, and Tiago stops. Afterwards the box is a part of the scene, so the planner goes round it. That is why all later drives avoid it without a further message.
- **What is simplified about the box?** Two things. The program chooses the place, always on the planned path and at least 65 cm from the stations. And it looks exactly at the moment when the box appears. A real robot would look all the time, with a laser scanner.
- **Why does the tree not ask the PDDL planner after the box?** The task has not changed, only the way. After a grasp that failed three times the task has changed, so there it does.
- **Why not RRT\*, if its ways are shorter?** 30 s of planning save 0.3 m, which is less than a second of driving at an assumed 0.5 m/s.
- **What does the property chain add?** Nobody writes that the glass is in the kitchen. It follows from two facts about places, for every object.

## Part 4: how often does it work?

**In short.** 210 complete runs of Problems 1 to 7, with missed grasps, boxes and kitchens drawn at random. 205 ended as they should, 97.6%, with a 95% interval from 95 to 99%. All details: [RELIABILITY.md](RELIABILITY.md).

**To say it in one sentence:** "We did not only show that it works once. We ran it 210 times with random trouble, found a bug that way, and repaired it."

**How it works**

- `scripts/reliability_test.py` draws a case from a start number and the number of the run. The same numbers always give the same case, so a failure can be looked at again.
- It starts the same script as we do by hand, with options such as `--slips glass=2 --box`, and reads the result from the log.
- SUCCESS alone is not enough. If something was left behind without a reason, or a run failed for another reason than the planned one, it counts as wrong.

**What it found.** If the sponge slipped three times, the run ended with FAILURE instead of a new plan: the SubTree of the sponge had no `GiveUpObject`. Now Tiago gives the sponge up, sorts the rest and asks for help with the dirty place.

**Questions that may come**

- **Why not 100%?** Five runs were wrong. In four the sponge slipped three times, and that was a fault in our tree. It is corrected, and the four cases end right now. In one a box stood beside the sponge, and the planner found no free path in three tries. Tiago stopped without touching anything.
- **What does the interval mean?** With so many runs the true rate is, with 95% confidence, inside it. 30 of 30 good runs of one problem still allow a true rate of 89%, so single problems have wide intervals.
- **Is this a benchmark?** Not of the planner. The benchmarks in `BENCHMARK_RESULTS.md` measure single motions. This one measures the whole system, from the plan to the last check.
- **Why are so many things going wrong in the test?** On purpose. Without trouble every run ended with SUCCESS, which says little about the reactions.

## Part 5: the dishwasher, Problem 8

**In short.** Somebody used the glass, so it belongs in the dishwasher and not on the blue tray. Tiago opens the dishwasher, empties the glass, loads it, closes the dishwasher and recycles the can. All details: [APPLIANCES.md](APPLIANCES.md).

**To say it in one sentence:** "The ontology decides that a used glass belongs in the dishwasher, the planner finds out that it has to be opened before the hand is full, and the arm follows the handle."

**What is new in each part**

| Part | New |
| --- | --- |
| Scene | Our copy of the kitchen, in which the front of the dishwasher is a drawer with a handle and a rack |
| Ontology | Used or unused decides together with the kind and the material. A glass with something in it is a used glass |
| PDDL | Type `appliance`, `open`, `closed`, and the actions open, close and load |
| Motion | A path that follows a handle, computed with inverse kinematics and checked state by state |
| Behavior Tree | `OpenApplianceTask` and `CloseApplianceTask` for any appliance, `LoadDishwasherTask`. A handle that was missed is tried again, up to three times |

**Questions that may come**

- **Why does Tiago open the dishwasher first?** Nobody wrote this order down. Opening needs an empty hand, and loading needs an open dishwasher. The planner concludes the rest.
- **Why not RRTConnect for opening?** It tries random arm poses, and nearly every random pose lets go of the handle. The path has to lie on a thin surface in the space of the joints. So we compute it: 5 mm along the line, inverse kinematics from the pose before, collision check, next step.
- **Does the hand really pull the drawer?** No. Kautham knows no joints between obstacles. The program moves the drawer together with the hand, and measures in every state that the handle is still between the fingers, within 3 mm.
- **Why an own copy of the kitchen?** In the course file the kitchen is one mesh, so nothing in it can move. A script leaves out the dishwasher front and the fridge and changes nothing else. Problems 1 to 7 still use the course file.
- **What if the handle cannot be grasped?** After three tries Tiago gives the dishwasher up. Then there is no place for the glass, so it drops this goal too, recycles the can and asks for help.

## Part 6: a cold drink, Problem 9

**In short.** After Problem 8 Tiago opens the fridge, takes out a drink, serves it on the island and closes the fridge. All details: [APPLIANCES.md](APPLIANCES.md#the-fridge-problem-9).

**To say it in one sentence:** "The same subtrees that open the dishwasher also open the fridge, although one is a drawer and the other a door."

**What is new in each part**

| Part | New |
| --- | --- |
| Scene | A hollow fridge with a shelf, a door that turns, and a full can of drink in it |
| Ontology | The drink and the empty can are both cans. Only the drink is unused and cold, because it is in the fridge. So it belongs to the guest |
| PDDL | `take_out_drink` and `serve_drink`. 24 steps |
| Motion | The handle of the door goes along an arc of 80 degrees while the hand turns around it. The drink is taken from the side and carried upright |
| Behavior Tree | Two small SubTrees. Opening and closing are the ones of the dishwasher |

**Questions that may come**

- **Why is the drink served last?** It is the shortest drive. Nobody wrote it down as a rule. With other distances the planner could serve it first.
- **How does the robot know which can to throw away?** From two facts. The empty can stands on the counter and is used. The drink is in the fridge and unused. HermiT concludes the rest, and a drink that was opened would go to recycling.
- **Why does the door open 80 degrees and not 90?** Further the arm does not reach without touching something. 80 degrees are enough to take the drink out.
- **Is the same program used for a drawer and a door?** Yes. An appliance is described by a few numbers: does it slide or turn, how far, where is the handle. The program is the same.
- **How does the robot hold the drink?** From the side, with the fingers 26 degrees downwards. The hand that takes the empty can from above does not fit between the shelves.

## Part 7: the live view

**In short.** A page beside RViz that shows what Tiago thinks: the step of the plan, the Behavior Tree of this step, what it believes, what it says, and a map from above. It can also play a saved run again. All details: [LIVE_VIEW.md](LIVE_VIEW.md).

**To say it in one sentence:** "RViz shows what the robot does, and this page shows why."

**How it works**

- The program of the trees writes every change of a node into a file, and the program of the robot writes what it plans, believes, says and where it is. One line for each event.
- `scripts/live_view.py` reads these files and gives them to a page in the browser. It sends nothing to the robot, so it cannot change what Tiago does. It does need some of the computer: on our laptop the run was slower with the page open.
- Everything on the page is calculated from the events before one moment. So the page can show any moment of a run, and live is only the newest one.

**Questions that may come**

- **Is this the same as Groot?** Groot shows the tree. This page also shows the plan, the facts and the reasons, and it needs no other program.
- **Does it need the internet?** No. One file, no libraries, and it only answers this computer.
- **What if something fails during the presentation?** A saved run is one HTML file that opens without Kautham, ROS or Docker. This also helps if the laptop is too slow for RViz and the page together.

## Part 8: Tiago remembers

**In short.** In Problem 7 Tiago finds out what the kitchen looks like. With `--memory` it writes this down, and the next time it plans with it from the start. In the dirty kitchen it then needs no new plan and not three, and drives 11.57 m and not 13.44 m. All details: [MEMORY.md](MEMORY.md).

**To say it aloud:** "The first time, Tiago is surprised three times. The second time it says: I was here before, I expect a full glass and a dirty place. And it makes the right plan at once. But it still looks, because its memory can be wrong."

**How it works**

- Each time Tiago looks, the PDDL fact is added to a file, with the time.
- The next time it expects what it found most often. After a draw, what it found last.
- These facts correct the problem before the first plan. This is the same program that corrects the facts after a surprise.
- Tiago still looks. If something is different, it says "not as I remembered" and plans again.

**Questions that may come**

- **Is this learning?** Yes, a simple kind. Tiago improves its model of the world from experience. It counts, and nothing is trained.
- **What if the memory is wrong?** Then it is a surprise as in Problem 7. We calculated all 64 combinations of kitchen and memory with the real planner, and the 8 kitchens without one. Even a wrong memory saves driving, because the bottle is always in the way.
- **Why a new domain file?** With a remembered dirty place a plan could wipe before looking. So `wipe_place` has one more condition there, `(place_seen ?at)`.
- **Why most often, and not last?** One unusual day would change everything. In a kitchen with habits, most often needs 0.6 new plans per visit and last needs 0.9.

## Part 9: Requests in words

**In short.** With `--request "put away everything fragile"` somebody tells Tiago what to do. The words become a class of the ontology, HermiT finds the objects and where they belong, and that is the goal for the planner. There is no language model in it. All details: [REQUESTS.md](REQUESTS.md).

**To say it aloud:** "Nobody wrote in a file that the glass is fragile, or where it goes. I ask for everything fragile. The ontology finds the glass, because glass is a fragile material, and it finds the dishwasher, because the glass is used. Then the planner makes the plan, and it knows by itself that the dishwasher has to be opened."

**How it works**

- Two tables: one for actions, one for descriptions. "Everything fragile" becomes `MovableObject and FragileItem`, which one can also type into Protégé.
- HermiT finds the objects of that class. The place of each object was inferred already.
- This gives goals such as `(sorted_at glass_1 dishwasher_rack)`. The facts of the kitchen stay the same.
- The planner makes the plan and the tree is built from it, as with `--replan`.

**This uses every part of the course in one sentence:** ontology, task planning, Behavior Trees and motion planning.

**Questions that may come**

- **Why no language model?** It can invent things and gives no reasons. Here each word leads to a class that one can look up, and the same request always gives the same goal. A language model could be put in front of it later.
- **What if I ask for something wrong?** "Recycle the drink" is refused, with the reason from the ontology. "The purple can" is refused, because Tiago does not know the word, and it lists the words that it knows.
- **Why does it also move the bottle?** Because the bottle stands in front of the glass. The planner adds that, and Tiago says so before it starts.
- **How do I add a word?** One line in the table `THINGS`, with a class of the ontology.

## Still open

1. **Decide the version.** `frozen-2027-01-02` is the version before the new parts from Part 4 on. Each new part has a branch of its own that contains the ones before. `final-report` is the same as the frozen one: the program of `obstacle` and its documents. `finds-out` has parts A to F without the four improvements. `complete-a-to-e` is the version without Problem 7. The last two did not change. The project stops changing on 9 January.
2. **Review by both,** so that both can explain every part.
3. **Presentation** on 12 January, 15:00.
4. **Final check:** merge into `main`, delete `handoff/`, and create the GitLab project **Final Work**.
