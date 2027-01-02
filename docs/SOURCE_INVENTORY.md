# Source inventory and compatibility

Audit date: 2026-11-13. Original clone: `/home/costin/rob3_ws/kautham_demos` (read only); remote `https://gitioc.upc.edu/kautham/kautham_demos.git`, branch `BT_Tutorials_scenarios`, commit `186b38c6ceef0144c0a5c9e103357377c7d45f27`, clean at audit. It is **Kautham demos, not Kautham source**; its `Readme.md` explicitly says it has no Kautham code. Local `kautham_demos/models/README.md` explains xacro and mesh layout.

The requested [final work page](https://teaching.ioc.upc.edu/muar/robotics-iii/tutorials/course-index/final_work/index.html) and [scenario configuration page](https://teaching.ioc.upc.edu/muar/robotics-iii/tutorials/tamp/scenario_config/scenario_config.html) both returned access errors through the web tool on audit date. A search did not retrieve either page. This inventory uses the rubric reproduced in the project brief plus local course examples; it does **not** claim to have reviewed those pages.

All paths below are relative to the original clone's inner `kautham_demos/` directory unless noted.

| Evidence/source path | Finding and action |
| --- | --- |
| `scenarios/OMPL_geometric_demos/Tiago_BT/tiago_kitchen_scenario.xml` | XML root `Problem`; `tiago` robot, `kitchen`, `glass_1`, `glass_2`, `cokecan_1`, `cokecan_2`; `omplRRTConnect`, `tiago_torso_arm.cntr`. Unchanged copy under `scenarios/kitchen_sorting/reference/`. |
| `scenarios/OMPL_geometric_demos/Tiago_BT/controls/*.cntr` | Five control sets: `tiago_full`, `tiago_gripper`, `tiago_only_mobile`, `tiago_torso_arm`, `tiago_torso_arm_gripper`. Only the referenced torso/arm file copied into `reference/`; other controls remain candidates. |
| `scenarios/OMPL_geometric_demos/Tiago_BT/tiago_kitchen_scenario_{rrt,prm_base,with_obstacle}.xml` | Planner and obstacle variants exist. Baseline use pending GUI check. |
| `scenarios/OMPL_geometric_demos/Tiago_BT/benchmarking.xml` | Refers to `tiago_kitchen_scenario_rrt_connect.xml`, which is absent in this directory. Do not treat as successful benchmark. |
| `scenarios/OMPL_geometric_demos/Tiago_BT/pddl/manipulationdomain.pddl`, `pddl/manipulation_problem_redcan` | Simple move/pick/place example. Domain has robot, location, obstacle types; the example problem uses `redcan`, while scene ID is `cokecan_1`. Pick does not remove `(in ?obs ?from)`; its semantics need repair in a new domain. Not copied as completed work. |
| `scenarios/OMPL_geometric_demos/Tiago/tampconfig_tiago_kitchen.xml`, `taskfile_tampconfig_tiago_kitchen.xml` | Local TAMP references, from older Tiago folder; inspect runtime compatibility before reuse. No BT XML or executable action nodes found in `Tiago_BT` directory. |
| `scenarios/OMPL_geometric_demos/Tiago_BT/rviz/kautham_tiago_kitchen.rviz`, `initial_robot_config/tiago_initial_config.yaml`, `robot_joint_limits/tiago_joint_limits.yaml` | Present and copied unchanged to `reference/`. |
| `models/robots/robot_instances/tiago_robot/tiago.urdf.xacro` | Default PMB2 base, Tiago arm, PAL gripper; xacro defaults reference sibling `robot_descriptions/` folders. Copied with layout intact. |
| `models/robots/robot_descriptions/{tiago_robot,pmb2_robot,pal_urdf_utils,pal_gripper_description}/` | Selected dependent xacro, configuration and mesh families, copied intact. Branching xacro dependencies make per-file pruning risky until a resolved URDF and GUI are checked. Approximately 23 MB across the first three families. |
| `models/robots/robot_instances/tiago_dual_robot/`, `models/robots/robot_descriptions/tiago_dual_description/` | Tiago with two arms, for the comparison of the drives. Copied unchanged on 2026-12-30 from `/usr/share/kautham/demos/models/robots` of the course image `upcrobotics/jazzy-dev:roboticsIII`. It also uses the families of the row above. |
| `models/obstacles/3D-environments/kitchen/` | `kitchen.urdf` references `kitchen_simple.dae`; copied. `kitchenfloor.urdf` references `kitchenfloor.iv`; also copied in family. |
| `models/obstacles/kitchen_stuff/glass/` | `glass.urdf` references `glass.dae` and `glass.stl`; copied. |
| `models/obstacles/kitchen_stuff/cokecan/` | `cokecan.urdf` references `cokecan.dae` and `cokecan.stl`; copied. `big_can.urdf` also present. |

## Control and ID details

The copied reference problem has `RobotControl` query names `torso_lift_joint` and `arm_1_joint` through `arm_7_joint`, with normalized `init` and `goal` values. The selected `.cntr` also has root pose DOFs `X`, `Y`, `Z`, `X1`, `X2`, `X3`, wheel joints, gripper finger joints, and head joints in its offset. The other control files expose mobile and gripper modes. These are reference control names, not proof of a complete grasp action. The scene uses leading `/robots/...` and `/obstacles/...` paths as Kautham model-root conventions per local `Readme.md`, not OS absolute paths. The copied scenario's `Controls robot="/controls/tiago_torso_arm.cntr"` is likely resolved against the scenario folder in the original demo. Our copy is under `reference/controls/` and must be opened from `reference/`, not from the future authored scene location.

## Dependency and risk assessment

- ROS 2 Jazzy `xacro` expanded both the **original** and copied Tiago instance successfully. All 31 distinct mesh paths in the copied expanded URDF exist relative to the Tiago instance directory. Kautham scene validity remains unverified.
- Ubuntu 24.04.5, Python 3.12.3 and ROS 2 Jazzy are present. `kautham-gui`, `kautham`, `roscore`, `fast-downward.py`, and `validate` were not on `PATH` in the audit shell. `/opt/ros` has Jazzy and Rolling. No package was installed.
- The repository root `Readme.md` instructs opening a problem with `kautham-gui`, then adding the models path in GUI if models are missing. It says the included scenarios have been checked by the maintainers, which is not a local validation claim.
- No runnable Tiago BT action-node package or BT XML was found in this clone. The course runtime and official tutorial are therefore needed before BT integration.
- Xacro branches may reference meshes in additional folders for nondefault hardware options. Only the default instance's dependencies were copied; resolve and verify the exact generated URDF references before submission.
- No grasp transforms, destination poses, or collision-free paths have been validated. Do not choose symbolic locations or placement coordinates until GUI checks.
- Copied upstream files carry PAL Robotics and other notices; `pal_urdf_utils/urdf/camera/openni_talos.gazebo.xacro` explicitly states CC BY-NC-ND 3.0. That unused Gazebo macro was removed from our **copy** because it has unbound XML prefixes and failed static XML parsing; the original is untouched. Review all redistribution terms before publishing the model files.

## Milestone 2 follow-up

At Milestone 2, the authored `scenarios/kitchen_sorting/kitchen_sorting_kautham_problem.xml` was byte-for-byte identical to the original Tiago_BT problem. The referenced control and ancillary YAML/RViz files were copied into matching scenario folders; the unchanged `reference/` copies remain. The local `models/` hierarchy resolved all Kautham model references and 31 expanded Tiago mesh paths. Kautham was absent then; it is now installed as documented below.

## Milestone 3 follow-up

The user reports the original GUI problem loaded and its RRTConnect path completed. Kautham 5.3.0 is now installed. The project-specific XML differs from the immutable reference by removing the second can and glass to free candidate destination sites, reversing the reference arm query, and correcting `_Speed_Factor` to the installed GUI's supported `_Speed Factor` spelling. A single Kautham console run loaded and solved that custom query. GUI visualization and placement clearance remain pending. See `docs/SCENARIO_DESIGN.md` and `docs/VALIDATION_LOG.md`.


## Milestone 5A source reuse

Copied unchanged from `../kautham_demos/kautham_demos/scenarios/OMPL_geometric_demos/Tiago_BT/controls/tiago_only_mobile.cntr` to `scenarios/kitchen_sorting/controls/tiago_only_mobile.cntr`. The new base query uses the normalized station pair from `../kautham_demos/kautham_demos/scenarios/OMPL_geometric_demos/Tiago/tampconfig_tiago_kitchen.xml` (`Move` from `0.700 0.300 0.250` to `0.475 0.550 0.500`). The reference-derived arm query uses the original Tiago/Tiago_BT home and raised joint tuples; the TAMP file labels the raised tuple as a topgrasp for `cokecan_2`, not the project's `cokecan_1`. Benchmark XML follows the university Tiago_BT `benchmarking.xml` and the official SIR benchmarking tutorial. All source files remain in the separate, unmodified clone.

## Milestone 5A.2 gripper control

`scenarios/kitchen_sorting/controls/tiago_torso_arm_gripper_can1_west.cntr` is derived from the university `../kautham_demos/kautham_demos/scenarios/OMPL_geometric_demos/Tiago_BT/controls/tiago_torso_arm_gripper.cntr`; only the normalized base offset was changed to the task-derived west pickup station. `tiago_torso_arm_can1_west.cntr` likewise derives from our copied upstream torso/arm control with only that base offset changed. The upstream source remains unmodified. The reusable can-2 grasp tuple and base station are from the university Tiago `tampconfig_tiago_kitchen.xml`; transformations and test limits are documented in `CAN_TRANSFER_TEST.md`.

## Milestone 5A.3 ROS source and placement-control provenance

The separate official dependency checkout is `../ros_tamp_dependency_ws/src/task_and_motion_planning2` (meta commit `ecaca957e64e413e0c40e9332503c859b1a370ae`). Its `kautham_ros` submodule is at `77c67436dd1ab01ee22ee6acdd15a992cc0116d5`. The project does not vendor this ROS source. `scenarios/kitchen_sorting/controls/tiago_torso_arm_gripper_recycling.cntr` is a byte-for-byte copy of that checkout's `ktmpb/ktmpb_demos/OMPL_geometric_demos/Tiago/controls/tiago_torso_arm_gripper_counterA.cntr` (`cmp` exit 0). The copied control loads, but the attached can is in collision at its arm goal; it is retained only as a traceable reference for the next placement investigation. No reference control or university clone was modified.

## Messy kitchen, 30 December 2026

No new file comes from another source. `models/obstacles/kitchen_stuff/bottle/bottle.urdf` is our own model of two cylinders, because the course examples have no bottle, and `sponge/sponge.urdf` and `box/box.urdf` are our own models of one box each. `recycling_tray_long.urdf` is our own `recycling_tray.urdf` with other sizes. `kitchen_sorting_messy_kautham_problem.xml` and the control files `*_bottle_pickup.cntr` and `*_sponge.cntr` are copies of our main scene and of our control files for the glass and the can, with the new objects and the position of the new station.
