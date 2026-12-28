# Tiago kitchen baseline test

**Status: user-verified baseline execution; screenshot evidence pending.** On 2026-11-20 the user reported that Kautham 5.3.0 loaded Tiago, the kitchen and all four objects; `omplRRTConnect` returned a path with **GetPath**, and **Start Move** completed the trajectory. This was a manual user test, not an automated Codex test. No screenshot or measured planning time is in the repository.

## Provenance and preserved configuration

Source: `kautham_demos/kautham_demos/scenarios/OMPL_geometric_demos/Tiago_BT/tiago_kitchen_scenario.xml` at source commit `186b38c6ceef0144c0a5c9e103357377c7d45f27`. The authored `scenarios/kitchen_sorting/kitchen_sorting_kautham_problem.xml` is byte-for-byte identical to the unchanged copy in `reference/`. The control, initial configuration YAML, joint limits YAML, and RViz configuration are also copied unchanged into the matching scenario directories. The problem XML directly references only `controls/tiago_torso_arm.cntr`; the YAML and RViz files are supplied for later course workflows, not asserted to be loaded by this GUI problem.

The scene names one robot `tiago`, one kitchen `kitchen`, two glasses `glass_1` and `glass_2`, and two cans `cokecan_1` and `cokecan_2`. Robot xacro path is `/robots/robot_instances/tiago_robot/tiago.urdf.xacro`; obstacle URDF paths are under `/obstacles/3D-environments/kitchen/` and `/obstacles/kitchen_stuff/`. These leading slashes are Kautham model-root notation explained by the local demo README, not machine-specific filesystem paths. `scripts/validate_project.py` checks their corresponding files under this repository's `models/`.

The planner is `omplRRTConnect`, with `_Max Planning Time=15`, `Range=0.1`, `_Path Drawn (0/1)=0`, `_Simplify Solution=2`, `_Incremental (0/1)=0`, and `_Speed_Factor=5`. The user observed that Kautham warned this last parameter was unrecognized. It is preserved in the immutable reference, and corrected to `_Speed Factor` only in the custom scene after checking the installed GUI help and official Kautham documentation. These are reference values, not tuned results. The query changes normalized torso and arm controls:

| Control | Initial | Goal |
| --- | ---: | ---: |
| `torso_lift_joint` | 0.200 | 0.900 |
| `arm_1_joint` | 0.020 | 0.500 |
| `arm_2_joint` | 0.590 | 0.930 |
| `arm_3_joint` | 0.690 | 0.620 |
| `arm_4_joint` | 0.750 | 0.570 |
| `arm_5_joint` | 0.150 | 0.825 |
| `arm_6_joint` | 0.960 | 0.110 |
| `arm_7_joint` | 0.500 | 0.550 |

The control file has these eight active `<Control>` entries. Base pose, wheels, gripper, and head appear in `<Offset>` and are fixed for this query. Kautham's [GUI overview](https://sir.upc.edu/projects/kautham_tutorials/basic/overview/overview.html) says controls are normalized to `[0,1]`; do not read the numbers above as physical joint angles. The base remains available through the upstream `tiago_only_mobile.cntr` variant, but that is a later experiment and is not this query.

## Reproduce the user-verified baseline

From the project root, run `./scripts/run_tiago_baseline.sh --check`, then `./scripts/run_tiago_baseline.sh`. The script defaults Kautham to the X11 Qt backend (`QT_QPA_PLATFORM=xcb`) while allowing an environment override; the user reported that this avoided the Coin3D OpenGL assertion. In the GUI select **File > Open**, choose `scenarios/kitchen_sorting/reference/tiago_kitchen_scenario.xml`, and add this repository's `models/` folder to GUI model paths if prompted. The baseline in `reference/` has its own `reference/controls/` file. In **Problem** verify Tiago, kitchen, two glasses, and two cans. In **Control** verify torso/arm controls. In **Planner** verify `omplRRTConnect`, click **GetPath**, and then **Start Move**, following the [Kautham GUI overview](https://sir.upc.edu/projects/kautham_tutorials/basic/overview/overview.html).

Record whether the query succeeds or fails; do not alter its values without a separate documented test. Capture screenshots of the Problem tab, active controls, start and goal, and resulting path or failure message in `docs/evidence/kautham/`. Record Kautham version, exact launch command, planner message, elapsed time if shown, and any collisions or model-loading warnings in `docs/VALIDATION_LOG.md`.

## Next experiment proposal, contingent on baseline success

For mobile motion, inspect the upstream `tiago_only_mobile.cntr` and `tiago_kitchen_scenario_prm_base.xml` to choose a base route around the kitchen; verify the exact active base controls in GUI. For arm motion, retain this torso/arm query as the baseline. An obstacle variant already exists upstream as `tiago_kitchen_scenario_with_obstacle.xml`; inspect its placements and compare collision geometry before using it as a harder query. Benchmark RRT, RRTConnect, or PRM only after confirming supported configurations and one working comparable query. No obstacle or query was changed in this milestone.

