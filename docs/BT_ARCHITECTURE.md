# Executable Behavior Tree architecture

The problem trees include the same sorting subtrees and use one `StageSession` per execution. BehaviorTree.CPP 4.11 stateful nodes send robot, object and location ports over a Unix socket to the ROS stage server. Nodes remain `RUNNING` during Kautham operations and return the checked result. The server validates the saved plan and matches each tick against the next action before advancing the cursor.

Problems 1 to 3 run in the main scene, `kitchen_sorting_kautham_problem.xml`, and Problem 4 in the messy kitchen, `kitchen_sorting_messy_kautham_problem.xml`. The settings file of each problem in `scenarios/kitchen_sorting/config/` names its scene, ontology, PDDL files, saved plan and tree.

**The same SubTrees work in both kitchens.** The main tree of Problem 4 is new, but it was built from its plan. The bottle needed a station and arm poses in `sorting_motions.py`, and no new node or SubTree.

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

## Design choices

- **The order comes from the planner, reactions come from the tree.** The plan is a sequence, so the main tree is a plain Sequence. Everything that can go differently during the run is decided inside the SubTrees, with Conditions and Fallbacks.
- **One SubTree per PDDL action.** A plan can then be translated step by step, a new plan needs no new tree, and each action can be tested alone (`--tree TestPick`).
- **The SubTrees are written by hand, the main trees are not.** How to pick up a glass needs engineering. The order of the steps does not, and copying it by hand is a source of mistakes.
- **Planning and moving are separate nodes.** Planning may fail and be repeated, because it does not move the robot. A motion that has started is never repeated.
- **Planner settings are ports in the XML**, so the results of the benchmarks are visible in the tree and can be changed without changing code.
- **Every step is checked twice.** The Conditions check the measured state, and the server checks that the step is the next one of the plan.

Limits: the plan is made before Tiago moves. If all settings of a Fallback fail, the tree ends with FAILURE. It does not look for another plan during the run.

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
| Condition | `IsHolding`, `HandEmpty`, `RobotAt`, `IsAssigned`, `IsSorted`, `ContainsLiquid`, `IsEmpty` | Yes/no questions. `RobotAt` and `IsSorted` query poses from Kautham; the others read the session state committed by verified stages. A server error stops the tree instead of counting as "no". |
| Planning action | `PlanMotion` | Plans one named motion (`approach`, `retreat`, `transport`, `place`, `clear`, `return`, `tip`) with the planner, Range and time limit given in its ports. It never moves the robot. |
| Motion action | `GraspObject`, `RetreatWithObject`, `TransportObject`, `EmptyGlass`, `RecycleCan`, `StoreGlass`, `ClearPlacement`, `ReturnEmpty` | Replays the stored path once with collision and grasp checks. |
| Bookkeeping | `InitializeScenario`, `ClassifyForSorting`, `VerifyGoal` | Open the scene in the initial state of the problem, record the assignment, check the goal. |

`PlanArmMotion` and `PlanBaseMotion` are Fallbacks. They start with the benchmark choice, then try a finer Range, then the first choice with more time. For the arm that is RRTConnect with Range 0.05, 0.02 and 0.05 again; for the base it is 0.10, 0.05 and 0.10. Planning restores the committed robot state, so another attempt is safe. A motion that has started is never retried. The only planning outside the BT is the 5 mm lift inside `GraspObject`.

Which joints each motion may use is a separate choice, made by its control file. [CONTROL_MODES.md](CONTROL_MODES.md) explains it.

`PlanCarefulMotion` is a third Fallback, for motions where the path matters and not only its goal. A detour of RRTConnect grows with its Range, so it uses Range 0.02 and 0.01 to stay near the direct motion. The result is still checked before the robot moves, and a plan that would spill counts as a planner failure.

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
