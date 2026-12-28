# Sorting PDDL to Behavior Tree mapping

Both problem trees include `sorting_subtrees.xml` and use the same ROS stage session. The stage server compares each action's ports with the independently validated saved plan at the current cursor. A successful action advances the cursor after its runtime checks complete.

| Saved action | BT entry | Runtime checks |
| --- | --- | --- |
| `classify_for_sorting` | `ClassifyForSorting` | Check the known ontology-derived route, PDDL permissions and station roles, pending status, empty gripper and observed pickup poses. Record the assignment in the scene session. |
| `pick_for_sorting` | `PickForSortingTask` | Require the recorded assignment and pick at the object-specific station. Verify grasp attachment through lift and retreat. |
| `transport_object` | `TransportObjectTask` | Check the assignment against the transport destination and verify the actual payload and rigid grasp. Replay the loaded route. |
| `return_empty` | `ReturnEmpty` | Require a released can and empty gripper. Plan from the actual post-placement robot state and keep checking the can on the return to glass pickup. |
| `recycle_can` | `RecycleCanTask` | Use the can recycling approach, validate the orange tray target, detach and verify the released can remains stable during retreat. |
| `store_glass` | `StoreGlassTask` | Use the glass storage approach and bounded RRTConnect recovery, verify upright glass in the blue sink tray, release, open the fingers and retreat. |

Both placement subtrees use `PrepareSortingPlacement` for preconditions and bounded pre-motion planning. The low-level collision, rigid attachment, restoration after planning queries and path replay are shared with the existing runners. Placement consumes the session assignment and records completion only after a detached pose check. `VerifyGoal` checks the completed sorting goals, no remaining assignments, an empty gripper and independently queried final object poses.

The can pickup base is `(0.300, -0.030)` m and the glass pickup base is `(0.500, 0.370)` m. Problem 2 uses one Kautham scene for the full nine-action chain. Problem 3 has a different initial state and is a symbolic planning test. See [execution evidence](BT_EXECUTION_TEST.md).
