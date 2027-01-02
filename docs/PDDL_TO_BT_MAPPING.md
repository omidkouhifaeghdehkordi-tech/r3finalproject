# Sorting PDDL to Behavior Tree mapping

The main tree of each problem is built from its plan by `scripts/build_tree.py`. All nine trees include `sorting_subtrees.xml` and use the same ROS stage session. The stage server compares each action's ports with the independently validated saved plan at the current cursor. A successful action advances the cursor after its runtime checks complete.

| Saved action | BT entry | Runtime checks |
| --- | --- | --- |
| `classify_for_sorting` | `ClassifyTask` | Check the destination that HermiT inferred (`ontologies/inferred_facts.json`), PDDL permissions and station roles, pending status, empty gripper and observed pickup poses. Record the assignment in the scene session. |
| `pick_for_sorting` | `PickForSortingTask` | Ask Kautham whether the open hand can reach the object. Require the recorded assignment and pick at the object-specific station. Plan the approach from arm home. Check whether the object is in the hand, try a missed grasp up to three times, then give the object up. Verify grasp attachment through lift and retreat. |
| `transport_object` | `TransportObjectTask` | Check the assignment against the transport destination and verify the actual payload and rigid grasp. Replay the loaded route. If something stands in the way, stop and plan on from there, up to three tries. |
| `return_empty` | `ReturnEmptyTask` | Require an empty gripper and the robot at the start station. Plan the drive between any two stations from the actual robot state, and keep checking the objects that are already sorted. Stop and plan on if something stands in the way, as above. |
| `recycle_can` | `RecycleCanTask` | Use the can recycling approach, validate the orange tray target, detach and verify the released can remains stable during retreat. |
| `empty_glass` | `EmptyGlassTask` | Require a held glass with liquid at the sink. Plan the tip with the wrist joints only, check that the rim is over the basin whenever the tilt exceeds 60°, replay it, and turn back along the same path. |
| `store_glass` | `StoreGlassTask` | Require an empty glass. Use the glass storage approach and bounded RRTConnect recovery, verify upright glass in the blue sink tray, release, open the fingers and retreat. |
| `pick_blocking_object` | `PickForSortingTask` | The same work as `pick_for_sorting`. In the PDDL it also frees the object behind. |
| `recycle_item` | `RecycleCanTask` | The same work as `recycle_can`, for the can and the bottle. |
| `take_sponge` | `TakeSpongeTask` | Like picking, without a destination. |
| `carry_sponge` | `TransportObjectTask` | The same work as carrying an object. |
| `wipe_place` | `WipePlaceTask` | Require the sponge in the hand and an empty place. Plan the way to the counter, the strokes and the way back before anything moves. Refuse strokes that leave the counter by more than 1 cm. |
| `put_back_sponge` | `PutBackSpongeTask` | Place the sponge where it stood, detach it and check that it stays there. |
| `look_into_glass` | `LookIntoGlassTask` | Require the glass at its place, an empty hand and the robot in front of it. Read what is in the glass. Fail if the plan expected something else, so that the main tree plans again. |
| `look_at_place` | `LookAtPlaceTask` | Require the robot at the place and the object gone. Read whether it is dirty. A dirty place is a new goal, so the SubTree fails and the main tree plans again. |
| `open_appliance`, `close_appliance` | `OpenApplianceTask`, `CloseApplianceTask` | Require an empty hand at the station of the handle. Take the handle with up to three tries, compute the way of the hand with it, and check every state with the drawer where it is at that moment. Check that the handle stays within 3 mm of the middle of the fingers, and at the end that the appliance is open or closed. |
| `load_dishwasher` | `LoadDishwasherTask` | The same work as `store_glass`. Require that the dishwasher is open. |
| `take_out_drink` | `TakeOutDrinkTask` | Require that the fridge is open. Then the same work as `pick_for_sorting`. |
| `serve_drink` | `ServeDrinkTask` | The same work as `recycle_can`, at the place of the guest. |

All placement subtrees use `PrepareSortingPlacement` for preconditions and planning, and `LeavePlacement` for the retreat. Conditions and planner recovery are visible in the XML; see [BT architecture](BT_ARCHITECTURE.md). The low-level collision, rigid attachment, restoration after planning queries and path replay are shared with the existing runners. Placement consumes the session assignment and records completion only after a detached pose check. `VerifyGoal` checks the completed sorting goals, no remaining assignments, an empty gripper and independently queried final object poses.

The can pickup base is `(0.300, -0.030)` m and the glass pickup base is `(0.500, 0.370)` m. Problem 2 uses one Kautham scene for the full eleven-action chain. Problem 3 starts with Tiago at the recycling station and the glass in its tray, and ends with Tiago back at the can pickup. See [execution evidence](BT_EXECUTION_TEST.md).
