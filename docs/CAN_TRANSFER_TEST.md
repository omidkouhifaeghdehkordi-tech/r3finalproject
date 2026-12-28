# Problem 1 can-transfer geometry test — Milestone 5A.2

**Current update:** Milestone 6B corrected the FK root-frame error and completed a real Kautham ROS transfer through the Problem 1 Behavior Tree. See [BT execution](BT_EXECUTION_TEST.md). The earlier blocked results below describe prior milestone states.

This document records the Milestone 5A.2 state. The later [Milestone 5A.3 ROS attachment test](ATTACHMENT_TEST.md) now verifies attachment, attached arm motion, loaded base path solving and endpoint movement, and detachment. The recycling PLACE remains blocked by collision.

## Outcome

The can-1 pickup **arm path**, a task-aligned **empty-hand** base route, and a **static-can** recycling-side arm path solve exactly in Kautham 5.3.0. The complete PICK → MOVE → PLACE transfer is **not yet verified**. Full gripper closure intersects `cokecan_1`, and the course `kautham_ros` attach/detach interface is absent. No carried-object path, release, or stable final pose was executed.

## Source-derived stations and transforms

The university Tiago TAMP config pairs `cokecan_2=(1.170,-0.400,0.910)` with base `(1.2,-1.2,0.0055)`, yaw 90°, and a topgrasp arm tuple. Our `cokecan_1=(1.100,0.000,0.905)` differs by `(-0.070,+0.400,-0.005)` m. A pure translation of the base to `(1.13,-0.8)` caused `base_link`–kitchen collision at both arm-query endpoints. Interpolating from the source base remained valid at `(1.165,-1.0)` but became invalid at `(1.1475,-0.9)`.

Because the can is approximately cylindrical, we tested rotations of the **source object-relative base/gripper arrangement** around can-1. Rotating it −90° gives pickup base `(0.300,-0.030,0.0055)`, yaw 0°, derived from `Rz(-90°)·(0.030,-0.800)=(-0.800,-0.030)` plus can-1 XY. The source torso goal `0.900` corresponds to 0.315 m; can-1 is 0.005 m lower, so the derived torso goal is `0.885714286`, corresponding to 0.310 m. All seven arm goal controls remain the upstream values. Kautham reported no endpoint collision and found an exact arm path. A second rotated station at `(0.513,0.544)`, yaw 315°, also solved in a temporary probe; the west station is simpler and was saved. Other tested rotated stations collided with the kitchen.

`bash -lc "source /opt/ros/jazzy/setup.bash && python3 scripts/report_can_gripper_fk.py"` reproduces the optional URDF forward-kinematics check (NumPy/SciPy are installed on this host). It places the source `gripper_link` approximately `(0.0075,-0.0561,+0.1399)` m from the old can origin. The rotated west target is consequently approximately `(-0.0561,-0.0075,+0.1399)` m relative to can-1, giving world gripper-link position `(1.0439,-0.0075,1.0449)` m. This preserves the source **open-gripper** approach relationship; it does not prove contact, force closure, or successful attachment. An exploratory bounded URDF inverse-kinematics calculation from the original station and from `(1.165,-1.0)` had substantial target error and was not promoted to a grasp configuration.

| Symbolic region | Robot base station | Object center | Status |
| --- | --- | --- | --- |
| `pickup_area` | `(0.300,-0.030,0.0055)`, yaw 0°, controls `(0.550,0.495,0.000)` | Can-1 `(1.100,0.000,0.905)` | Collision-free source-derived arm approach |
| `recycling_area` | `(1.200,-1.200,0.0055)`, yaw 90°, controls `(0.700,0.300,0.250)` | Candidate can target `(1.170,-0.400,0.910)` | Static-can arm approach solved; release/support unverified |

These two robot stations are about **1.48 m** apart even though the can centers are about **0.41 m** apart. A collision-checked empty-hand base route between the stations solved, so the PDDL MOVE now has a meaningful task-aligned station pair. The chosen grasps require distinct stations. This does not prove that *no* single-base solution exists or that the attached can can traverse the route. Problem 2's glass pickup remains unmapped.

## Saved Kautham probes

