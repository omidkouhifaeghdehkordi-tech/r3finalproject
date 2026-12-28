# Executable Behavior Tree architecture

The two problem trees include the same sorting subtrees and use one `StageSession` per execution. BehaviorTree.CPP 4.11 stateful nodes send robot, object and location ports over a Unix socket to the ROS stage server. Nodes remain `RUNNING` during Kautham operations and return the checked result. The server validates the saved plan and matches each tick against the next action before advancing the cursor.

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

| Node type | Nodes | Role |
| --- | --- | --- |
| Condition | `IsHolding`, `HandEmpty`, `RobotAt`, `IsAssigned`, `IsSorted` | Yes/no questions. `RobotAt` and `IsSorted` query poses from Kautham; the others read the session state committed by verified stages. A server error stops the tree instead of counting as "no". |
| Planning action | `PlanMotion` | Plans one named motion (`approach`, `retreat`, `transport`, `place`, `clear`, `return`) with the planner, Range and time limit given in its ports. It never moves the robot. |
| Motion action | `GraspObject`, `RetreatWithObject`, `TransportObject`, `RecycleCan`, `StoreGlass`, `ClearPlacement`, `ReturnEmpty` | Replays the stored path once with collision and grasp checks. |
| Bookkeeping | `InitializeScenario`, `ClassifyForSorting`, `VerifyGoal` | Open the scene, record the assignment, check the goal. |

`PlanArmMotion` and `PlanBaseMotion` are Fallbacks. They start with the benchmark choice, RRTConnect with Range 0.10, then try Range 0.05, then Range 0.10 with more time. Planning restores the committed robot state, so another attempt is safe. A motion that has started is never retried. The only planning outside the BT is the 5 mm lift inside `GraspObject`.

Both pickups now follow a planned approach from arm home. Earlier versions placed the arm directly at the can grasp.

`scripts/sorting_motions.py` holds the verified geometry and the plan and execute steps for both objects. `scripts/bt_stage_server.py` answers conditions, keeps the PDDL cursor and checks the order of stages.

## Assignment and verification

The classification node commits a destination to the session. Pick, loaded transport and placement require the same assignment. `RecycleCanTask` and `StoreGlassTask` share placement checks and pre-motion planning, then invoke separate manipulation stages. Both consume their assignment only after a successful release and pose check. `VerifyGoal` checks the resulting completed assignments against the PDDL goals and re-queries the objects.

Problem 2 uses one ROS client and one Kautham scene. Its empty return begins from the actual can postrelease state. The can is checked throughout the return, after loaded glass navigation, after glass placement and at the final goal.

Existing arm and base replay retain collision checks, rigid-transform verification and restoration after planning queries. `--inject-place-plan-failure-once` fails the first placement plan on purpose, which shows the Fallback moving to its second planner setting.

See [PDDL-to-BT mapping](PDDL_TO_BT_MAPPING.md) and [execution evidence](BT_EXECUTION_TEST.md).
