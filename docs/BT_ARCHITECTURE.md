# Executable Behavior Tree architecture

The problem trees include the same sorting subtrees and use one `StageSession` per execution. BehaviorTree.CPP 4.11 stateful nodes send robot, object and location ports over a Unix socket to the ROS stage server. Nodes remain `RUNNING` during Kautham operations and return the checked result. The server validates the saved plan and matches each tick against the next action before advancing the cursor.

Problems 1 to 3 run in the main scene, `kitchen_sorting_kautham_problem.xml`, and the others in the messy kitchen, `kitchen_sorting_messy_kautham_problem.xml`. The settings file of each problem in `scenarios/kitchen_sorting/config/` names its scene, ontology, PDDL files, saved plan and tree.

**The same SubTrees work in both kitchens.** The main tree of Problem 4 is new, but it was built from its plan. The bottle needed a station and arm poses in `sorting_motions.py`, and no new node or SubTree.

Pictures of four trees, drawn from the XML files by `scripts/draw_tree.py`: [Problem 2](evidence/behavior_trees/trees/KitchenSortingProblem2.png), [picking an object](evidence/behavior_trees/trees/PickForSortingTask.png), [repeating a grasp](evidence/behavior_trees/trees/GraspWithRetries.png) and [driving with an object](evidence/behavior_trees/trees/TransportObjectTask.png). → is a Sequence and ? a Fallback. Conditions are yellow, actions blue and SubTrees green.

## From the plan to the tree

```text
PDDL domain and problem
  → Fast Downward: shortest drive                   scripts/plan_tasks.py
  → independent check of the plan                   scripts/validate_pddl_plan.py
  → main tree: one SubTree per step                 scripts/build_tree.py
  → execution, each step checked against the plan   run_bt_problem1.sh, bt_stage_server.py
```

`build_tree.py` writes the main trees in `BTs/` from the saved plans. Each PDDL action has one SubTree, and the arguments of the action become its ports. Two actions can share a SubTree if they are the same work for the robot: `pick_blocking_object` differs from `pick_for_sorting` only for the planner. For example, step 2 of Problem 2:

```text
(classify_for_sorting tiago glass_1 glass_pickup_area glass_storage)
<SubTree ID="ClassifyTask" robot="tiago" object_id="glass_1" destination="glass_storage" source="glass_pickup_area"/>
```

The trees built from the plans of Problems 1 and 2 have the same steps as the trees that were written by hand before. A unit test checks that the saved trees fit the saved plans.

**Plan and go.** With `--replan` the start script runs the planner first, then builds the tree and starts the robot with it. `--problem-file` does the same for a changed copy of the problem. So a changed fact leads to another behaviour without touching a tree: if the glass is already clean, the plan and the tree have no emptying. Plan, tree and settings of the last such run are in `build/plan_and_go/`.

```bash
./scripts/run_bt_problem2.sh --replan
./scripts/run_bt_problem2.sh --problem-file /tmp/clean_glass.pddl
```

`InitializeScenario` brings the scene into the initial state of the PDDL problem: Tiago stands at the station of `robot_at`, and objects that are already sorted stand in their trays. `VerifyGoal` checks the sorted objects and, if the goal has one, the final station of the robot. A problem can change the start station, which objects are already sorted, whether the glass holds liquid, and the goals. An unsorted object has to stand at its own pickup station, because the arm poses are known only there. Otherwise the run stops before anything moves.

## Watching the tree

`TreeRecorder` in `scripts/bt_runtime/main.cpp` is an observer of BehaviorTree.CPP (`StatusChangeLogger`). It writes the nodes of a tree once and then every change of a node, for the [live view](LIVE_VIEW.md). A new tree during the run is recorded in the same way.

## Design choices

