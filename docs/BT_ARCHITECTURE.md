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
| Bookkeeping | `InitializeScenario`, `ClassifyForSorting`, `VerifyGoal` | Open the scene, record the assignment, check the goal. |

`PlanArmMotion` and `PlanBaseMotion` are Fallbacks. They start with the benchmark choice, RRTConnect with Range 0.10, then try Range 0.05, then Range 0.10 with more time. Planning restores the committed robot state, so another attempt is safe. A motion that has started is never retried. The only planning outside the BT is the 5 mm lift inside `GraspObject`.

`PlanCarefulMotion` is a third Fallback, for motions where the path matters and not only its goal. A detour of RRTConnect grows with its Range, so it uses Range 0.02 and 0.01 to stay near the direct motion. The result is still checked before the robot moves, and a plan that would spill counts as a planner failure.

## Emptying the glass

Kautham has no liquid. `ContainsLiquid` and `IsEmpty` start from the PDDL initial facts, and a verified pour changes them. What is checked is the geometry of the glass:

- **Carrying.** While the glass holds liquid it may tilt at most 5°. The planned lift and retreat are checked state by state before moving, and every replayed state is measured again. The previous carry pose, arm home, tilted the glass by 44°.
- **Reaching and leaving with an empty hand.** Next to the glass the fingers are kept open by `tiago_torso_arm_open_gripper_glass_pickup.cntr` and `..._storage.cntr`, because a planner that may move them mostly samples fingers that touch the glass. The arm passes fixed poses around the counter, and each leg is planned separately with the settings from the BT.
- **Driving.** A base control file also fixes the arm, so the glass has its own, `tiago_only_mobile_glass_upright.cntr`. Planning stops if a switch of controls moves the held object.
- **Pouring.** `tiago_wrist_glass_sink.cntr` leaves only arm joints 5 to 7 free, so the pour is a 3-DOF query. The glass turns to 125°. Whenever it is tilted more than 60°, the lowest point of its rim must be over the right basin, 1.07 m high at the end and above a basin floor at 0.70 m.

The 60° limit is an estimate: a straight-sided glass a third full starts to pour at about that angle. The upright carry pose was chosen by a search over arm configurations that keep the glass upright, let the wrist alone pour into the basin, and stay collision-free at both stations with a joint margin of about 1% of the range.

Kautham's own orientation constraint with the `omplconstr` planner was tried for the carry. In this scene it rejected every start state, even with a tolerance above 2π, so the project checks the planned path instead.

Both pickups now follow a planned approach from arm home. Earlier versions placed the arm directly at the can grasp.

`scripts/sorting_motions.py` holds the verified geometry and the plan and execute steps for both objects. `scripts/bt_stage_server.py` answers conditions, keeps the PDDL cursor and checks the order of stages.

## Assignment and verification

The classification node commits a destination to the session. Pick, loaded transport and placement require the same assignment. `RecycleCanTask` and `StoreGlassTask` share placement checks and pre-motion planning, then invoke separate manipulation stages. Both consume their assignment only after a successful release and pose check. `VerifyGoal` checks the resulting completed assignments against the PDDL goals and re-queries the objects.

Problem 2 uses one ROS client and one Kautham scene. Its empty return begins from the actual can postrelease state. The can is checked throughout the return, after loaded glass navigation, after glass placement and at the final goal.

Existing arm and base replay retain collision checks, rigid-transform verification and restoration after planning queries. `--inject-place-plan-failure-once` fails the first placement plan on purpose, which shows the Fallback moving to its second planner setting.

See [PDDL-to-BT mapping](PDDL_TO_BT_MAPPING.md) and [execution evidence](BT_EXECUTION_TEST.md).