| Name in runner | XML | Exact observed result | Limit |
| --- | --- | --- | --- |
| `pickup-arm` | `problem_01_can1_west_arm_approach.xml` | Exact solution, no endpoint collision warning | Open-gripper arm approach; no grasp confirmation |
| `pickup-retreat-unattached` | `problem_01_can1_west_arm_retreat_unattached.xml` | Exact solution | Can remains static; not an attached retreat |
| `base-empty` | `problem_01_pickup_west_to_recycling_base_empty.xml` | Exact solution | Can remains at pickup; no transport |
| `place-static` | `problem_01_recycling_static_can_arm_approach.xml` | Exact solution | Can is **pre-positioned** at target in this separate test; no carried-object approach |
| `place-retreat-static` | `problem_01_recycling_static_can_arm_retreat.xml` | Exact solution | Static can remains at target; no detach operation |
| `gripper-partial` | `problem_01_can1_west_gripper_partial_close.xml` | Exact solution to normalized finger `0.500` | Clearance only; no secure grasp proof |
| `gripper-full-collision` | `problem_01_can1_west_gripper_closure_probe.xml` | **Failed**: goal collision, left finger versus can-1; no solution | Expected diagnostic, collision checking retained |

The upstream Tiago coupled-finger control was adapted to the west base as `controls/tiago_torso_arm_gripper_can1_west.cntr`. The expanded PAL gripper URDF has `gripper_link` and left/right finger joints with physical range `0–0.045` m; normalized `1` is fully open and `0` fully closed in these Kautham controls. Quick collision probes at normalized goals `0.25`, `0.50`, `0.75`, `0.90` found only `0.25` in collision; the fully closed `0` goal also collided. The exact contact threshold was not measured. A Kautham path to `0.5` does not measure grip force or ensure the can follows the robot.

## Reproduce and inspect

From the project root:

```bash
./scripts/run_can_transfer_checks.sh --check
./scripts/run_can_transfer_checks.sh --status
python3 scripts/derive_can_stations.py
./scripts/run_can_transfer_checks.sh --run pickup-arm
./scripts/run_can_transfer_checks.sh --run base-empty
./scripts/run_can_transfer_checks.sh --run place-static
./scripts/run_can_transfer_checks.sh --run gripper-partial
./scripts/run_can_transfer_checks.sh --run gripper-full-collision
./scripts/run_can_transfer_checks.sh --gui pickup-arm
./scripts/run_can_transfer_checks.sh --gui base-empty
./scripts/run_can_transfer_checks.sh --gui place-static
```

The runner uses `kautham-console -s` and saves unique raw logs in `docs/evidence/kautham/milestone5a2/`. Compressed copies of the initial actual console tests, including rejected configurations, are in that directory as `.console.txt.gz` files. `--gui` prints the exact file. Start `QT_QPA_PLATFORM=xcb ./scripts/run_kitchen_sorting.sh`, open that file with **File → Open**, set the project `models/` directory if prompted, then **GetPath → Start Move**. Inspect pickup gripper/can alignment, kitchen and robot clearance on the new base route, and the target can/arm alignment. Save screenshots. New GUI visuals are pending; earlier automated captures were black.

## Attachment and release dependency

`ros2 pkg list` does not show `kautham_ros`, `ktmpb`, or `downward_ros`; no local `kautham_ros_interface_python.py` or course launch file was found. The installed Kautham C++ shell header does expose `attachObstacle2RobotLink` and `detachObstacle`, but a local, non-installed compile probe stopped at the missing `Inventor/nodes/SoSeparator.h` (`libcoin-dev` is absent). Thus no attach/detach call was executed. The official [Kautham Python interface](https://sir.upc.edu/projects/kautham_tutorials/intermediate/python_interface/python_interface.html) specifies `kAttachObject`/`kDetachObject`; the [TAMP tutorial](https://sir.upc.edu/projects/kautham_tutorials/exercises/tamp/tamp.html) gives the `task_and_motion_planning2` source/build and `kautham_ros` launch flow. These are follow-up prerequisites, **not commands run during this milestone**. Once available, open the saved pickup scene, set the pickup arm endpoint, attach `cokecan_1` to `gripper_link`, verify can motion on retreat, plan the base route with the can attached, then place and query its final world pose before detachment and retreat.

A shallow visual recycling marker may later sit outside the can's footprint and gripper swept volume; a visual-only counter decal would avoid changing collision geometry. No marker was added because contact and carry have not been verified.

## Milestone 6A update (2026-11-24)

A ROS service prototype replayed all 53 states of a loaded base plan, found a collision-free open-finger placement goal, reached the proposed target and detached the can there. A subsequent strict URDF gripper-frame check found 0.10897 m translation drift during attached arm retreat. The guarded runner now stops with `BLOCKED`; the preliminary `PASS FULL TRANSFER` raw log is retained but does not establish a verified complete task. See [complete can transfer](COMPLETE_CAN_TRANSFER.md) and its raw evidence. The earlier milestone status above is historical.