- **The order comes from the planner, reactions come from the tree.** The plan is a sequence, so the main tree is a Sequence of its steps. Everything that can go differently during the run is decided inside the SubTrees, with Conditions and Fallbacks.
- **One SubTree per PDDL action.** A plan can then be translated step by step, a new plan needs no new tree, and each action can be tested alone (`--tree TestPick`).
- **The SubTrees are written by hand, the main trees are not.** How to pick up a glass needs engineering. The order of the steps does not, and copying it by hand is a source of mistakes.
- **Planning and moving are separate nodes.** Planning may fail and be repeated, because it does not move the robot. A motion that has started is not repeated, with two exceptions: [a grasp that missed](#a-grasp-that-misses), and [a drive that stopped in front of something](#something-in-the-way-of-a-drive).
- **Planner settings are ports in the XML**, so the results of the benchmarks are visible in the tree and can be changed without changing code.
- **Every step is checked twice.** The Conditions check the measured state, and the server checks that the step is the next one of the plan.

Limits: Tiago makes a new plan when a fact turns out to be wrong: an object is in the way, a glass is full, or a place is dirty. It also does if it cannot pick up an object. If something stands on its way, it plans only the drive again. See the next sections. If all settings of any other planning Fallback fail, the tree ends with FAILURE.

## A new plan during the run

In Problem 5 Tiago believes that nothing stands in front of the glass. The bottle does. So the plan sends Tiago to the glass first, and there the plan turns out to be wrong.

**Finding out.** `PickForSortingTask` asks `CanReach` before every pick, in all problems. The server lets Kautham check the arm pose of the grasp for collisions. The robot does not move for this. If the hand would touch another object, Kautham says which one, and Tiago says it too. This takes the place of a camera: Tiago knows the way is blocked only when it stands there and asks.

![Tiago finds the bottle, plans again and goes on](evidence/behavior_trees/problem_05/rviz_plan_again.png)

**The main tree of Problem 5** has a second branch:

```text
Fallback plan_again_if_surprised
├── Sequence                  the first plan, like in every other main tree
│   ├── InitializeScenario
│   ├── one SubTree per step
│   └── VerifyGoal
└── Sequence
    ├── FoundSurprise         only a finding leads to a new plan, no other failure
    ├── PlanAgain             correct the facts, plan, build a new tree
    └── RunNewPlan            tick the new tree inside this one
```

**What `PlanAgain` does.** The server follows the PDDL facts along the finished steps. It removes `(reachable glass_1)` and adds `(blocks bottle_1 glass_1)`, writes the problem with the facts of this moment, and calls Fast Downward and `build_tree.py`. So Tiago plans from where it stands, and nothing that is done is done again. Problem, plan and tree of the last run are in `build/new_plans/`.

**What `RunNewPlan` does.** It loads the new tree file and ticks it as a tree inside the running one. Kautham, the server and the scene stay open. The new tree uses the same SubTrees and has the same second branch, so Tiago can be surprised again, see [Problem 7](#tiago-finds-out). Each surprise makes one fact true that was wrong, so this ends.

A settings file asks for the second branch with `plan_again="yes"`. Problems 2, 5 and 7 have it. In the other problems a blocked object ends the run with FAILURE and the reason, because there the facts should be right.

## A grasp that misses

The hand can close without getting hold of the object. So the tree asks after every grasp whether the object is really in the hand. This is one SubTree, used for the objects and for the sponge:

```text
GraspWithRetries
└── Sequence
    ├── PlanArmMotion "approach"          no way to the object: no try at all
    └── RetryUntilSuccessful, 3 tries
        └── Sequence
            ├── GraspObject               follow the path, close the fingers, lift
            └── Fallback
                ├── IsHolding             is it in the hand?
                └── ForceFailure
                    └── StepBack          open the hand, go back on the same path
```

`PickForSortingTask` calls it. Three things can go wrong there, and each has its own answer:

| What goes wrong | How the tree notices | Answer |
| --- | --- | --- |
| Another object is in the way | `CanReach` fails | No try. Correct the facts and plan again |
| The grasp misses | `IsHolding` fails after `GraspObject` | Open the hand, go back and try again, up to three times |
| Three misses, or no path for the arm | `GraspWithRetries` fails | `GiveUpObject`: leave the object, and plan again for the others |

So trying again is only used where it can help. An object in the way is still there at the next try.

**Giving up.** `GiveUpObject` never counts as a success. The SubTree fails, and `FoundSurprise` in the main tree starts a new plan, as for every other finding. The goal to sort this object is dropped. Other goals may depend on it: without the bottle, the glass in the messy kitchen stays out of reach. To find out, Tiago asks the planner for every goal on its own, and drops those without any plan. At the end it says which objects need help, and the tree ends with SUCCESS because every remaining goal is reached.

![Three misses at the glass, then the can](evidence/behavior_trees/problem_02/rviz_failed_grasp.png)

**What is simulated.** Kautham has no friction and no weight, so a grasp there always works. `--slips` says which grasps miss. The fingers then close, but the object is not attached. Tiago does not know this option: the tree only sees that the hand is empty.

```bash
./scripts/run_bt_problem2.sh --slips glass=1      # works at the second try
./scripts/run_bt_problem2.sh --slips glass=3      # gives the glass up and sorts the can
```

**Why going back is safe.** The hand takes the path it came on, which was already checked. Nothing was moved, so the same path also serves the next try. If a technical error stops a grasp halfway, nobody knows where the arm is. Then the tree may neither try again nor give up, and the run ends with FAILURE.

## Something in the way of a drive

A drive is planned before it starts. If something appears on the way afterwards, the plan is no longer good. `TransportObjectTask` and `ReturnEmptyTask` answer this with the same pattern as a grasp that misses: move, ask whether it worked, repair, try again.

```text
Sequence
├── PlanBaseMotion                        plan the whole drive
└── RetryUntilSuccessful, 3 tries
    └── Sequence
        ├── TransportObject or ReturnEmpty    drive, and stop in front of an obstacle
        └── Fallback
            ├── RobotAt destination           did Tiago arrive?
            └── ForceFailure
                └── PlanBaseMotion            plan on from the place where Tiago stands
```

| | After a grasp that missed | After a stop on the way |
| --- | --- | --- |
| The question | `IsHolding` | `RobotAt` |
| The repair | `StepBack`: go back, and use the same path again | `PlanBaseMotion`: stay there, and find another path |
| Why | The object has not moved, so the path is still good | The old path ends at the box |

The new plan needs nothing special. The box is in the Kautham scene, so RRTConnect goes round it, and so does every later drive. The object stays in the hand, and the PDDL plan stays the same, because the task has not changed.

![Tiago stops in front of a box and drives round it](evidence/behavior_trees/problem_03/rviz_box_in_the_way.png)

**What is simulated.** With `--box` the program itself leaves a cardboard box on the way of the first long drive, 85 cm in front of Tiago, while Tiago is driving. Kautham has no sensors. So the program checks the rest of the way once, at the moment when the box appears, as if a laser scanner had seen it. No scene file changes: the box is added while the scene runs, with Kautham's service `AddObstacle`. Kautham shows RViz only the objects that a scene had at the start, so our program draws the box there itself.

```bash
./scripts/run_bt_problem3.sh --box
```

Course example 5 moves its obstacle before the drive, and the tree then tries a second goal that was written by hand. Here the box comes during the drive, the goal stays the same, and the planner finds the way.

After any other error during a drive nobody knows where Tiago is. Then the tree may neither plan nor drive again, and the run ends with FAILURE.

## Tiago finds out

In Problem 7 Tiago gets only the task to sort the objects and to look at two places. It does not know the bottle in the way, what is in the glass, or whether the places are dirty. [PDDL_DESIGN.md](PDDL_DESIGN.md#tiago-finds-out-problem-7) explains the plan.

**Looking.** Two SubTrees do this, `LookIntoGlassTask` and `LookAtPlaceTask`:

```text
Sequence
├── Fallback
│   ├── WasSeen                   already looked? then nothing to do
│   └── Sequence
│       ├── RobotAt, HandEmpty or PlaceIsEmpty
│       └── LookIntoGlass or LookAtPlace      see, correct the own facts, say it
└── Inverter
    └── FoundSurprise             the facts of the plan are wrong: this SubTree fails
```

If Tiago sees what the plan expects, the plan goes on. If not, the SubTree fails, the first branch of the main tree fails with it, and the second branch plans again. `CanReach` leads to the same branch.

**Several new plans in one run.** Every new tree has its own second branch, so the trees sit inside each other. In the dirty kitchen Tiago goes through three of them:

```text
KitchenSortingProblem7      looks into the glass: full
└── NewPlan1                cannot reach the glass: the bottle is in the way
    └── NewPlan2            looks at the place of the glass: dirty
        └── NewPlan3        stores the glass, cleans the place, goal reached
```

![Glass full, bottle in the way, new plan; place dirty, emptying, wiping](evidence/behavior_trees/problem_07/rviz_finding_out.png)

The third surprise comes when Tiago holds the glass. A new plan can start with an object in the hand, but not in the middle of an action.

**Own goals.** For a dirty place the server adds two goals to the PDDL problem: the place is clean, and the sponge is back. `VerifyGoal` then checks the new goals too.

**How Tiago sees.** There is no camera in this project, and Kautham knows neither liquid nor dirt. The files in `config/kitchens/` say what is really there. The server reads one line when Tiago looks at that thing, and compares the end with the whole file. The bottle in the way is not in these files: Kautham finds it with a collision check. In RViz the brown spots are there from the start, for the person who watches.

```bash
./scripts/run_bt_problem7.sh --kitchen dirty
./scripts/run_bt_problem7.sh --kitchen clean
```

What Tiago does with a finding is in `scripts/finding_out.py`. It needs no robot, so the tests can play it through.

## Task structure

Every PDDL action is one SubTree in `sorting_subtrees.xml` with the same shape. The tree shown is the can placement:

```text
Fallback
├── IsSorted                      already done? then succeed without moving
└── Sequence
    ├── PrepareSortingPlacement
    │   ├── IsHolding, IsAssigned, RobotAt      preconditions
    │   └── PlanArmMotion motion="place"        Fallback over planner settings
    ├── RecycleCan                follow the path, check the pose, release
    └── LeavePlacement
        ├── PlanArmMotion motion="clear"
        └── ClearPlacement        retreat, check the can, complete the assignment
```

The glass adds two decisions to this pattern:

```text
PickForSortingTask, after the grasp
└── IfThenElse
    ├── ContainsLiquid
    ├── PlanCarefulMotion motion="retreat"      keep the glass upright
    └── PlanArmMotion motion="retreat"          any collision-free path

EmptyGlassTask
└── Fallback
    ├── IsEmpty                   already empty? then succeed without moving
    └── Sequence
        ├── IsHolding, RobotAt
        ├── PlanCarefulMotion motion="tip"      wrist joints only
        └── EmptyGlass            tip over the basin, turn back, mark it empty
```

| Node type | Nodes | Role |
| --- | --- | --- |
| Condition | `IsHolding`, `HandEmpty`, `RobotAt`, `IsAssigned`, `IsSorted`, `ContainsLiquid`, `IsEmpty`, `CanReach`, `FoundSurprise`, `WasSeen`, `IsClean`, `PlaceIsEmpty`, `ToolAt` | Yes/no questions. `RobotAt`, `IsSorted`, `PlaceIsEmpty` and `ToolAt` query poses from Kautham, and `CanReach` queries a collision check; the others read the session state committed by verified stages. A server error stops the tree instead of counting as "no". |
| Planning action | `PlanMotion` | Plans one named motion (`approach`, `retreat`, `transport`, `place`, `clear`, `return`, `tip`) with the planner, Range and time limit given in its ports. It never moves the robot. |
| Motion action | `GraspObject`, `StepBack`, `RetreatWithObject`, `TransportObject`, `EmptyGlass`, `RecycleCan`, `StoreGlass`, `ClearPlacement`, `ReturnEmpty`, `WipePlace`, `PutBackSponge` | Replays the stored path once with collision and grasp checks. |
| Bookkeeping | `InitializeScenario`, `ClassifyForSorting`, `VerifyGoal` | Open the scene in the initial state of the problem, record the assignment, check the goal. |
| Looking | `LookIntoGlass`, `LookAtPlace` | See what is really there, and correct the facts. Only in Problem 7. |
| New plan | `GiveUpObject`, `PlanAgain`, `RunNewPlan` | Leave an object that cannot be picked up, correct the facts and plan again, tick the new tree. |

`PlanArmMotion` and `PlanBaseMotion` are Fallbacks. They start with the benchmark choice, then try a finer Range, then the first choice with more time. For the arm that is RRTConnect with Range 0.05, 0.02 and 0.05 again; for the base it is 0.10, 0.05 and 0.10. Planning restores the committed robot state, so another attempt is safe. Apart from a grasp that missed, a motion that has started is never repeated. The only planning outside the BT is the 5 mm lift inside `GraspObject`.

Which joints each motion may use is a separate choice, made by its control file. [CONTROL_MODES.md](CONTROL_MODES.md) explains it.

`PlanCarefulMotion` is a third Fallback, for motions where the path matters and not only its goal. A detour of RRTConnect grows with its Range, so it uses Range 0.02 and 0.01 to stay near the direct motion. The result is still checked before the robot moves, and a plan that would spill counts as a planner failure.

## Wiping

![Tiago sorts, wipes both places and puts the sponge back](evidence/behavior_trees/problem_06/rviz_wipe_counter.png)

Wiping has three SubTrees of its own: `TakeSpongeTask`, `WipePlaceTask` and `PutBackSpongeTask`. Problem 6 uses them, and Problem 7 does if Tiago finds a dirty place. Carrying the sponge is the same work as carrying an object, so it uses `TransportObjectTask`.

```text
WipePlaceTask
└── Fallback
    ├── IsClean                   already clean? then nothing to do
    └── Sequence
        ├── IsHolding sponge, RobotAt place
        ├── PlaceIsEmpty          asks Kautham where the object of this place is now
        ├── PlanArmMotion     "reach_counter"
        ├── PlanCarefulMotion "wipe"           two strokes of 20 cm
        ├── PlanArmMotion     "leave_counter"
        └── WipePlace             follow all three
```

All three parts are planned before the arm moves, so a failure cannot leave the arm standing on the counter. The strokes pass six fixed poses, found with inverse kinematics from the pose in which Tiago holds the sponge. A planned stroke is refused if the sponge would leave the counter by more than 1 cm. The can and the glass stand at the same spot in front of Tiago, so the same poses wipe both places.

Kautham knows no dirt. A place is dirty because the PDDL facts say so, and clean after the strokes were followed. In RViz brown spots show the dirty places. They are only a picture. The sponge moves less than 1 cm above the counter without touching it, because Kautham would call real contact a collision.

The strokes use the careful planner settings. In a test with twelve plans per setting, RRTConnect with Range 0.02 kept the sponge low enough in 11, Range 0.05 only in 6. If a stroke is refused, the tree tries the next setting.

## Opening and closing

`OpenApplianceTask` and `CloseApplianceTask` are for any appliance with a handle. Each asks first whether the work is already done, takes the handle (`TakeHandle`, up to three tries), moves it (`MoveWithHandle`) and checks the result with Kautham. `PlanMotion` with `planner="inverse_kinematics"` computes the way of the hand with the handle, and `range` is its step in metres. The Fallback tries 5 mm and then 2 mm. Why this motion is computed and not searched: [APPLIANCES.md](APPLIANCES.md#opening-with-the-hand).

The dishwasher is a drawer and the fridge a door. The SubTrees do not know the difference, which is in the description of the appliance in `scripts/appliances.py`.

If the handle cannot be taken, `GiveUpObject` gives up the appliance. `PlanAgain` then finds no plan for a goal that needs it, and drops this goal.

## Paths that touch nothing

Kautham can call a path solved although it touches something between two of its states, see [the benchmark](BENCHMARK_RESULTS.md#motions-next-to-the-objects-with-fixed-poses--2026-12-29). Three things deal with that:

- **Refusal.** `PlanMotion` checks every planned path in steps of at most 0.005 of each joint's range, and 6 mm or 0.4° for the base. A path that touches something counts as a planner failure, so the Fallback tries its next setting. Playback uses only checked states and skips nearly identical ones, so a finely planned path does not look slow.
- **Poses on the way.** Near an object the arm passes fixed poses, and each leg is planned separately with the settings from the BT. The pose next to the object leaves a straight way to it: 16 cm above the can at both stations, 15 cm in front of the glass against the direction of the fingers, 12 cm above its place in the tray, and 14 cm beside it after the release. The other poses lead around the counter. A straight line between neighbouring poses touches nothing.
- **Open fingers.** With an open hand the fingers stay open through the control files `tiago_torso_arm_open_gripper_*.cntr`. A planner that may move them mostly samples fingers that touch the object. The can is also carried with open fingers, so its loaded motions use the same files.

## Emptying the glass

Kautham has no liquid. `ContainsLiquid` and `IsEmpty` start from the PDDL initial facts, and a verified pour changes them. What is checked is the geometry of the glass:

- **Carrying.** While the glass holds liquid it may tilt at most 5°. The planned lift and retreat are checked state by state before moving, and every replayed state is measured again. The previous carry pose, arm home, tilted the glass by 44°.
- **Driving.** A base control file also fixes the arm, so the glass has its own, `tiago_only_mobile_glass_upright.cntr`. Planning stops if a switch of controls moves the held object.
- **Pouring.** `tiago_wrist_glass_sink.cntr` leaves only arm joints 5 to 7 free, so the pour is a 3-DOF query. The glass turns to 125°. Whenever it is tilted more than 60°, the lowest point of its rim must be over the right basin, 1.07 m high at the end and above a basin floor at 0.70 m.

The 60° limit is an estimate: a straight-sided glass a third full starts to pour at about that angle. The upright carry pose was chosen by a search over arm configurations that keep the glass upright, let the wrist alone pour into the basin, and stay collision-free at both stations with a joint margin of about 1% of the range.

Kautham's own orientation constraint with the `omplconstr` planner was tried for the carry. In this scene it rejected every start state, even with a tolerance above 2π, so the project checks the planned path instead.

Both pickups now follow a planned approach from arm home. Earlier versions placed the arm directly at the can grasp.

`scripts/sorting_motions.py` holds the verified geometry and the plan and execute steps for both objects. `scripts/bt_stage_server.py` answers conditions, keeps the PDDL cursor and checks the order of stages.

## Assignment and verification

The classification node commits a destination to the session. Pick, loaded transport and placement require the same assignment. `RecycleCanTask` and `StoreGlassTask` share placement checks and pre-motion planning, then invoke separate manipulation stages. Both consume their assignment only after a successful release and pose check. `VerifyGoal` checks the resulting completed assignments against the PDDL goals and re-queries the objects.

Problem 2 uses one ROS client and one Kautham scene. It starts with an empty drive to the glass, and a second one leads from the stored glass to the can. Every object that is already sorted is checked during each later empty drive, after each loaded drive and placement, and at the final goal.

Existing arm and base replay retain collision checks, rigid-transform verification and restoration after planning queries. `--inject-place-plan-failure-once` fails the first placement plan on purpose, which shows the Fallback moving to its second planner setting.

See [PDDL-to-BT mapping](PDDL_TO_BT_MAPPING.md) and [execution evidence](BT_EXECUTION_TEST.md).
