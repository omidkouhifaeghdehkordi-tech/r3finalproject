# Sorting PDDL to Behavior Tree mapping

The main tree of each problem is built from its plan by `scripts/build_tree.py`. All three trees include `sorting_subtrees.xml` and use the same ROS stage session. The stage server compares each action's ports with the independently validated saved plan at the current cursor. A successful action advances the cursor after its runtime checks complete.

| Saved action | BT entry | Runtime checks |
| --- | --- | --- |
| `classify_for_sorting` | `ClassifyTask` | Check the destination that HermiT inferred (`ontologies/inferred_facts.json`), PDDL permissions and station roles, pending status, empty gripper and observed pickup poses. Record the assignment in the scene session. |
| `pick_for_sorting` | `PickForSortingTask` | Require the recorded assignment and pick at the object-specific station. Plan the approach from arm home. Verify grasp attachment through lift and retreat. |
| `transport_object` | `TransportObjectTask` | Check the assignment against the transport destination and verify the actual payload and rigid grasp. Replay the loaded route. |
| `return_empty` | `ReturnEmptyTask` | Require an empty gripper and the robot at the start station. Plan the drive between any two stations from the actual robot state, and keep checking the objects that are already sorted. |
| `recycle_can` | `RecycleCanTask` | Use the can recycling approach, validate the orange tray target, detach and verify the released can remains stable during retreat. |
| `empty_glass` | `EmptyGlassTask` | Require a held glass with liquid at the sink. Plan the tip with the wrist joints only, check that the rim is over the basin whenever the tilt exceeds 60°, replay it, and turn back along the same path. |
| `store_glass` | `StoreGlassTask` | Require an empty glass. Use the glass storage approach and bounded RRTConnect recovery, verify upright glass in the blue sink tray, release, open the fingers and retreat. |

Both placement subtrees use `PrepareSortingPlacement` for preconditions and planning, and `LeavePlacement` for the retreat. Conditions and planner recovery are visible in the XML; see [BT architecture](BT_ARCHITECTURE.md). The low-level collision, rigid attachment, restoration after planning queries and path replay are shared with the existing runners. Placement consumes the session assignment and records completion only after a detached pose check. `VerifyGoal` checks the completed sorting goals, no remaining assignments, an empty gripper and independently queried final object poses.

The can pickup base is `(0.300, -0.030)` m and the glass pickup base is `(0.500, 0.370)` m. Problem 2 uses one Kautham scene for the full eleven-action chain. Problem 3 starts with Tiago at the recycling station and the glass in its tray, and ends with Tiago back at the can pickup. See [execution evidence](BT_EXECUTION_TEST.md).
