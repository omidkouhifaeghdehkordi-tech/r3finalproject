# Complete can transfer: current Milestone 6B result

**Geometric Kautham transfer tested on 2026-11-25.** The 6A can/gripper discrepancy was caused by our FK omitting the Tiago URDF root-to-`base_link` fixed 0.0985 m translation. The corrected check measured at most 0.000000891 m and 0.000001101 rad local error across the final main BT's attached paths. PICK, loaded MOVE, PLACE, detachment, postrelease retreat and final PDDL goal verification ran through the real BehaviorTree.CPP engine and returned `SUCCESS`. The can ended at `(1.170000315,-0.399999976,0.909999669)` m, upright with 90° yaw relative to its initial azimuth. See [attachment diagnosis](ATTACHMENT_TRANSFORM_DIAGNOSTIC.md), [BT execution evidence](BT_EXECUTION_TEST.md), and [BT architecture](BT_ARCHITECTURE.md). Physical grip force, gravity-supported tabletop contact and screenshots remain pending.

The runner now executes and collision-checks actual returned arm, base and release-retreat waypoints. Kautham path simplification was disabled after simplified PLACE and loaded base paths failed real waypoint collision checks; loaded paths are also prechecked before motion. `./scripts/run_can_transfer.sh --stage full` and `./scripts/run_bt_problem1.sh` are the current reproduction commands, with the server running separately.

## Historical Milestone 6A record (2026-11-24)

**Status: BLOCKED at attached arm retreat.** A service-level PICK → MOVE → PLACE sequence reached the target and detached the can, but a later independent URDF forward-kinematics check found a 0.10897 m change in the can's transform relative to `gripper_link` during arm retreat. The strict runner now stops there. The earlier `PASS FULL TRANSFER` line in the raw log predates this check and is **not** accepted as a verified rigid-grasp transfer. No Behavior Tree has been implemented.

## Reproduction

From the project root, with the course ROS workspace built as in [ROS runtime setup](ROS_RUNTIME_SETUP.md):

```bash
./scripts/run_kautham_ros_server.sh
# in another terminal:
./scripts/run_can_transfer.sh --preflight
./scripts/run_can_transfer.sh --stage attach
./scripts/run_can_transfer.sh --stage retreat
./scripts/run_can_transfer.sh --stage full
```

`--stage attach` passed. `--stage retreat` and `--stage full` currently report `BLOCKED` at the 5 mm can/gripper translation tolerance. `--stage navigate` and `--stage place` also pass through the same guarded retreat first. The optional `--visualize --pause --delay 0.1` mode is wired to the installed Kautham ROS RViz service but has **not** been GUI verified. Do not treat it as screenshot evidence. Use separate terminals and a graphical desktop to try it; advance the prompt after inspecting PICK and MOVE. The server launch script and external ROS workspace setup are documented in `ROS_RUNTIME_SETUP.md`.

## Geometry and controls

The copied university can-2 topgrasp was rotated to the can-1 west station, base `(0.300,-0.030)` m and yaw 0°. The additive `controls/tiago_torso_arm_gripper_can1_west_source.cntr` keeps the source coupled-finger mapping and changes only base offsets. The old west control has finger offset `.99`: normalized 1.0 and .5 produced physical finger joints `.04500` and `.04455` m, respectively. The source mapping produced `.04500` at 1.0 and `.04275` m at .95; .95 was collision free, while .9 collided at pickup. After that small joint-motion diagnostic, the runner reopens to 1.0 before attaching. This is a **kinematic open-finger attachment**, with no force closure claim.

The earlier PLACE collision was the attached can against the left finger. The source recycling control maps normalized .5 to physical .0225 m, closing the finger into the can. At arm home and place goal, .5/.75/.9 collided; fully open 1.0 was collision free. No collision filter or model geometry was changed. With the finger open, RRTConnect Range 0.1 failed one 15 s trial and solved at 30 s. It moved the can to `(1.1700003,-0.39999998,0.90999967)` m, detached with under 1 mm pose change and solved a postrelease arm retreat; the can remained at that position. This is a valid **Kautham service-level target result**, but does not by itself establish physical tabletop support. The kitchen is one mesh and no GUI contact screenshot has been captured.

## Actual planner paths and the remaining defect

`PathDofNames` returned 41 full-state names: 7 base pose fields, then 34 joints. `GetPath(false)` returned a 53-state loaded mobile route in the recorded run. The prototype replay converted each returned base pose to the active three normalized controls, collision-checked all 53 states and applied them in order. The can maintained its **base-relative** position and orientation to numerical precision and reached `(1.3083019,-1.0377403,0.3974075)` m. The two 53-state CSVs and raw run logs are in [Milestone 6A evidence](evidence/kautham/milestone6a/). Path length is stochastic; the previous 765-state run was a different solve.

The independent check expands our copied Tiago xacro, computes `base_link` → `gripper_link` from the returned robot joints, and compares the can's 6D local pose before and after attachment. The 5 mm lift passed. At arm-retreat endpoint the local position changed from approximately `(0.00085,-0.02236,-0.14928)` to `(-0.00615,-0.09715,-0.22823)` m, a 0.10897 m discrepancy, while relative orientation remained nearly constant. Replaying the **actual 576-state arm retreat** in a diagnostic still crossed the 5 mm discrepancy threshold at state 5. The mismatch is thus not explained by a direct endpoint jump. This could be a Kautham attachment or FK interpretation issue; neither cause is yet proven. The runner stops on it and will not proceed to MOVE/PLACE automatically.

Raw evidence: `retreat_fk_diagnostic_20261124.txt`, `arm_path_rigid_transform_probe_20261124.txt`, `full_transfer_20261124.txt`, `loaded_path_*.csv`, `place_finger_collision_probe.txt`, and `place_open_30s_success.txt`. The latter two are isolated diagnostics, and the older full-run log predates the FK guard. No visual gripper or surface-contact evidence exists yet.

## Next geometry investigation

Compare the Kautham-published `gripper_link` transform in RViz/TF with the xacro FK at the pickup and several arm-retreat states. Determine whether Kautham's attachment transform itself drifts or the independent FK uses a different link convention. If the former, adjust the attachment workflow with an official supported operation; if the latter, fix the verifier and rerun the strict full sequence. Then replay and check every arm, base and placement path state, inspect tabletop contact visually, and retain screenshots before claiming Problem 1 executable.
