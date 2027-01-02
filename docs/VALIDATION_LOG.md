# Validation log

## Milestone 5B — 2026-11-21

| Command / check | Actual result |
| --- | --- |
| Open official Kautham benchmarking tutorial | Accessible; confirmed same problem except planner/parameters, `Benchmark` XML fields, `kautham-console -b`, and official OMPL SQLite converter. |
| Generate `benchmark_*.xml` from verified can-1 west arm and pickup-to-recycling empty-hand base problems | Three planner configurations per experiment: `omplRRT` Range 0.10, `omplRRTConnect` Range 0.10 and 0.05. Independent XML normalization check confirmed each set shares robot, obstacles, controls, query and all other parameters. 15 s and 10 runs set in both full benchmark XML files. |
| `./scripts/run_all_benchmarks.sh --smoke arm`, `--smoke base_empty` | Both exited 0 with one trial per configuration, real OMPL and console logs retained under `benchmarking/raw/`. Official converter parsed all three configs for each smoke log. |
| `./scripts/run_all_benchmarks.sh --run arm` | Exit 0; full raw log `benchmarking/raw/benchmark_arm_10runs_20261121T193202Z_20625.log`. Official converter found exactly 10 rows per configuration. RRT 0/10 (all status 5 timeout), RRTConnect 0.10 10/10 and 0.05 10/10 (status 6 exact). Solved-time medians 4.993 and 7.442 s for the latter two. |
| `./scripts/run_all_benchmarks.sh --run base_empty` | Kautham wrote a complete raw log `benchmarking/raw/benchmark_base_empty_10runs_20261121T194553Z_21764.log`; official converter found exactly 10 rows per configuration, all status 6 exact. The shell process printed `BENCHMARK COMPLETED` then exited 2 with a parse error because the script was edited while that Bash process was still reading it. This affected the runner exit status **after** log completion, not the 30 benchmark rows. |
| `bash -n scripts/run_all_benchmarks.sh`; rerun `./scripts/run_all_benchmarks.sh --smoke base_empty` after edit | Syntax check passed; final smoke exited 0 and saved `benchmarking/raw/benchmark_base_empty_smoke_20261121T195711Z_22793.log`. The current runner is verified. |
| Move Kautham ancillary `ompl_costin_*.console` files to `benchmarking/raw/`; run the final smoke after changing runner working directory | Six automatically generated files retained, none overwritten. New smoke `benchmark_base_empty_smoke_20261121T200022Z_23136.log` exited 0 with three planner blocks; its ancillary console appeared directly in `benchmarking/raw/`. |
| `python3 scripts/analyze_benchmarks.py <arm log> <base log>` | Exit 0; official converter created two `.db` files with 30 rows each; analysis created trial/summary CSVs and eight PNG charts. Base success was 10/10 for all configs; solved-time medians RRT 4.096 s, RRTConnect 0.10 0.931 s, RRTConnect 0.05 1.251 s. Exact data and limits in `BENCHMARK_RESULTS.md`. |
| Final `python3 scripts/validate_project.py`, `python3 -m unittest discover -s tests -q`, `bash -n scripts/run_all_benchmarks.sh`, `git diff --check` | Static validator PASS (0 issues); six tests passed; Bash syntax and tracked whitespace check passed. `./scripts/run_can_transfer_checks.sh --check` and custom scene `--check` also passed, including 31 expanded Tiago mesh references. Original `kautham_demos` checkout remained clean. |

The two full experiments benchmark **static-object can-1 arm approach** and **empty-hand base navigation**. Neither measures loaded-object traversal, finger movement, or collision-free PLACE. GUI screenshots remain pending.

## Milestone 5A.3 — 2026-11-21

| Command / check | Actual result |
| --- | --- |
| Clone `task_and_motion_planning2` recursively to sibling ROS workspace | Official meta checkout `ecaca957e64e413e0c40e9332503c859b1a370ae`, `kautham_ros` submodule `77c67436dd1ab01ee22ee6acdd15a992cc0116d5`; outside final-work repository. Original `kautham_demos` not changed. |
| `colcon build --symlink-install --packages-up-to kautham_ros` | Initial `kautham_ros` compilation failed on missing `Inventor/nodes/SoSeparator.h`; interfaces built. `sudo -n` required a password after user authorized `libcoin-dev`. Downloaded and extracted Ubuntu `libcoin-dev` locally, then rebuilt with its include path; both packages succeeded. No system package installed. Build log `/tmp/rob3_m5a3_local_coin_build.txt` is local scratch evidence. |
| Launch `ros2 launch kautham_ros kautham_ros_node.launch.py`; discover services | ROS node `/kautham_ros_node` launched; ten required `/kautham_node/*` services found with `kautham_ros_interfaces/srv/*` types. ROS `OpenProblem` accepted the project can-1 problem; `CloseProblem` completed. |
| Source interface and Tiago TAMP example inspection | Attachment request has string `obstacle_name`, `robot_name`, `robot_link_name`. Course example uses `gripper_link`, source-derived arm and mobile controls, and can-2 topgrasp. Upstream Python PICK calls attachment but does not verify its boolean response. Original Tiago TAMP demo not run because `ktmpb_client` and `downward_ros2` were not built. |
| Exploratory ROS attach / lift / retreat / loaded base probes | Attach true at west partial-finger grasp; 5 mm torso lift followed by can; full arm retreat solved with can attached; loaded mobile route solved. Absolute control-file switch failed; relative `controls/tiago_only_mobile.cntr` worked. `GetPath(true)` returned empty state vectors, whereas `GetPath(false)` returned full 41-value states. |
| Exploratory attached placement check | Switching to copied `controls/tiago_torso_arm_gripper_recycling.cntr` worked, but `CheckCollision` for arm home and place goal returned false: left gripper finger versus can. Collision query moved the displayed attached can to the target pose; no valid place plan/goal move was executed. Probe detached only to clean up. Not a successful PLACE. |
| `./scripts/check_manipulation_runtime.sh --services` | Exit 0: both packages and all ten required service types available. |
| `./scripts/run_can1_attachment_test.sh --transport` | Exit 0. Real service responses: attachment true; collision-free 5 mm lift solved and can Z rose `.905→.910`; attached retreat solved and can moved with arm; loaded route solved with 765 full path states and correct base endpoints; can rigidly followed base endpoint within 3 mm; detach true with unchanged can position; problem closed. Raw log in `docs/evidence/kautham/milestone5a3/can1_loaded_transfer_ros.txt`. This test sets solved endpoints and does not replay all path states. |
| `./scripts/run_can1_attachment_test.sh` | Exit 0 independently for the smaller attach/5 mm lift/detach sequence; raw output in `docs/evidence/kautham/milestone5a3/can1_small_lift_ros.txt`. |

The repeated planner benchmark, continuous loaded traversal, can-to-gripper 6D transform measurement, collision-free recycling placement, and BT integration remain unverified.

2026-11-13, audit shell:

| Command/check | Result |
| --- | --- |
| `git remote -v`, `git branch --show-current`, `git status --short`, `git rev-parse HEAD` in source clone | Remote `https://gitioc.upc.edu/kautham/kautham_demos.git`; branch `BT_Tutorials_scenarios`; clean; commit recorded in source inventory. |
| `cat /etc/os-release`, `python3 --version`, command checks | Ubuntu 24.04.5, Python 3.12.3; ROS 2 Jazzy present, `xacro` available; listed Kautham/planner commands absent from shell PATH. |
| Parse Tiago_BT XML variants with Python `xml.etree.ElementTree` | All five scenario XML files and benchmark XML parsed as well-formed. This does not establish Kautham validity. |
| `source /opt/ros/jazzy/setup.bash; xacro .../tiago.urdf.xacro > /tmp/tiago_baseline.urdf` | Exit 0 on original model. Mesh existence in resolved URDF not yet checked. |
| Open both official course URLs with web tool | Both returned access errors. Search did not retrieve either exact page. |

| `python3 scripts/validate_project.py` | Initial run found one unused copied upstream Gazebo xacro with unbound XML prefixes. Removed that file from our copy only. Rerun: PASS (0 issues). |
| `python3 -m unittest discover -s tests -v` | 2 tests passed, covering missing-mesh and machine-specific-path detection. |
| `source /opt/ros/jazzy/setup.bash; xacro models/robots/robot_instances/tiago_robot/tiago.urdf.xacro > /tmp/tiago_project.urdf` | Exit 0 on copied model. All 31 distinct generated mesh paths exist. |
| `git status --short`, `git ls-files | wc -l` | New local repository had untracked scaffold and 0 tracked files before staging; after `git add .`, 195 tracked files, approximately 40 MB including Git metadata. |
| `git -C ../kautham_demos status --short` | No output; original clone remains clean. |

No GUI query, PDDL planner, benchmark, BT, or ontology reasoner was run.

## Milestone 2 — 2026-11-13

| Command/check | Actual result |
| --- | --- |
| `ros2 pkg list` filtered for Kautham/KTMPB; file searches in `/home/costin`, `/opt`, `/usr/local`, `/usr/bin`; `dpkg-query` and `apt-cache policy kautham` | No Kautham executable, ROS package, library, installed Debian package, or configured `kautham` apt candidate found. ROS `ompl` is present but is not Kautham. |
| `env` GUI/ROS variables; `ls -l /tmp/.X11-unix/X0`; `xset q` | Jazzy sourced, `DISPLAY=:0`, Wayland/XWayland session present, X11 socket present; `xset q` exit 0. This confirms display connectivity, not Kautham rendering. |
| `cmp` source Tiago problem vs authored scenario, and reference vs authored scenario | Both exit 0: copied problem is byte-for-byte unchanged. |
| `bash -n scripts/check_tiago_baseline.sh scripts/run_tiago_baseline.sh` | Exit 0 after fixing nounset around ROS setup sourcing. |
| `python3 scripts/validate_project.py` | PASS, 0 issues. It checks XML syntax and local model/control references, not Kautham semantics. |
| `python3 -m unittest discover -s tests -v` | 2 tests passed. |
| `./scripts/run_tiago_baseline.sh --check` | Exit 1 as intended: scenario, XML references, ROS, 31 expanded URDF meshes, and display passed; `kautham-gui` failed availability. |
| `./scripts/run_tiago_baseline.sh` | Exit 1 with useful preflight error; GUI was not launched. |
| Invoke the absolute script path with `--check` from `/tmp` | Same expected exit 1 solely for missing Kautham; project-root detection worked. |
| `git -C ../kautham_demos status --short` | No output; source clone remains clean. |
| `git diff --check`; `bash -n` on both new scripts | Both exit 0 when run from the project repository. A `git diff --check` attempt from `/tmp` was invalid because `/tmp` is not a Git repository; the correctly scoped rerun passed. |

**Pending manual test:** open authored problem in Kautham, verify scene and query, click GetPath and Start Move, then attach real screenshots and record result. No path or runtime result is claimed.

## Milestone 2 user follow-up and Milestone 3 — 2026-11-20

| Check | Actual result and source |
| --- | --- |
| Baseline GUI with `QT_QPA_PLATFORM=xcb ./scripts/run_tiago_baseline.sh` | **User-reported manual result:** Tiago, kitchen, both cans and both glasses displayed; `omplRRTConnect` GetPath succeeded and Start Move completed. No screenshot or timing was supplied. Without xcb, user observed the Coin3D current-GL-context assertion. |
| Baseline `_Speed_Factor` | **User-reported warning:** current planner does not have `_Speed_Factor`. XML inspection found it in the reference and custom problem; installed Kautham 5.3.0 GUI help and official Kautham tutorial spell the supported animation setting `_Speed Factor`. Corrected only in custom XML. |
| `command -v kautham-gui`, `command -v kautham-console`, `dpkg-query -W kautham` | `/usr/bin/kautham-gui`, `/usr/bin/kautham-console`, package `kautham 5.3.0-1~urp24+1`. |
| Open the two specified course URLs | Both still returned access errors. Used the user's requirements and local official examples; also checked accessible SIR Kautham documentation for parameter spelling and console syntax. |
| `./scripts/run_kitchen_sorting.sh --check` | PASS: XML/model/control references, ROS setup, xacro expansion with 31 meshes, Kautham executable, and X11/XWayland display. Manual GUI planning remains separate. |
| One-run `kautham-console -b` on temporary benchmark XML with custom problem | Kautham loaded the custom XML and ran RRTConnect. Raw log saved as `docs/evidence/kautham/milestone3_single_query_console.txt`; run row has `solved=1`, `status=6` (Exact solution). This is one path probe, not a planner benchmark comparison. Temporary XML/log/console files were removed after retaining the raw log. |
| `./scripts/run_kitchen_sorting.sh` | Preflight passed; Kautham GUI process and window started with xcb. Desktop/window captures were black, so visual contents and custom Start Move were not verified. The launched test process was stopped; no screenshot was retained. |
| Final `python3 scripts/validate_project.py`, `python3 -m unittest discover -s tests -v`, `bash -n` on three launch/check scripts, `git diff --check` | Static validator PASS (0 issues), 2 unit tests passed, shell syntax and whitespace checks passed. |
| Final baseline and custom `--check` preflights | Both PASS, including 31 resolved Tiago mesh references. |
| XML comparison script and `cmp` against university problem | Baseline objects: kitchen, two glasses, two cans; custom: kitchen, `glass_1`, `cokecan_1`. All eight query endpoints reversed; speed value retained as 5 with corrected parameter name. Immutable reference matches university XML byte-for-byte. |
| `git -C ../kautham_demos status --short` | No output; university clone remains clean. |

After the local feature commit, `git diff --cached --check` exposed extra EOF blank lines in authored files and trailing spaces in the generated Kautham log. Authored endings were normalized. The raw log was kept byte-for-byte and exempted from Git whitespace diagnostics via `.gitattributes`. The staged check and `git diff --check HEAD~1` then passed. Static validation and both unit tests passed again.

**Milestone 3 status:** custom console path solved, custom GUI animation and destination placement clearance pending. No PDDL, ontology or BT execution was attempted.

## Milestone 3 user follow-up and Milestone 4 — 2026-11-20

| Command/check | Actual result |
| --- | --- |
| Custom Kautham GUI GetPath and Start Move | **User-reported manual result:** one can, one glass, Tiago and kitchen loaded; RRTConnect found a collision-free path and Tiago completed the arm retract. This verifies only that motion, not MOVE/PICK/PLACE. No screenshot was supplied. |
| Official course final-work URL | Access error again through the web tool. Used the user-provided rubric and local university PDDL examples; did not claim to review the inaccessible page. |
| Local planner search (`command -v`, filesystem search, Python module checks) | No Fast Downward, FF, pyperplan, VAL or equivalent planner found. |
| `git clone --depth 1 --branch release-26.6.0 https://github.com/aibasel/downward.git /tmp/robotics3_fast_downward` | Official release cloned at commit `7ea2755`; temporary local tool only, not committed or installed system-wide. |
| `/tmp/robotics3_fast_downward/build.py -j 4`; `fast-downward.py --version` | Build succeeded; reported Fast Downward 26.6, revision `7ea2755`. Host had CMake, GNU C++ and make. |
| `fast-downward.py --plan-file ... domain.pddl problem_01_single_can.pddl --search 'astar(lmcut())'` | Translator and search exit 0; solution found, 3 actions, unit-cost plan cost 3. Saved `solutions/problem_01_plan.txt`. |
| Same planner/search on `problem_02_mixed_sorting.pddl` | Translator and search exit 0; solution found, 7 actions, plan cost 7. Saved `solutions/problem_02_plan.txt`. |
| Same planner/search on `problem_03_alternative_start.pddl` | Translator and search exit 0; solution found, 5 actions, plan cost 5. Saved `solutions/problem_03_plan.txt`. |
| `python3 scripts/validate_pddl_plan.py domain problem plan` for each of the three | 3, 7 and 5 applicable actions respectively; final goals and object/gripper/robot-location invariants satisfied. This is a supported-subset action-state replay, not VAL or geometric validation. |
| `python3 -m unittest discover -s tests -v`; `python3 scripts/validate_project.py` | 6 tests passed, including rejection of invalid pickup, wrong destination and second pickup with a full gripper; static validator PASS (0 issues). |

Final rerun: all three saved plans replayed successfully (3, 7 and 5 actions), 6 unit tests passed, static project validation reported 0 issues, `git diff --check` passed, and `git -C ../kautham_demos status --short` produced no output.

The exact portable planner commands and physical limitations are in `docs/PDDL_DESIGN.md`. Plan files are genuine Fast Downward outputs. No mobile-base route, grasp, attachment, placement, BT, or ontology reasoning was executed in this milestone.


## Milestone 5A — 2026-11-20

| Command/check | Actual result |
| --- | --- |
| Read `AGENTS.md`, README, matrix, task/scenario/PDDL/BT design and validation docs; inspect custom XML, controls, URDF, upstream Tiago/Tiago_BT TAMP and benchmark references | Source can-2 topgrasp, `gripper_link`, eight-control arm home/goal and three-control base route found. No source can-1 grasp. Original clone not edited. |
| Open SIR Kautham overview, TAMP and benchmarking tutorials | All three accessible. TAMP tutorial names `kautham_ros`/`ktmpb`; current `ros2 pkg list` did not list them. |
| `kautham-console --help` | Confirmed `-s absolute_problem [models]` and `-b absolute_benchmark [models]`. |
| `kautham-console -s .../problem_01_reference_arm_approach.xml .../models` | Exit 0, `EXACT_SOLUTION`, successful path. Raw console output in `benchmarking/raw/`. Endpoint is upstream can-2 topgrasp tuple, not verified can-1 grasp. |
| `kautham-console -s .../problem_01_reference_base_route.xml .../models` | Exit 0, `EXACT_SOLUTION`, successful empty-hand mobile path. Kautham resolved base start `(1.2,-1.2,0.0055)` and goal `(-.15,.3,.0055)`. No attachment. Raw console output in `benchmarking/raw/`. |
| `kautham-console -b .../kitchen_sorting_benchmarking_smoke.xml .../models` | Exit 0; both planners configured; one run each. RRTConnect exact (`status=6`, 7.77901 s); RRT timeout (`status=5`, 15.0154 s). Raw OMPL and console logs saved under `benchmarking/raw/`. This is a smoke test only. |
| Binary STL AABB calculation from local `cokecan.stl` | 599 triangles; scaled collision bounds X `[-.03775,.03327]`, Y `[-.03680,.03422]`, Z `[-.00255,.12702]` m. Surface clearance not established. |
| `python3 scripts/validate_project.py`; `python3 scripts/check_problem1_geometry.py`; `./scripts/run_problem1_geometry_checks.sh --check`; `bash -n scripts/run_problem1_geometry_checks.sh` | Passed after fixing an initial checker implementation error; checker now validates controls, dimensions, normalized bounds, planner names, common geometry/query/parameters, benchmark references and budgets. Static checks do not prove Kautham paths. |

The 10-run comparison, can-1 grasp, attached transport, recycling placement, and GUI inspection of the new files remain pending. No full Problem 1 geometric feasibility claim is made.

| Follow-up check | Actual result |
| --- | --- |
| `./scripts/run_problem1_geometry_checks.sh --run base` | Exit 0 and `PATH SOLVED`; unique raw log saved. |
| First `./scripts/run_problem1_geometry_checks.sh --smoke` | Reported failure because Kautham prepended the scenario directory to an absolute output filename. Preserved the console log; changed the generated XML to use a relative output path. |
| Corrected `./scripts/run_problem1_geometry_checks.sh --smoke` | Exit 0, both planner runs completed, unique raw OMPL log saved. RRTConnect exact (8.37489 s); RRT timeout (15.1094 s). |
| ROS 2 Jazzy `xacro` on copied Tiago model, then parse expanded URDF | Exit 0; `gripper_link`, both finger joints, and seven arm joints present. |
| Final `python3 scripts/check_problem1_geometry.py`, `python3 scripts/validate_project.py`, `python3 -m unittest discover -s tests -q`, `bash -n` | Static checks PASS, six tests passed, Bash syntax passed. |
| `./scripts/run_kitchen_sorting.sh --check`, Problem 1 PDDL action-state replay | Existing scene preflight PASS including 31 URDF meshes; PDDL plan replay valid for three actions. |
| `git -C ../kautham_demos status --short` | No output; original clone clean. |

## Milestone 5A.2 — 2026-11-20

| Command / probe | Actual observation |
| --- | --- |
| `./scripts/run_problem1_geometry_checks.sh --gui arm` and `--gui base` | Both print the correct prior XML and File → Open / GetPath → Start Move instructions. New GUI visual checks are still pending. |
| Read Kautham/Tiago URDF, gripper controls, upstream TAMP config/taskfile; inspect `/usr/include/kautham/kauthamshell.h` | Upstream can-2 topgrasp and `gripper_link` identified. Installed C++ shell declares attach/detach and IK methods. |
| `ros2 pkg list` filtered for `kautham_ros`, `ktmpb`, `downward_ros`; workspace file search | None found. `PyKDL`, SciPy and `urdf_parser_py` are present; Python `kdl_parser_py` and `pykautham` absent. |
| `g++ -std=c++17 -I/usr/include/eigen3 /tmp/rob3_shell_probe.cpp -lkautham ...` | Failed at missing `Inventor/nodes/SoSeparator.h`; `libcoin-dev` is absent. No attachment call executed. |
| Translated source base `(1.13,-0.8)` arm and base probes with `kautham-console -s` | Both invalid: `base_link` in collision with kitchen; no path. Interpolated station `(1.165,-1.0)` solved, while `(1.1475,-0.9)` collided. Logs retained compressed. |
| Source-derived rotated can-1 west arm query, `kautham-console -s` | Base `(0.3,-0.03)`, yaw 0°, no endpoint collision warning, `EXACT_SOLUTION` and successful path. A second temporary rotated station `(0.513,0.544)` also solved; several other rotations collided. |
| `kautham-console -s .../problem_01_pickup_west_to_recycling_base_empty.xml .../models` | `EXACT_SOLUTION`; can remained static at pickup, so this is an empty-hand route. |
| `kautham-console -s .../problem_01_recycling_static_can_arm_approach.xml .../models` | `EXACT_SOLUTION` with can-1 **pre-positioned** at `(1.17,-.4,.91)` in separate XML. No carried-object or release motion. |
| Reversed west arm and static-target arm queries | Both `EXACT_SOLUTION`, with can static; no attached retreat was tested. |
| Coupled-finger query from normalized `1` to `0` at west can pose | Goal in collision: `gripper_left_finger_link` versus `cokecan_1`; no solution. Collision checking stayed enabled. Quick probes: `0.25` colliding, `0.5`, `0.75`, `0.9` non-colliding; saved `0.5` partial-close path solved. No physical grasp inferred. |
| `bash -lc "source /opt/ros/jazzy/setup.bash && python3 scripts/report_can_gripper_fk.py"` | Expanded the copied Tiago xacro and reproduced source gripper-link `(1.177466,-.456139,1.049918)` and rotated west target `(1.043861,-.007466,1.044918)` m. Optional NumPy/SciPy check; no collision or grip proof. |
| `./scripts/run_can_transfer_checks.sh --run pickup-arm` and `--run gripper-full-collision` | Runner correctly reported one exact path and one expected collision blocker, each with unique raw log. |
| `python3 scripts/derive_can_stations.py`, `./scripts/run_can_transfer_checks.sh --check`, `--status` | Recomputed pickup `(0.3,-.03)`, recycle `(1.2,-1.2)`, torso goal `0.885714286`, station separation `1.476` m; project/geometry/can wiring checks passed; Kautham present and `kautham_ros` absent. |

All initial Kautham console outputs (successes and rejected probes) are preserved as `.console.txt.gz` under `docs/evidence/kautham/milestone5a2/`. No visual marker was added, no PDDL or known-good scenario was changed, no full benchmark was run, and no BT/ontology was authored.

Final Milestone 5A.2 regression run: `./scripts/run_can_transfer_checks.sh --check` PASS, `./scripts/run_problem1_geometry_checks.sh --check` PASS, custom and baseline `--check` preflights PASS (31 expanded URDF meshes), `python3 -m unittest discover -s tests -v` 6/6 passed, all three saved PDDL plans replayed validly (3, 7 and 5 actions), `bash -n` passed, and the university clone's `git status --short` produced no output. New GUI GetPath/Start Move screenshots remain pending; no complete transfer is claimed.

## Milestone 6A — 2026-11-24

| Command / diagnostic | Actual result |
| --- | --- |
| `./scripts/run_can_transfer.sh --preflight` | Static validator PASS; installed ROS packages and required Kautham services discovered. |
| `./scripts/run_can_transfer.sh --stage attach` | PASS: can attached with source-derived open-finger control; finger joints moved 0.04500 → 0.04275 m at collision-free diagnostic command .95, then reopened. No force closure inferred. |
| First service-level full transfer prototype | Replayed all 53 returned loaded mobile states, collision-free and base-relative can pose consistent; open-finger place plan solved at 30 s; detach at `(1.1700003,-0.39999998,0.90999967)` m, postrelease arm retreat solved. Raw `full_transfer_20261124.txt` says PASS, but predates independent FK check and is superseded. |
| `./scripts/run_can_transfer.sh --stage full` with strict FK | **BLOCKED, exit 2** at arm retreat: can/gripper local translation changed 0.10897 m; no MOVE/PLACE attempted by guarded run. Raw `full_transfer_strict_20261124.txt`. |
| Actual arm path replay diagnostic | Lift path 2 states held local transform; retreat path 576 states exceeded 5 mm local translation drift at state 5. Raw `arm_path_rigid_transform_probe_20261124.txt`. |
| Placement finger-collision and timeout probes | Recycling finger .5/.75/.9 collided with attached can; fully open 1.0 was collision free. One 15 s RRTConnect PLACE solve timed out; a 30 s solve succeeded and postrelease retreat preserved can target. No physical support screenshot. |
| `python3 scripts/validate_project.py` and `python3 -m unittest discover -s tests -v` | Static PASS (0 issues); six tests passed. |
| `./scripts/run_can_transfer_checks.sh --check`, `--run pickup-arm`, `--run base-empty`, `--run place-static` | Wiring checks PASS; three independent console probes found exact paths. Unique raw logs in `evidence/kautham/milestone5a2/`. |
| `python3 scripts/validate_pddl_plan.py` for all three saved domain/problem/plan sets | VALID: 3, 7 and 5 applicable actions, goals and invariants satisfied. |
| `./scripts/run_can1_attachment_test.sh --transport` | Existing legacy regression passed; solved 764-state loaded route and moved to base endpoint. This test does **not** check the independent can/gripper transform and does not override the strict blocker. |

No new RViz screenshots were taken. Source `kautham_demos` and external course ROS source were not modified. See `COMPLETE_CAN_TRANSFER.md` for the geometry and interpretation.

## Milestone 6B — 2026-11-25

| Command / diagnostic | Actual result |
| --- | --- |
| Native Kautham link probe and independent URDF FK | Kautham attached-link pose and corrected FK agreed at pickup, 5 mm lift and arm retreat. The old FK omitted Tiago's fixed `base_footprint_joint` (+0.0985 m world Z); rotation of that offset produced the former 0.10897 m apparent local can/gripper drift. Native probe and corrected-link output are in `evidence/kautham/milestone6b/`. |
| `./scripts/run_can_transfer.sh --diagnose` | PASS across 501 real retreat states: maximum 0.00000077 m translation and 0.00000138 rad rotation error relative to the initial can/gripper transform. `attachment_diagnostic.txt` and waypoint CSV retained. The original 6A failing log remains under `evidence/kautham/milestone6a/`. |
| `./scripts/run_can_transfer.sh --stage full` | Final strict rerun PASS; `evidence/kautham/milestone6b/full_final_strict.txt`. Replayed 4 attached lift, 137 attached retreat, 71 loaded base, 718 attached placement and 1306 postrelease retreat states. Final detached can `(1.170000315,-0.399999976,0.909999669)` m; upright tilt below displayed precision; no collision failures. Earlier simplified paths correctly failed at PLACE state 9/26 and loaded base state 38/54; failures retained and path simplification disabled for attached motions. |
| `./scripts/run_bt_problem1.sh --tree TestPick`, `TestMove`, `TestPlace` | All three genuine BehaviorTree.CPP 4.11.0 SubTree tests returned `BT RESULT: SUCCESS` using the Kautham ROS services and real path replay. Each tree starts a fresh scenario; Move includes Pick prerequisite, Place includes Pick and Move. Traces in `evidence/behavior_trees/milestone6b/`. |
| `./scripts/run_bt_problem1.sh` | Main PDDL Problem 1 BT returned `BT RESULT: SUCCESS`; final trace `KitchenSortingProblem1_20261125T093746Z_19087.bt.txt` plus matching server log. Replayed 4 lift, 144 retreat, 77 loaded base, 669 placement and 1130 postrelease states. Maximum attached local error across those CSVs: 0.000000891 m / 0.000001101 rad. Final can pose and detached, upright, collision-free robot goal independently checked. |
| `./scripts/run_bt_problem1.sh --inject-place-plan-failure-once` | Controlled pre-motion PlanPlace failure triggered a bounded built-in BT retry; second real plan and final goal succeeded. This tests recovery logic, not stochastic planner reliability. Trace `KitchenSortingProblem1_20261125T093512Z_18704.bt.txt`. |
| `./scripts/run_can1_attachment_test.sh --transport` | Legacy service regression exit 0; solved a 764-state loaded route and detached at its endpoint. This older test does not replay waypoints or prove PLACE; raw `evidence/kautham/milestone6b/legacy_attachment_transport_regression.txt`. |
| `python3 scripts/validate_project.py`; `python3 -m unittest discover -s tests -q`; three `validate_pddl_plan.py` saved-plan replays | Static PASS (0 issues); 6 unit tests passed; PDDL plans valid with 3, 7 and 5 applicable actions. Validator skips generated `build/` files, which initially caused a false machine-path finding. An initial replay command used a nonexistent `.plan` filename; rerun with the actual `problem_01_plan.txt` passed. |
| `./scripts/run_can_transfer_checks.sh --check`; `./scripts/run_can_transfer.sh --preflight`; `./scripts/check_bt_runtime.sh`; `python3 -m py_compile` on six changed Python helpers; `bash -n` on four 6B shell wrappers; `git diff --check` | All PASS. BT executor built against installed BehaviorTree.CPP 4.11.0; required ROS packages and Kautham services available. University `kautham_demos` and `task_and_motion_planning2` source worktrees clean. |

The selected RRTConnect Range `0.1` comes from the earlier arm and **empty-hand** base benchmark; loaded navigation succeeded in the runs above but has no repeated loaded-object benchmark. The official Robotics III BT and final-work page fetches were inaccessible; implementation used installed BehaviorTree.CPP, installed Kautham ROS interfaces and locally available course examples. RViz execution and screenshots remain pending; the CLI traces establish Kautham state changes, not physical grip force or gravity-supported placement.

## Milestone 7 ontology — 2026-11-26

| Command / check | Actual result |
| --- | --- |
| Open official Robotics III final-work URL via browsing tool | Inaccessible. Requirements used from the user's reproduced assignment and local project records; no inaccessible page content is claimed. The official [Protégé getting-started guide](https://protegeproject.github.io/protege/getting-started/) was accessible and used for manual GUI instructions. |
| `command -v protege`; local Protégé/JAR search | No Protégé Desktop executable/install found. Java was present (`openjdk 21.0.13.1`). No GUI ontology or screenshot result is claimed. |
| `python3 -m pip install --disable-pip-version-check --no-deps --target /tmp/rob3_m7_owlready2 owlready2==0.51` | Completed in `/tmp` only; no global/system package changed and no dependency vendored. The bundled HermiT manifest reports version `1.3.8.1099`. |
| `PYTHONPATH=/tmp/rob3_m7_owlready2 python3 scripts/build_ontology.py` | Generated one schema and three standalone RDF/XML OWL initial snapshots from exact PDDL and active scene IDs. No PDDL, scene, robot, benchmark or BT source was modified. |
| `python3 scripts/validate_ontology.py` | PASS: RDF/XML syntax, IRI/schema, all six predicate mappings, models and exact PDDL initial facts (8/10/10) checked; no mixed initial facts. |
| `PYTHONPATH=/tmp/rob3_m7_owlready2 python3 scripts/validate_ontology.py --reason --negative-test` | PASS: real HermiT classified can as `RecyclingCandidate` in all three snapshots and glass as `GlassStorageCandidate` in Problems 2/3, with neither candidate directly asserted. Shared schema inferred no candidate. All four files consistent. Temporary contradictory can/glass and empty-hand/holding assertions were detected as inconsistent. Raw transcript `docs/evidence/ontology/milestone7_reasoning_20261126.txt`. |
| `python3 -m unittest discover -s tests -q` | 9 tests passed, including regression checks for exact snapshot fact coverage and rejection of an asserted candidate type. |
| Regenerate four OWL files and compare before/after `sha256sum` | Byte-for-byte identical; generator is deterministic for the current PDDL and scene. |
| `python3 scripts/validate_project.py`; replay all three saved PDDL plans | Project static PASS (0 issues); plans valid with 3, 7 and 5 applicable actions. |
| `./scripts/run_kautham_ros_server.sh` then `./scripts/run_bt_problem1.sh` | Unchanged Problem 1 BehaviorTree.CPP integration returned `BT RESULT: SUCCESS` and `VerifyGoal: PASS`. Replayed 137 attached retreat, 69 loaded-base, 1287 placement approach and 911 postrelease retreat states. Final can `(1.170000315,-0.399999976,0.909999669)` m. Raw trace `docs/evidence/behavior_trees/milestone6b/KitchenSortingProblem1_20261126T135905Z_7543.bt.txt`, matching server log and five waypoint CSVs. Server stopped cleanly afterward. |

Protégé Desktop opening, GUI reasoning and genuine screenshots remain pending. The ontology reasoning is programmatically verified but the screenshots required by the professor are not yet present. The worktree already contained an RViz config change and new Milestone 6B visual-run logs before the ontology branch was created; they were preserved and excluded from this milestone's changes.

## Visual-run handoff evidence reviewed on 2026-11-26

Two previously uncommitted 2026-11-25 BT runs returned `SUCCESS`; their matching stage logs end with `VerifyGoal: PASS`. One of them explicitly loaded the RViz scene through Kautham. A third run has no final BT result and shows an invalid ROS context during placement replay; it is retained as an interrupted-run diagnostic. The saved RViz YAML parses successfully and removes stale scene object entries, but contains user-specific camera/window settings. No screenshot was found or newly captured. Exact filenames and interpretation are in `BT_EXECUTION_TEST.md`; these files were preserved for teammate handoff.

## Milestone 8A sorting containers — 2026-11-26

| Command / observation | Actual result |
| --- | --- |
| `python3 scripts/check_sorting_containers.py` | PASS: both URDFs have five matching visual/collision box links, both active scenes reference their local models at the intended coordinates, original can/glass and exact PDDL locations remain. Measured counter top z=0.902256 m, tray underside gap 0.001044 m, can collision bottom z=0.907450 m and tray floor top z=0.904300 m. Static AABBs do not overlap. |
| `./scripts/run_kitchen_sorting.sh --check`; `python3 scripts/validate_project.py` | GUI preflight PASS including 31 Tiago mesh paths and X11; project static PASS (0 issues). |
| `kautham-console -s "$PWD/scenarios/kitchen_sorting/problem_01_can1_west_gripper_partial_close.xml" "$PWD/models"` | Exit 0, active scene loaded and `EXACT_SOLUTION found`; raw `docs/evidence/kautham/milestone8a/active_scene_console.txt`. |
| `./scripts/run_kautham_ros_server.sh` then `./scripts/run_bt_problem1.sh` | **BT RESULT: SUCCESS**, `VerifyGoal: PASS` with both real tray obstacles. Replayed 4 attached lift, 110 attached retreat, 73 loaded base, 1352 attached placement and 995 postrelease arm retreat states; no collision failure. Final detached upright can `(1.170000315,-0.399999976,0.909999669)` m. Raw `problem1_bt_with_trays_attempt1.txt` and matching 19:14:44 BT/stage/CSV logs. |
| `./scripts/run_bt_problem1.sh --visualize --delay 0.02` | Three additional full visual runs ended `BT RESULT: SUCCESS` and `VerifyGoal: PASS`. RViz subscribed to `/kthm/recycling_tray/robot_description` and `/kthm/glass_storage_tray/robot_description`; a genuine RViz window capture was saved as `rviz_trays_during_loaded_transfer.png`. The shallow trays are small in the view; no final-state screenshot was captured. |
| Kautham ROS server after first visual run | The ROS process exited with code -11 after `closeProblem`, after the successful goal verification. The next attempt failed preflight with missing `/kautham_node/OpenProblem`; restarting the server restored it. Later successful visual runs also ended with the node exiting after close. This lifecycle issue is documented, not treated as a motion collision or BT success. |
| `PYTHONPATH=/tmp/rob3_m8a_owlready2 python3 scripts/build_ontology.py`; `python3 scripts/validate_ontology.py`; `PYTHONPATH=/tmp/rob3_m8a_owlready2 python3 scripts/validate_ontology.py --reason --negative-test` | Four OWL files regenerated with actual tray fixture individuals and `marksLocation`; static snapshots still have 8/10/10 exact PDDL facts. Real HermiT inference/consistency and negative tests PASS; prior can/glass classifications preserved. Raw reasoning transcript in `docs/evidence/kautham/milestone8a/ontology_reasoning_regression.txt`. The pinned owlready2 0.51 was installed only under `/tmp` for this run. |
| `python3 -m unittest discover -s tests -q`; three saved `validate_pddl_plan.py` replays | Nine unit tests passed; saved PDDL plans remain valid with 3, 7 and 5 applicable actions. No PDDL domain, problems or plans changed. |

The Kautham [basic overview](https://sir.upc.edu/projects/kautham_tutorials/basic/overview/overview.html) was accessible and checked for scene/model conventions. Glass reachability and placement remain untested; the tray is a candidate fixture for Milestone 8B.

## Milestone 8B relocated trays and glass transfer — 2026-11-26

Historical Milestone 8A status above refers to the previous tray layout. The active orange recycling tray is centered at `(1.47,-0.58,0.9038)` m and the blue sink-side glass tray at `(0.75,1.20,0.9038)` m. Both have explicit visual and collision boxes. See [scene enhancements](SCENE_ENHANCEMENTS.md).

| Actual command or experiment | Result |
| --- | --- |
| `./scripts/run_bt_problem1.sh` against the relocated scene | **BT RESULT: SUCCESS** and independent `VerifyGoal: PASS`; 4 loaded lift, 113 attached retreat, 73 loaded base, 487 attached placement and 426 postrelease retreat states replayed. Detached can after retreat `(1.470000267,-0.579999924,0.909999669)` m. Raw `docs/evidence/kautham/milestone8b/problem1_bt_relocated_trays.txt` and matching BT/stage trace. |
| `./scripts/run_glass_transfer.sh --stage pick` | PASS: real arm approach, partial finger closure, glass attachment, 5 mm lift and attached retreat. Glass/gripper six-dimensional transform stayed within submicrometre and microradian numerical drift. This is kinematic attachment, not a grip-force test. |
| `./scripts/run_glass_transfer.sh --stage full` | PASS in a no-GUI real Kautham run: pickup, loaded retreat, 58-state loaded route, attached placement, detachment, upright final glass pose and postrelease retreat. Raw `docs/evidence/kautham/milestone8b/glass_full_nongui_success.txt`; final visual success log is archived below. |
| `./scripts/run_glass_transfer.sh --stage full --visualize --delay 0.005` | **GLASS TRANSFER PASS** after 134 approach, 4 lift, 170 loaded retreat, 58 loaded base, 506 attached placement and 593 postrelease retreat states. Final glass `(0.750000060,1.199999571,0.903999448)` m, quaternion `(0.000000969,0.000000149,0.000002168,0.999999999997)` `(x,y,z,w)`, tilt `0.00000196` rad. Maximum attached arm-path local drift `0.000001029` m and `0.000001048` rad. Placement used a bounded pre-motion fallback from Range 0.10/30 s to 0.05/60 s; retreat succeeded on second bounded pre-motion plan. Raw `docs/evidence/kautham/milestone8b/glass_full_visual_success.txt`, CSVs and two genuine RViz screenshots. |
| `./scripts/run_glass_transfer.sh --stage transition` from a **seeded** post-can state | PASS: 119 collision-free empty-hand path states from can recycling base to glass pickup base; seeded can remained at recycling. This is not a continuous Problem 2 run. Raw `docs/evidence/kautham/milestone8b/problem2_seeded_return.txt`. |
| `python3 scripts/check_sorting_containers.py`; `python3 scripts/validate_project.py`; `./scripts/run_kitchen_sorting.sh --check` | PASS: model references, both tray geometries/poses, counter support, final object AABB clearances, original scene objects and exact PDDL identifiers; static project 0 issues, GUI preflight PASS. |
| `python3 -m unittest discover -s tests -q`; three `validate_pddl_plan.py` replays | 9 tests passed; saved plans replay-valid with 3, 7 and 5 actions. |
| `python3 scripts/validate_ontology.py`; `PYTHONPATH=/tmp/rob3_m8a_owlready2 python3 scripts/validate_ontology.py --reason --negative-test` | Static validation PASS for four OWL files; real HermiT consistent and prior can/glass inferred classifications preserved; both negative contradiction tests PASS. |
| `bash -n scripts/run_glass_transfer.sh`; `python3 -m py_compile` for modified Python helpers; `git diff --check`; `git -C ../kautham_demos status --short`; `git -C ../ros_tamp_dependency_ws/src/task_and_motion_planning2 status --short` | Syntax and formatting checks passed; both university source repositories had clean working trees. |
| Visual-run server after task; separate `./scripts/check_bt_runtime.sh` probe | Glass task and `problem closed` were logged, then Kautham ROS process exited with code `-11` after `closeProblem`. The same lifecycle issue was observed in 8A visual runs. Restart server before another visual run. The BT XML parsed and BehaviorTree.CPP 4.11 rebuilt, but the standalone ROS CLI service preflight did **not** pass: separate attempts reported missing `OpenProblem` or `CloseProblem` despite the node running and a service-list probe showing both names. Treat this CLI discovery result as an unresolved preflight limitation; the actual BT and glass service clients had completed their tasks. |

The complete seven-action Problem 2 Behavior Tree and a continuous can-to-glass scene handoff remain untested. The glass destination path was not part of the 60-trial benchmark. A physically secure grip and gravity-supported placement are outside the geometric Kautham result.

## Problem 2 visualization consistency investigation — 2026-11-26

| Actual check | Result |
| --- | --- |
| Source inspection: installed `kautham_ros.cpp` `srvCheckCollision` and `kautham_ros_viz.cpp` `updateRVIZ` | With visualization active, the collision service sets the queried robot configuration; the 20 Hz timer reads Kautham obstacle poses and publishes entity root transforms on `/tf_static`. The attach/detach callbacks have no separate RViz parent-frame update. |
| Process and ROS graph inspection before fresh launch | 18 stale `robot_state_publisher` executables (three visual runs × six models) and three publishers for `/kthm/glass_1/robot_description` remained after Kautham server close. Each glass root TF uses `kthm_world -> kthm_glass_1_base`. |
| `./scripts/run_kautham_ros_server.sh` with new stale-publisher cleanup | Signaled 36 old wrapper/executable processes, zero still present after 0.3 s; fresh visual session had six model publishers total and one publisher for the glass description topic. No university source was changed. |
| `./scripts/run_glass_transfer.sh --stage pose-probe --visualize --trace-rviz` with object and gripper TF timestamps checked | Diagnostic robot state was set directly to the grasp for isolation, then glass was attached. `CheckCollision` at a future retreat state moved the actual Kautham glass pose by 0.828936 m; fresh RViz glass root TF matched the query pose. Once both TF frames were fresh, RViz gripper-relative drift was only 0.00000045 m / 0.00000054 rad. Restoring prior robot controls returned the glass to its initial pose within displayed precision. Not a task execution. Raw `docs/evidence/kautham/milestone8c/glass_collision_query_tf_probe.txt`. |
| Repeated pose probe with world orientation logged | The queried glass orientation was 0.774436 rad (44.4°) from upright and returned to nearly upright after restoration. This is a temporary queried pose; this run did not show a full 90° horizontal orientation. Raw `docs/evidence/kautham/milestone8c/glass_query_orientation_probe.txt`. Startup gripper TF was unavailable at the query sample, so this run is used for world orientation only; the prior synchronized probe supplies the gripper-relative result. |
| Visual glass full-run attempt before planner-state restoration | Three retreat-planning attempts failed. The installed planner left Kautham at a sampled attached-glass pose `(1.487626,-0.153891,0.998592)` m before cleanup. No task success was claimed. Raw `docs/evidence/kautham/milestone8c/glass_planner_failure_before_restore.txt`. |
| `./scripts/run_glass_transfer.sh --stage full --visualize --trace-rviz --delay 0.005` after planner-state restoration | **GLASS TRANSFER PASS**: 160 approach, 4 lift, 143 loaded retreat, 771 loaded base, 251 attached placement, 224 postrelease retreat states; every saved waypoint collision free. Maximum attached local drift `0.000000912` m / `0.000000959` rad. Placement needed bounded pre-motion plans at Range 0.10/30 s, 0.05/60 s, then succeeded at 0.10/90 s. Final detached glass `(0.750000060,1.199999571,0.903999448)` m, upright and stable after retreat. At the storage-arm control switch Kautham/RViz glass pose was unchanged. A placement-goal collision query moved both by 0.787690 m to the future target and restoring arm-home moved both back before path replay. Raw `docs/evidence/kautham/milestone8c/glass_full_visual_after_restore.txt` and matching waypoint CSVs under `milestone8b/`. |
| `./scripts/run_bt_problem1.sh` after the visualization changes | **BT RESULT: SUCCESS**, independent `VerifyGoal: PASS`; actual can Pick, loaded Move, Place and final retreat still passed. The TF diagnostic and glass state restoration did not change this BT's motion or goal checks. New BT trace `KitchenSortingProblem1_20261126T215004Z_27284.bt.txt`, matching stage log and its linked waypoint CSVs are under `docs/evidence/behavior_trees/milestone6b/` and `docs/evidence/kautham/milestone6b/`. |
| `python3 scripts/validate_project.py`; `python3 scripts/check_sorting_containers.py`; `python3 -m unittest discover -s tests -q`; three saved PDDL plan replays; syntax and `git diff --check` | Static project and scene checks PASS, nine unit tests PASS, PDDL plans replay-valid with 3/7/5 actions, syntax and formatting PASS. |
| `git -C ../kautham_demos status --short`; `git -C ../ros_tamp_dependency_ws/src/task_and_motion_planning2 status --short` | Both university/source dependency working trees remained clean; the correction is in this project's launcher and glass runner only. |

The query-state preview produced by the university wrapper remains a visualization limitation; Milestone 9A owns arm trajectory smoothing. At the end of the preceding visual-consistency milestone the full seven-action Problem 2 BT was still pending.

## Milestone 8C continuous multi-object sorting — 2026-11-27

| Command | Observed result |
| --- | --- |
| `./scripts/run_kautham_ros_server.sh`; `./scripts/run_bt_problem1.sh` | Problem 1 regression returned `BT RESULT: SUCCESS` and `VerifyGoal: PASS`. Trace and stage log under `docs/evidence/behavior_trees/milestone1/`; subsequent wrapper runs use the corrected `milestone6b/` location. |
| `./scripts/run_bt_problem2.sh --visualize --delay 0.02` | First continuous Problem 2 run returned `BT RESULT: SUCCESS`. All seven saved PDDL actions passed in order with one `OpenProblem`, one client, actual 73-state empty-hand return, and no object seeding. Can `(1.470000267,-0.579999924,0.909999669)` m; glass `(0.750000060,1.199999571,0.903999448)` m; both detached and upright at independent final queries. Glass placement solved on Range 0.10/30 s first attempt; 0.05/60 s fallback was unused. Trace and stage log: `docs/evidence/behavior_trees/milestone8c/KitchenSortingProblem2_20261127T105845Z_32907.*`. |
| Second `./scripts/run_bt_problem2.sh --visualize --delay 0.02` | `BT RESULT: SUCCESS`; actual empty return replayed 91 states. Glass placement first Range 0.10/30 s query failed, then Range 0.05/60 s solved after state restoration. Both independent final queries returned the same detached object poses. Trace and stage log: `docs/evidence/behavior_trees/milestone8c/KitchenSortingProblem2_20261127T110307Z_33683.*`. |
| `python3 -m unittest discover -s tests -p 'test_*.py'`; Python compile and `git diff --check` | Nine tests, syntax and whitespace checks passed. |

The Kautham ROS process exited with code `-11` after `CloseProblem` following BT success, consistent with prior visual runs. This remains an upstream shutdown issue, not a failed action.

## Milestone 9A.1 motion quality — 2026-11-27

| Command | Observed result |
| --- | --- |
| `./scripts/run_bt_problem1.sh --tree TestPick --visualize --delay 0.02` before and after replay change | Both BT `SUCCESS`. Baseline attached retreat: 125 states, max normalized joint step `0.031493`, median/max move interval `0.0321/0.0590 s`, replay `4.098 s`. Improved path: 132 planner states interpolated to 275 collision-checked states, max step `0.032453` to `0.011879`, median/max interval `0.0588/0.0720 s`, replay `16.171 s`. Trace/stage logs `TestPick_20261127T161829Z_38623.*` and `TestPick_20261127T162136Z_39223.*`. |
| First `./scripts/run_bt_problem2.sh --visualize --delay 0.02` | BT `FAILURE` at glass `PlanPlace` after four bounded pre-motion queries failed. Can transfer, empty return, glass pick and loaded move passed; no glass placement or final goal was claimed. Trace/stage logs `KitchenSortingProblem2_20261127T162251Z_39715.*`. |
| Fresh second `./scripts/run_bt_problem2.sh --visualize --delay 0.02` | BT `SUCCESS` after seven actions and independent final checks: detached can `(1.470000267,-0.579999924,0.909999669)` m, detached glass `(0.750000060,1.199999571,0.903999448)` m. Glass attached placement replayed 547 validated states from 244 planner states; max normalized joint step `0.042890` to `0.011998`, attached drift at most `0.000001 m / 0.000001 rad`. Several collision-rejected interpolation candidates fell back to original paths. Trace/stage logs `KitchenSortingProblem2_20261127T163017Z_40759.*`. |
| `python3 -m unittest discover -s tests -p 'test_*.py'`, Python compile, `git diff --check` | Nine existing tests, syntax and whitespace checks passed. |

## Milestone 9A.2 runtime reliability — 2026-11-27

| Command | Observed result |
| --- | --- |
| `./scripts/run_glass_transfer.sh --stage full --playback fast` | `GLASS TRANSFER PASS`; attached placement solved at Range 0.10/30 s on first query, replayed 221 checked states with rigid error at most 0.000001 m/rad, and ended detached at `(0.750000060,1.199999571,0.903999448)` m. Evidence `docs/evidence/behavior_trees/milestone9a2/glass_targeted_fast.txt`. |
| `./scripts/run_bt_problem1.sh --playback fast` | `BT RESULT: SUCCESS`, `VerifyGoal: PASS`. Trace/stage logs `docs/evidence/behavior_trees/milestone6b/KitchenSortingProblem1_20261127T170002Z_43790.*`. |
| `./scripts/run_bt_problem2.sh --playback fast` | `BT RESULT: SUCCESS`, all seven actions in one scene, actual 79-state empty return, glass placement first Range 0.10/30 s query solved. Independent final can `(1.470000267,-0.579999924,0.909999669)` m and glass `(0.750000060,1.199999571,0.903999448)` m, both detached. Trace/stage logs `docs/evidence/behavior_trees/milestone8c/KitchenSortingProblem2_20261127T170043Z_44067.*`. |
| `./scripts/run_bt_problem2.sh --visualize --delay 0.02 --playback smooth` | `BT RESULT: SUCCESS`, all seven actions in one scene, actual 99-state empty return, first glass placement query solved. Collision preflight rejected interpolation at attached glass placement state 296/558; original 248-state valid path replayed. Independent final can/glass poses and detached states matched fast run. Trace/stage logs `docs/evidence/behavior_trees/milestone8c/KitchenSortingProblem2_20261127T170240Z_44496.*`. |
| `python3 -m unittest discover -s tests -p 'test_*.py'`; Python compile; shell syntax; `git diff --check` | Nine existing tests, syntax, and whitespace checks passed. |

Earlier visual Problem 2 placement failures had collision-free checked endpoints and unsolved planner responses on both 0.10/30 s and 0.05/60 s queries in each of two BT rounds. Recovery now bounds the BT to these two queries plus one 0.10/90 s query, with state and rigid-grasp verification before retry. The new 90 s fallback was not needed in these runs; the results do not quantify reliability. The visual Kautham server exited `-11` after `closeProblem` following the successful smooth BT; nonvisual close cycles did not crash in this session. Shutdown timer interaction is a source-based inference, without a stack trace. Restart the server before another visual run. The supported `CheckCollision` service has no query-only visualization option, so transient query previews remain.

## Milestone 8D sorting-specific actions — 2026-12-19

| Check | Observed result |
| --- | --- |
| Fast Downward 26.6 `astar(lmcut())` and independent `validate_pddl_plan.py` | All three saved plans solved and replayed to goal in 4, 9 and 6 actions. Problem 3 was a symbolic test. |
| `./scripts/run_bt_problem1.sh --tree TestInvalidAssignment` | Expected BT FAILURE at classification, `invalid sorting assignment: cokecan_1 -> glass_storage`. No pick executed. An initial development attempt stopped at startup because the goal parser assumed a conjunction. The corrected parser handled both goal forms. Trace `docs/evidence/behavior_trees/milestone6b/TestInvalidAssignment_20261219T112928Z_13136.*`. |
| `./scripts/run_bt_problem1.sh --playback smooth` | BT SUCCESS, `VerifyGoal: PASS`, all four saved actions. Can verified upright and detached at the recycling target. Trace `docs/evidence/behavior_trees/milestone6b/KitchenSortingProblem1_20261219T112944Z_13344.*`. |
| `./scripts/run_bt_problem2.sh --playback smooth` | BT SUCCESS, `VerifyGoal: PASS`, all nine actions in one scene with a 99-state actual empty return. Detached can `(1.470000267,-0.579999924,0.909999669)` m and detached glass `(0.750000060,1.199999571,0.903999448)` m. Glass placement planned on the first Range 0.10/30 s attempt. Collision-rejected glass interpolation candidates fell back to the original paths, including 273 checked attached placement states with maximum rigid drift 0.000001 m/rad. Trace `docs/evidence/behavior_trees/milestone8c/KitchenSortingProblem2_20261219T113014Z_13624.*`. |
| OWL regeneration and `validate_ontology.py --reason --negative-test` | All four files consistent. HermiT preserved the expected recycling and glass storage inferences and detected both temporary contradictions. Evidence `docs/evidence/ontology/milestone8d_reasoning_20261219.txt`. |
| Unit, syntax and whitespace checks | 10 unit tests passed, including rejection of an empty return while loaded. Python compile, shell syntax and `git diff --check` passed. |

The live tests used smooth interpolation with RViz disabled. Classification uses preverified semantic facts and the active problem's permissions. The sorting state advances on measured results, with no online perception or reasoner.

## Final runtime reliability — 2026-12-19

Runtime under test was the sorting implementation at `b21e51a`, including `e47ab56`. BT elapsed time is the first-to-last trace timestamp and includes planning and navigation. Arm replay time sums the logged arm replay intervals and excludes base replay and planning. Launcher times also include preflight and teardown.

| Test | Result | BT elapsed / arm replay / launcher | Kautham shutdown |
| --- | --- | --- | --- |
| Problem 2, `--visualize --delay 0.02 --playback smooth` | SUCCESS, 9/9 actions and VerifyGoal. 95-state empty return. | 413.716 / 186.628 / 430.065 s | Close returned, then process exited `-11`. |
| Problem 2, `--visualize --delay 0.02 --playback fast`, after server restart | SUCCESS, 9/9 actions and VerifyGoal. 93-state empty return. | 182.378 / 61.796 / 196.588 s | Close returned, then process exited `-11`. |
| Problem 1, `--playback smooth` | SUCCESS, 4/4 actions and VerifyGoal. | 46.981 / 19.890 / 68.168 s | Closed. Server stayed up. |
| Problem 1, `--tree TestInvalidAssignment` | Expected FAILURE at can-to-glass classification, before pickup. | 1.605 / 0.000 / 18.783 s | Closed. Server stayed up. |
| `python3 -m unittest discover -s tests -p 'test_*.py'` | 10/10 passed. | — | — |

Each Problem 2 run opened one scene and independently verified a detached, upright can at `(1.470000267, -0.579999924, 0.909999669)` m and glass at `(0.750000060, 1.199999571, 0.903999448)` m. Glass placement solved on the first Range 0.10/30 s query in both runs. Attached placement replayed 568 states in 33.205 s (smooth) and 236 states in 6.815 s (fast), both with maximum local error at most 0.000001 m/rad at log precision. Two glass pickup approach queries failed in the smooth run. The third succeeded within the existing approach retry budget. Smooth interpolation for the postrelease glass retreat was rejected on collision and the original checked path ran. The paths and planner times varied between runs.

The visual-only shutdown failure reproduced on both a reused server and a fresh server. Source inspection identified the RViz scene timer reading obstacle data after the close handler closes the scene, without confirming a stack trace. The supported ROS calls cannot independently stop that timer or suppress collision-query previews. Use a fresh server for each visual execution. The planner, replay, and sorting code remain as validated. [Selected BT and server output](evidence/behavior_trees/milestone9a2/final_sorting_runtime_20261219.txt).

## Milestone 9B.1 final repository cleanup — 2026-12-19

A verified full Git bundle preceded the cleanup. The sibling backup also holds the archived files and their SHA-256 manifest, the previous README, and the fresh-clone run logs. The cleanup removed three unreferenced byte-identical logs, the unused oversized can primitive and 15 empty placeholders from populated directories. Referenced duplicates and diagnostics needed to reproduce historical experiments were kept. All 35 Markdown paths, the required directory layout, the benchmark results and figures, the screenshots and source attribution were preserved. The archive includes 52 identified outputs from earlier agent runs. The other 52 untracked files remained in the original working tree.

A fresh local clone of the baseline received the staged cleanup and built the BT adapter using the documented external ROS workspace. The initial tray check found an outdated location list after the glass pickup station was introduced. The checker now reads the existing location contract. Its physical dimensions and clearance checks are unchanged.

| Fresh-clone check | Result |
| --- | --- |
| Static validator and model/configuration audit | PASS for the active setup. Resolved 18 robot references, 60 obstacle references, 18 control files, 16 benchmark problem links, two BT includes and 31 distinct mesh paths in the expanded default Tiago. Two optional upstream sensor DAE textures were already absent before cleanup and are unused by the default robot. |
| Tray geometry, shell syntax and unit tests | Tray geometry PASS after the checker correction. Shell syntax PASS. All 10 unit tests passed. |
| Saved PDDL replay and OWL reasoning | Plans of 4, 9 and 6 actions reached their symbolic goals. HermiT preserved the expected candidate inferences, and both intentional contradictions remained detectable. |
| `./scripts/run_bt_problem1.sh --playback fast` | BT SUCCESS and final sorting goal PASS. |
| `./scripts/run_bt_problem2.sh --playback fast` | Continuous BT SUCCESS, nine actions and a 132-state empty return. The 0.10/30 s and 0.05/60 s glass placement attempts failed; the existing 0.10/90 s attempt succeeded. All 1,805 attached placement states replayed with at most 0.000001 m/rad local error at log precision. Final goal verification found the can at `(1.470000267, -0.579999924, 0.909999669)` m and the glass at `(0.750000060, 1.199999571, 0.903999448)` m, both upright and detached. |
| `./scripts/run_bt_problem1.sh --tree TestInvalidAssignment` | Expected BT FAILURE before pickup. The classification node rejected `cokecan_1 -> glass_storage`. |

The headless scene closed after each live test. The external runtime dependencies were reused from the documented workspace. No benchmarking campaign or visual shutdown investigation was rerun.

## Behavior Tree restructure — 2026-12-28

Decisions, preconditions and planner recovery moved from Python into `BTs/sorting_subtrees.xml`. Both pickups now follow a planned approach from arm home; the can pickup previously placed the arm at the grasp. See [BT architecture](BT_ARCHITECTURE.md). Tests ran headless in the course environment (`upcrobotics/jazzy-dev:roboticsIII`). Times include server preflight and teardown, and most runs shared a four-core machine with up to three others.

| Test | Result | Time |
| --- | --- | --- |
| Problem 1, fast | BT SUCCESS, VerifyGoal PASS, 4/4 actions | 28 s |
| Problem 1, smooth | BT SUCCESS, VerifyGoal PASS | 27 s |
| Problem 2, fast | BT SUCCESS, VerifyGoal PASS, 9/9 actions. The loaded glass retreat failed at 0.10/30 s and 0.05/60 s, then solved at 0.10/90 s. | 181 s |
| Problem 2, smooth | BT SUCCESS, VerifyGoal PASS, 9/9 actions. Glass placement needed the same three attempts. | 204 s |
| `TestPick`, `TestMove`, `TestPlace` | BT SUCCESS | 18, 21, 27 s |
| `--inject-place-plan-failure-once` | First placement plan fails as injected, the Fallback's second setting plans it, BT SUCCESS | 29 s |
| `TestInvalidAssignment` | Expected BT FAILURE before pickup | 8 s |
| Condition replies from a stub server | "TRUE" and "FALSE" give SUCCESS and FAILURE; an error or empty reply stops the tree with exit code 2 | — |
| Unit tests and static validator | 15/15 passed, 0 issues | — |

Final poses match earlier runs: can `(1.470000267, -0.579999924, 0.909999669)` m and glass `(0.750000060, 1.199999571, 0.903999448)` m, upright and detached. Traces and stage logs are in `evidence/behavior_trees/core_fixes/`. RViz playback was not tested with the new code.

**The loaded glass retreat runs close to its 30 s limit.** Repeated planning of this one query with RRTConnect, Range 0.10 and 30 s, alternating the previous and the new code on three servers at once, solved 17/21 with the previous code (median 13.1 s) and 14/22 with the new code (median 15.6 s). Including smaller earlier rounds the totals are 25/30 and 23/37. Both versions send the same query and planner settings, and the difference may be chance, but these samples do not rule out a small effect. This query and the glass placement are not covered by the existing benchmark. Range 0.05/60 s also failed both times it was reached here, so the order of the recovery settings should be benchmarked.

## Emptying the glass — 2026-12-28

New PDDL action `empty_glass` with predicates `contains_liquid`, `is_empty` and `sink_station`, its BT subtree, an upright carry for the glass and a wrist-only pour. Problem 2 now starts with liquid in the glass and has ten actions. See [BT architecture](BT_ARCHITECTURE.md) and [PDDL design](PDDL_DESIGN.md). Tests ran in the course environment; times include server start and most runs shared the machine with two others.

| Test | Result |
| --- | --- |
| Fast Downward `astar(lmcut())` | 4, 10 and 6 actions. `empty_glass` appears only in Problem 2. All plans pass the independent replay. |
| Problem 2, headless | BT SUCCESS in 8 of 8 runs since the last motion fix (6 fast, 2 smooth), 88 to 136 s |
| Problem 2 in RViz, fast, delay 0.02 | BT SUCCESS, 241 s, on a virtual display with software rendering. [Pour sequence](evidence/behavior_trees/empty_glass/rviz_empty_glass_sequence.png) |
| Problem 1, fast, and in RViz with smooth playback | BT SUCCESS |
| `--inject-place-plan-failure-once` | BT SUCCESS after the second planner setting |
| `TestInvalidAssignment` | Expected BT FAILURE before pickup |
| Glass tilt before the pour | At most 1.1° in the headless plans checked; the limit is 5° |
| Pour | 125° in every run, lowest rim point at `(0.446, 1.234, 1.067)` m over the right basin |
| HermiT | All four ontologies consistent. `NeedsEmptying(glass_1)` inferred in Problem 2 only. Three intentional contradictions detected. |
| Unit tests and static validator | 18/18 passed, 0 issues |

Runs that failed during development, both caught by the new tilt check before any pour:

- The base control file fixes the arm at home, so changing to it moved the glass from its upright pose to 44° (2 runs). The glass now has its own base control file, and planning stops if a change of controls moves the held object.
- The 5 mm lift after the grasp was planned with Range 0.10 and tilted the glass by 5.8° (1 run). It now uses Range 0.01 and is checked before moving.

Placing the glass from the new carry pose solved in 0.1 to 1.3 s in all 30 test queries over the ten poses compared, where the old carry pose often needed 30 s or more. The RViz layout opened its window outside most screens (x = 3063) and listed objects that are not in the scene; both are fixed. Not tested: Windows with WSL, and the pour with real liquid, which Kautham cannot simulate.

## Faster planning next to the glass — 2026-12-28

First test on the target laptop (Windows, Docker Desktop with Ubuntu 24.04 in WSL): Problem 1 fast, without graphics, gave BT SUCCESS. Problem 2 in RViz sorted the can, then spent its time planning the glass approach. The attempts at 0.10/30 s and 0.05/60 s failed; the third found a path after 42.6 s, while the run was being stopped by hand. The approach had already taken 5 to 46 s in the earlier runs here.

Two causes were found with straight-line and planner tests at both stations:

- The gripper was one of the planned joints. Next to the glass, almost every sampled finger position closes the fingers onto it.
- Between arm home and the counter the arm has little room, and one search had to find that way and the grasp together.

Both empty-handed glass motions now use control files that keep the fingers open, and pass fixed arm poses: one on the approach, three on the way home from the sink. Every leg is still planned by RRTConnect with the settings from the BT.

| Planning time in full Problem 2 runs | Before | After (6 runs) |
| --- | --- | --- |
| Glass approach | 5 to 28 s, and once 76 s with a second attempt | 0.2 to 2.8 s |
| Retreat after placing the glass | 14 to 26 s | 0.3 to 2.7 s |

| Test | Result |
| --- | --- |
| Problem 2, headless | BT SUCCESS in 4 of 4 runs with staggered starts (3 fast, 1 smooth), 47 to 55 s |
| Problem 2 in RViz, fast, delay 0.02 | BT SUCCESS, 162 s, on a virtual display with software rendering |
| Problem 2 with `--inject-place-plan-failure-once` | BT SUCCESS after the second planner setting |
| Problem 1, fast | BT SUCCESS |
| `TestInvalidAssignment` | Expected BT FAILURE before pickup |
| Unit tests and static validator | 18/18 passed, 0 issues |

**Repeated runs are not always independent.** Queries sent within the same second grew identical trees, also in separate Kautham processes. This fits a planner seeded from the clock in whole seconds. Several earlier runs that were started together, including some of the 8 headless runs in the previous section, are therefore repeats, and that section overstates the evidence. Start repeated trials in different seconds.

Not tested: this change on the Windows laptop. The can motions still plan the gripper joint and took up to 10.6 s there.

## Tests on the target laptop — 2026-12-29

Windows, Docker Desktop 4.103, Ubuntu 24.04 in WSL2, course image `upcrobotics/jazzy-dev:roboticsIII`, branch `empty-glass`. The tests were run by hand on 28 and 29 December; results are from the terminal output, screenshots and a screen recording of that session.

| Test | Result |
| --- | --- |
| Problem 1, fast, without graphics | First start stopped with `Missing service: /kautham_node/CloseProblem`, before the BT began. The second gave BT SUCCESS. |
| Problem 2 in RViz, fast, delay 0.02, before the glass planning change | Can sorted; the glass approach needed 42.6 s at the third attempt and the run was stopped by hand |
| Problem 2 in RViz, fast, delay 0.02, with that change (`7855850`) | BT SUCCESS, one run |
| Protégé with HermiT, Problem 2 | `NeedsEmptying` inferred for `glass_1` ([types](evidence/ontology/protege_problem02_glass_20261229.png), [explanation](evidence/ontology/protege_problem02_explanation_20261229.png)) |
| Protégé with HermiT, Problem 3 | `GlassStorageCandidate` inferred for the empty `glass_1`, `NeedsEmptying` absent ([types](evidence/ontology/protege_problem03_glass_20261229.png)) |
| Kautham GUI, `problem_01_can1_west_arm_approach.xml`, RRTConnect Range 0.10 | Get Path found a path and Start Move showed it from the arm's start pose to the can ([start, halfway and goal](evidence/kautham/arm_approach_gui/sequence.png), taken from the screen recording) |

Not tested on the laptop: smooth playback, an injected planning failure, and Problem 2 more than once with the change.

### Startup check

The missing service on the first start came from ROS discovery: services become visible one after another, and `check_manipulation_runtime.sh --services` stopped at the first one it could not see. It now asks again for up to 30 s (`KAUTHAM_SERVICE_WAIT` changes this) and then lists everything that is missing.

| Test, in the course environment | Old check | New check |
| --- | --- | --- |
| Stand-in server that offers one service at once and the others 6 to 10 s later | 2 of 2 failed, one with the same message as on the laptop | 2 of 2 passed after 11 s |
| Services later than the time limit | Not run | Failed as intended and listed the nine missing services |
| No server | Not run | Failed as intended after 30 s |
| Real server started 0 to 2.5 s before the check | 6 of 6 passed, so the laptop failure did not occur here | 6 of 6 passed |
| Problems 1 and 2, fast, each started at the same moment as the real server | Not run | BT SUCCESS |
| `TestInvalidAssignment` | Not run | Expected BT FAILURE before pickup |

Unit tests 18/18, static validator 0 issues.

## Benchmark of the glass motions — 2026-12-29

Method, results and limits: [BENCHMARK_RESULTS.md](BENCHMARK_RESULTS.md). Raw trials: `benchmarking/raw/glass_*_20261229_?.csv`, with logs of the same name.

| Test, in the course environment | Result |
| --- | --- |
| 35 settings of six glass motions, 20 runs each | 700 complete trials. The first pass stopped early because Kautham used up the memory; 2 incomplete rounds dropped, 17 rounds measured again with new servers |
| Measured time against Kautham's own, 60 queries | 0.002 to 0.042 s longer, median 0.007 s |
| `run_glass_benchmark.sh --quick` as a normal user | Completed in 134 s with other processes running |
| `run_glass_benchmark.sh --runs 11 transport` as a normal user | Completed with two servers one after the other, 10 and 1 runs |
| Problem 2, fast, after the planner fix below | BT SUCCESS |
| Problem 2, fast, with PRM as first planner for the base in a test copy | BT SUCCESS |
| Unit tests and static validator | 18/18 passed, 0 issues |

**Kautham crashed when the planner changed right after a new control file was loaded.** The BT uses only RRTConnect, so this never happened in a task, but another planner in the XML would have stopped it. `configure_planner` now sets the new query first.

**Correction:** "Faster planning next to the glass" reports 0.2 to 2.8 s for the glass approach, from six runs. In 20 runs with a 15 s limit the same setting took up to 9.0 s and found no path in 9 of them. The BT then continues with its other settings.

Not tested: the benchmark on the Windows laptop.


## Paths that touch nothing — 2026-12-29

The three consequences of the benchmark above are applied: see "Paths that touch nothing" in [BT_ARCHITECTURE.md](BT_ARCHITECTURE.md), and "Motions next to the objects with fixed poses" in [BENCHMARK_RESULTS.md](BENCHMARK_RESULTS.md) for the measurement.

### On the target laptop, before this change

Branch `glass-benchmark`, run by hand. Results are from the two figures and the terminal output.

| Test | Result |
| --- | --- |
| `run_glass_benchmark.sh --quick`, 2 runs per setting, 5 s limit | Completed. Lifting the glass away, driving with it and tipping it: 2 of 2 usable for every setting the BT uses. One lift with RRTConnect 0.10 was refused because it would spill, one tip with RRT 0.02 found no path in time |
| Problem 2 in RViz, fast, delay 0.02 | BT SUCCESS, one run |

### In the course environment

| Test | Result |
| --- | --- |
| Benchmark, 50 settings of nine motions, 20 runs each | 1,000 trials. First setting of the BT: 140 of 140 arm paths usable, before 50 of 140 |
| Problem 2, headless, fast and smooth | BT SUCCESS in 5 of 5 runs, 39 and 41 s with the final version. The version before took 51 s under the same load, one run |
| Refusal in a full task | In one of these runs the first plan for leaving the glass touched it and was refused. The second setting solved it |
| Problem 2 in RViz, fast, delay 0.02 | BT SUCCESS in 2 of 2 runs, 123 s with the final version on a virtual display. The same command took 162 s before |
| Problem 2 in RViz, smooth, delay 0.02 | BT SUCCESS, one run, about four minutes. The three drives take 150 s of it |
| Problem 2 with `--inject-place-plan-failure-once` | BT SUCCESS after the second planner setting |
| Problem 1, fast and smooth | BT SUCCESS, one run each |
| `TestInvalidAssignment` | Expected BT FAILURE before pickup |
| `run_glass_benchmark.sh --quick` and `--can --quick` as a normal user | Completed in 147 and 85 s, running at the same time |
| Unit tests and static validator | 18/18 passed, 0 issues |

**What did not work at first.** Refusing touching paths without new poses for the can made Problem 2 slow, 131 s in one run, because the can approach needed 22 s of planning with the second setting. The first version of the finer check also reported contacts of the driving base that do not exist, because it turned the long way round at yaw 0. Both are fixed. Kautham returns paths with many more states at a small Range, 623 instead of about 120 for the can approach, which first made the visible motion slower. Playback now skips nearly identical states.

### On the target laptop, with this change

Branch `touch-free-paths`, run by hand on 2026-12-29: Problem 2 in RViz gave BT SUCCESS, one run, and the movement looked right. The quick benchmark was also started; its result was not recorded. Smooth playback and an injected planning failure were not tested there.

## One scene, settings per problem — 2026-12-29

Branch `base-cleanup`. No motion, PDDL, ontology or tree changed. What changed:

- Both trees open the main scene `kitchen_sorting_kautham_problem.xml`. Before, they opened `problem_01_can1_west_gripper_partial_close.xml`, which has the same robot limits, obstacles and planner and differs only in its control file and query. The trees set both themselves.
- `scenarios/kitchen_sorting/config/` holds a settings file for Problem 1 and Problem 2: domain, problem, plan and tree. `scripts/tamp_config.py` reads it for the start script and the stage server.
- `kitchen_sorting_benchmarking.xml` is now the reported can approach benchmark. The first benchmark, on an arm query of the course example, is kept as `kitchen_sorting_reference_arm_benchmarking.xml`.
- Outdated texts are corrected, and early notes are marked as records.

Tests in the course environment:

| Test | Result |
| --- | --- |
| Scene opened by the trees | The Kautham server log names `kitchen_sorting_kautham_problem.xml` for both problems |
| Problem 1, fast and smooth | BT SUCCESS, one run each |
| Problem 2, headless, fast and smooth | BT SUCCESS, one run each |
| Problem 2 in RViz, fast, delay 0.02 | BT SUCCESS, one run. The can ends in the orange tray and the glass in the blue one |
| Problem 2 as a normal user, with `run_kautham_ros_server.sh` | BT SUCCESS, one run |
| Problem 2 with `--inject-place-plan-failure-once` | BT SUCCESS after the second planner setting |
| `TestInvalidAssignment` | Expected BT FAILURE before pickup |
| `--problem 3`, and an unknown tree for Problem 2 | Refused before anything starts, with the available names |
| Main scene in `kautham-console` | Its own arm query is solved |
| `kitchen_sorting_benchmarking.xml` in `kautham-console` | Completed, 30 plans in 738 s, with other tests running at the same time for part of it. RRT 0.10 solved 0 of 10, RRTConnect 0.10 solved 10 of 10 (median 4.64 s) and RRTConnect 0.05 solved 10 of 10 (median 6.29 s). Same order as in November. Raw log: `benchmarking/raw/kitchen_sorting_benchmarking_20261229.log` |
| `run_problem1_geometry_checks.sh --smoke`, `run_all_benchmarks.sh --smoke arm` | Completed with the renamed files |
| `check_sorting_containers.py`, static validator, ontology checks, two plan replays | Passed |
| Unit tests | 20/20 passed, two of them new for the settings files |

Not tested at that time: this change on the Windows laptop. It ran there on 30 December, see below.

## Destination from material and use — 2026-12-29

Branch `ontology-reasoning`. No PDDL file, tree or motion changed. What changed:

- The OWL files state material, use and position. HermiT infers the destinations, both candidate classes and the sink station. Before, the files stated the destination.
- Fridge, oven, hob, sink and two materials are added.
- The Behavior Tree server reads the destinations from `ontologies/inferred_facts.json` instead of a table written by hand.

| Test | Result |
| --- | --- |
| `validate_ontology.py --reason --negative-test` with Owlready2 0.46 as a normal user in the course image, and with 0.51 | Passed: four consistent files, unknown material without destination, four contradictions found |
| Stated and inferred facts against the PDDL | Exactly the 11, 17 and 16 initial facts |
| Second method: deny each possible destination | Only the correct two lead to a contradiction, in all four files |
| Building the files twice | Identical files |
| Protégé on a virtual display | Same inferences for Problem 2, with an explanation of the can's destination |
| Problem 1 and Problem 2, headless, fast | BT SUCCESS, one run each |
| `TestInvalidAssignment` | Expected BT FAILURE before pickup: `invalid sorting assignment: cokecan_1 -> glass_storage` |
| OWL file changed without new reasoning | The server stops before anything moves and names `build_ontology.py` |
| Unit tests | 22/22 passed |
| Static validator | 0 issues |

What did not work at first: the rules had no effect in the three problem files. The cause and the check against it are in [ONTOLOGY_REASONING_TESTS.md](ONTOLOGY_REASONING_TESTS.md).

Not tested at that time: this change on the Windows laptop. It ran there on 30 December, see below.

## Tests on the target laptop — 2026-12-30

Windows laptop with WSL2 and the course image, branch `ontology-reasoning`, which also contains "One scene, settings per problem". Run by hand; the results are from the terminal output, three Protégé pictures and the user's report.

| Test | Result |
| --- | --- |
| `validate_ontology.py --reason --negative-test` | All lines PASS, with Owlready2 0.46 |
| Protégé: the can in Problem 2 before and after reasoning, and the explanation of its destination | Same as the pictures from the test machine |
| Problem 2 in RViz, fast, delay 0.02 | BT SUCCESS, one run |

## Driving costs and the order of Problem 2 — 2026-12-30

Branch `pddl-costs`. What changed:

- All four stations are linked in both directions, and driving costs the distance measured in Kautham.
- Picking and classifying do not need a link any more.
- Problem 2 sorts the glass first. Its tree has the new order, and the stage server accepts an empty drive between any two stations if it is the next step of the saved plan.
- The replay script checks the cost of a plan, and the ontology contains the distances.

No arm pose, arm planner setting, scene file or tree of Problem 1 changed.

| Test | Result |
| --- | --- |
| Trial before the change: glass first, with the can still on the counter | 2 of 2 complete runs |
| 120 base paths, ten per drive and direction | 118 usable, two refused because they touched the kitchen |
| All three problems with Fast Downward 24.06.1 (course image) and 26.6 | The same plans: 4, 11 and 6 steps with 2.29, 3.67 and 6.87 m |
| Problem 2 with the fewest steps | 10 steps, can first, 5.46 m |
| Problem 2 with a clean glass | The same plan without `empty_glass`, 10 steps |
| Five search methods on three problems | See [PDDL_DESIGN.md](PDDL_DESIGN.md) |
| Problem 2, headless | BT SUCCESS in 5 of 5 runs, four fast and one smooth |
| Problem 2 in RViz, fast, delay 0.02 | BT SUCCESS, one run of 92 s. The glass is stored while the can still stands on the counter |
| Problem 2 with `--inject-place-plan-failure-once` | BT SUCCESS after the second planner setting |
| Problem 1, headless, fast | BT SUCCESS, one run |
| `TestInvalidAssignment` | Expected BT FAILURE before pickup |
| `run_glass_benchmark.sh --quick`, `--can --quick`, `--can --runs 1 return` | Completed with the new plan |
| `validate_ontology.py --reason --negative-test` with Owlready2 0.46 and 0.51 | Passed: 21, 26 and 26 initial facts, and 12 distances per problem |
| Fresh clone as a normal user in the course image: Problem 2 with `run_kautham_ros_server.sh`, `plan_tasks.py`, `plan_tasks.py --compare`, reasoning tests, unit tests, `measure_drives.py --runs 1` | BT SUCCESS, all passed |
| Refusal in a full task | In that run the first plan for the drive back to the can touched the kitchen and was refused. The next setting solved it |
| Unit tests | 25/25 passed |
| Static validator | 0 issues |

Not tested at that time: this change on the Windows laptop, and the plan of Problem 3 on the robot. Both followed on the same day, see below. The full benchmarks were repeated with the new order later that day, see [Joints, drives and the new order](#joints-drives-and-the-new-order--2026-12-30).

## Tests on the target laptop, driving costs — 2026-12-30

Windows laptop with WSL2 and the course image, branch `pddl-costs`. Run by hand; the results are from the user's report.

| Test | Result |
| --- | --- |
| `plan_tasks.py 2` | 11 steps |
| `plan_tasks.py 2 --fewest-steps` | 10 steps |
| Problem 2 in RViz, fast, delay 0.02 | BT SUCCESS, one run. The glass is emptied and placed on the blue tray, then the can is brought to the orange tray |

## Trees built from the plans, and Problem 3 — 2026-12-30

Branch `plan-trees`. What changed:

- `build_tree.py` builds the main trees from the saved plans. For Problems 1 and 2 they have the same steps as the trees written by hand before.
- Problem 3 has a settings file, a tree and a start command.
- The scene starts in the initial state of the PDDL problem, and the goal check includes the final station of the robot.
- `--replan` and `--problem-file` run the planner first and execute the new tree.
- With `--visualize`, the robot waits until RViz has drawn the scene.

No SubTree, arm pose, motion planner setting, scene file, PDDL file, saved plan or OWL file changed.

| Test | Result |
| --- | --- |
| Problem 3 | BT SUCCESS in 8 of 8 runs: four fast, one smooth, one with `--inject-place-plan-failure-once`, and two in RViz (67 and 71 s). In RViz the glass stands in its tray from the first picture |
| RViz and the first drive | At first the robot started about 3 s before RViz had drawn the scene, so the first drive could not be seen. The run now waits for RViz. Repeated: Tiago is visible at the recycling station before it moves |
| Problem 2 from the saved tree, and with `--replan` | BT SUCCESS, one run and two runs |
| Problem 1 | BT SUCCESS, one run |
| `TestPick`, `TestMove`, `TestPlace` | BT SUCCESS, one run each |
| `TestInvalidAssignment` | Expected BT FAILURE before pickup |
| Changed problem: the glass is already clean | 10 steps without `empty_glass`, BT SUCCESS in 2 of 2 runs |
| Changed problem: Tiago starts at the recycling station | 12 steps, BT SUCCESS, one run |
| Changed problem: the can is already sorted and Tiago starts at the glass storage | 6 steps, BT SUCCESS, one run |
| Changed problem: no sink | Refused: the problem has no solution |
| Changed problem: a missing bracket | Refused: not valid PDDL, with the reason |
| Changed problem: the glass starts at the pickup station of the can | Refused before anything moves, because the arm poses are not known there |
| `run_glass_benchmark.sh --runs 1 approach` | Completed |
| Fresh clone as a normal user in the course image: Problem 3, and Problem 2 with a clean glass | BT SUCCESS, included above |
| Unit tests | 28/28 passed, three of them new |
| Static validator | 0 issues |

Not tested at that time: this change on the Windows laptop. Both runs followed on the same day, see below.

## Trees built from the plans on the target laptop — 2026-12-30

Windows laptop with WSL2 and the course image, branch `plan-trees`. Run by hand; the results are from the user's report, and both runs were filmed.

| Test | Result |
| --- | --- |
| Problem 3 in RViz, fast | BT SUCCESS, one run. Only the can is transported, to the orange tray |
| Problem 2 with a clean glass, planned and executed with `--replan --problem-file`, in RViz, fast | BT SUCCESS, one run. The glass goes to the blue tray without being emptied, then the can to the orange tray |

## Joints, drives and the new order — 2026-12-30

Branch `motion-planning`. What changed:

- The benchmark script also measures the three empty drives and the pour with all nine joints. The analysis draws the length of the drives.
- All motions of Problem 2 were measured again in the order of the present plan, glass first.
- `CONTROL_MODES.md` explains which joints each action uses.
- `problem_03_recycling_to_pickup_base_empty.xml` is a drive in the present scene for the Kautham GUI. The older base query stays: it ends about 35 cm from the present recycling station and has no trays.

No Behavior Tree, planner setting, arm pose, main scene, PDDL or OWL file changed.

| Test | Result |
| --- | --- |
| Full benchmark, 20 runs per setting, three processes at a time | 1,560 trials in 30 parts, all completed. Results in [BENCHMARK_RESULTS.md](BENCHMARK_RESULTS.md#all-motions-in-the-order-of-the-plan--2026-12-30) |
| Arm motions, first setting of the tree | 178 of 180 paths usable. The two others touched the kitchen while the arm left the glass |
| Drives, first setting of the tree | 94 of 100 paths usable. The six others touched the kitchen in the two long drives |
| Pour with RRTConnect 0.02 | Wrist 20/20, all nine joints 11/20 |
| Drive query in the Kautham GUI | Get Path found a path, Start Move followed it to the goal ([start, halfway, goal and search trees](evidence/kautham/base_drive_gui/sequence.png), [whole window](evidence/kautham/base_drive_gui/window.png)) |
| Problems 1, 2 and 3, fast | BT SUCCESS, one run each |
| `run_glass_benchmark.sh --quick` and `--drives --quick` | Completed, about 2 minutes and 45 s |
| Wrong motions for an object, and drives of two problems at once | Refused with the reason |
| Fresh clone as a normal user in the course image: `--drives --quick`, `--drives --runs 1 to_can`, Problem 2 | Completed, completed, BT SUCCESS |
| Unit tests | 28/28 passed |
| Static validator | 0 issues |

Not tested at that time: this change on the Windows laptop. It ran there on the same day, see below.

## Joints and drives on the target laptop — 2026-12-30

Windows laptop with WSL2 and the course image, branch `motion-planning`. Run by hand; the results are from the user's report and the terminal output.

| Test | Result |
| --- | --- |
| `problem_03_recycling_to_pickup_base_empty.xml` in the Kautham GUI | The drive works |
| `run_glass_benchmark.sh --drives --quick` | Completed. All 16 paths usable. Median of RRTConnect 0.10: 0.02 s for can pickup to glass pickup and 0.08 s for recycling to can pickup |

## More objects and reasons in words — 2026-12-30

Branch `explain-sorting`. What changed:

- The ontology knows whether an object is intact or broken. Two new definitions and rules lead to a cupboard and a waste bin. `more_objects.owl` has a bottle, a mug and a broken glass that Tiago does not move.
- The reason for each destination is built from the definitions and saved with the HermiT results.
- Tiago says the reason when it assigns an object to its place: in the terminal, in the stage log, and as text above the robot in RViz.
- `ask_ontology.py` answers for any object that is described by use, condition and material.

No PDDL, plan, Behavior Tree, scene, arm pose or planner setting changed. The existing OWL files only gained lines.

| Test | Result |
| --- | --- |
| `validate_ontology.py --reason --negative-test`, course image (Owlready2 0.46) and version 0.51 | All five files consistent, PDDL facts match, two cases with an unknown fact and five contradictions as expected ([output](evidence/ontology/more_objects_reasoning_20261230.txt)) |
| `ask_ontology.py` | Right place for four new objects, "I do not know" when a fact is missing, wrong or double words refused with the reason. About 0.7 s in the course image |
| Problems 1, 2 and 3, fast | BT SUCCESS, one run each with the final version. The sentence is in the terminal |
| Problem 2 in RViz, smooth | BT SUCCESS, one run. The text stands above Tiago and moves with it ([picture](evidence/behavior_trees/problem_02/rviz_tiago_explains.png)) |
| Fresh clone as a normal user in the course image: `ask_ontology.py`, the reasoning tests, Problem 2 fast | Passed, passed, BT SUCCESS |
| Unit tests | 37/37 passed; without Owlready2, 34 passed and 3 were skipped |
| Static validator | 0 issues |

RViz draws the spaces of such texts far too wide, so the text uses tabs. The gaps are still a little wide.

Not tested at that time: this change on the Windows laptop. It ran there on the same day, see below.

## Reasons in words on the target laptop — 2026-12-30

Windows laptop with WSL2 and the course image, branch `explain-sorting`. Run by hand; the results are from the user's report.

| Test | Result |
| --- | --- |
| `ask_ontology.py` for a known and for an incomplete object | Works |
| Problem 2 in RViz with the texts of Tiago | Works |

## Messy kitchen — 2026-12-30

Branch `messy-kitchen`. What changed:

- A second scene with a plastic bottle in front of the glass and a longer orange tray. The first scene is the same as before.
- A second PDDL domain with `reachable`, `blocked`, `blocks` and the action `pick_blocking_object`, and Problem 4.
- One new station, and arm poses for the bottle. The SubTrees are the same in both kitchens.
- The ontology finds that the glass is blocked. Every problem has its own OWL file, made from its settings file.
- The can gets one more arm pose at the tray, in both kitchens. The measurements showed that the bottle beside the can was in the way ([results](BENCHMARK_RESULTS.md#simple-and-messy-kitchen--2026-12-30)).

| Test | Result |
| --- | --- |
| Plan of Problem 4 | 17 steps, 9.36 m, the bottle first. Valid in the independent replay |
| Drives from and to the bottle | 78 of 80 paths usable |
| Can motions in both kitchens, bottle motions | 2,120 trials, see the results. Two series were measured twice: a wrong copy command deleted the first files before they were saved |
| Problems 1, 2, 3 and 4, fast | BT SUCCESS, one run each with the final arm poses |
| Problem 4 in RViz, smooth | BT SUCCESS, one run ([picture](evidence/behavior_trees/problem_04/rviz_messy_kitchen.png)) |
| Reasoning in the course image (Owlready2 0.46) and with version 0.51 | All six files consistent, all PDDL facts match, eight negative tests as expected ([output](evidence/ontology/messy_kitchen_reasoning_20261230.txt)) |
| `run_glass_benchmark.sh --can-messy --quick` and `--bottle --quick` | Completed, both under two minutes. The settings of the tree gave usable paths in 11 of 12 runs; one retreat from the bottle touched something |
| Fresh clone as a normal user in the course image: Problem 4 | BT SUCCESS |
| Unit tests | 42/42 passed |
| Static validator and scene checks | 0 issues |

Not tested at that time: this change on the Windows laptop. It ran there later, see the last entry.

## A new plan during the run — 2026-12-30

Branch `replanning`. What changed:

- Problem 5: the kitchen of Problem 4, but Tiago does not know that the bottle blocks the glass.
- Before every pick, in all problems, Kautham checks whether the open hand can reach the object.
- If it cannot, the server corrects the facts, plans from the present state with Fast Downward, builds a new tree, and the runtime continues with it in the same session.

| Test | Result |
| --- | --- |
| Problem 5, fast | BT SUCCESS, two runs. Three steps of the first plan, then the bottle is found, a new plan with 15 steps, and the goal is reached |
| Problem 5 in RViz, smooth | BT SUCCESS, one run ([picture](evidence/behavior_trees/problem_05/rviz_plan_again.png)) |
| The wrong belief with the settings of Problem 4, which do not allow a new plan | BT FAILURE after 7 s with the reason, as intended |
| Problem 5 with the right facts of Problem 4 | BT SUCCESS without a new plan |
| Problems 1, 2, 3 and 4, fast | BT SUCCESS, one run each. The new check found every object free |
| Ontology of Problem 5 | Consistent, PDDL facts match, the glass is not blocked in what Tiago believes ([output](evidence/ontology/wrong_belief_reasoning_20261230.txt)) |
| Fresh clone as a normal user in the course image: Problem 5 | BT SUCCESS, with the new plan |
| Unit tests | 46/46 passed |
| Static validator | 0 issues |

In Problem 3 one planned drive touched the kitchen and was refused. The next setting of the tree solved it.

Not tested at that time: this change on the Windows laptop. It ran there later, see the last entry.

## Wiping the counter — 2026-12-30

Branch `wipe-counter`. What changed:

- A yellow sponge stands in the messy kitchen. A third PDDL domain adds four actions: take the sponge, carry it, wipe a place, put it back. A place can only be wiped when its object is gone.
- Problem 6 is Problem 4 plus two clean places. Three new SubTrees and six arm poses for two strokes of 20 cm.
- New classes in the ontology: tools, and dirty, clean and cleared places.
- Brown spots in RViz show the dirty places.

| Test | Result |
| --- | --- |
| Plan of Problem 6 | 25 steps, 12.62 m. All sorting first, then the sponge is fetched once. Valid in the independent replay |
| Plans that wipe a place before its object is gone | Refused by the replay |
| Drives from and to the sponge | 100 of 100 paths usable |
| Problem 6, fast | First run: FAILURE. The arm unfolded into the counter's edge on the way to the first stroke, and no planner found a way in time. With one more pose on the way: BT SUCCESS, two runs |
| Height of the sponge during the strokes | 0.9 to 9.5 mm above the counter in all these runs. The limit is 10 mm |
| Planning the strokes, 12 plans per setting | RRTConnect 0.02 (used first): 11 usable. RRTConnect 0.05: 6. PRM: 12 |
| Problem 6 in RViz, `--playback fast` | BT SUCCESS in 4 minutes ([picture](evidence/behavior_trees/problem_06/rviz_wipe_counter.png)). An earlier run with `--playback smooth` had no error, but the test script stopped it after 8 minutes, with 19 of 25 steps done or more |
| Problems 4 and 5 with the sponge in the scene, fast | BT SUCCESS, one run each |
| Problems 1, 2 and 3, fast | BT SUCCESS, one run each |
| Reasoning in the course image | All eight files consistent, PDDL facts of all six problems match, ten negative tests as expected ([output](evidence/ontology/wipe_counter_reasoning_20261230.txt)) |
| Fresh clone as a normal user in the course image: Problem 6 | BT SUCCESS |
| Unit tests | 48/48 passed |
| Static validator and scene checks | 0 issues |

Not tested at that time: this change on the Windows laptop. It ran there later, see the last entry.

## Second robot and report — 2026-12-30

Branch `extra-report`. What changed:

- Tiago Dual drives the three empty drives of Problems 2 and 3, for a comparison with Tiago. The tasks do not use it.
- The report, the README, the requirements list and the laptop guide describe all six problems.

| Test | Result |
| --- | --- |
| Drives of Tiago and Tiago Dual | 240 trials. Tiago 118 of 120 paths usable, Tiago Dual 113 of 120. All with Range 0.05 were usable ([results](BENCHMARK_RESULTS.md#tiago-and-tiago-dual--2026-12-30)) |
| All six problems, fast, from one fresh clone as a normal user in the course image | BT SUCCESS for all six. For Problem 4 the server was started a second time: right after stopping another one, the start script still saw the old server and did not start |
| Plans of all six problems solved again in the course image | The same as the saved plans |
| Reasoning in the course image | All eight files consistent, ten negative tests as expected |
| Unit tests | 48/48 passed, also in the course image |
| Static validator and scene checks | 0 issues |

Not tested at that time: Problems 4, 5 and 6 on the Windows laptop. They ran there later, see below.

## Problems 4, 5 and 6 on the target laptop — 2026-12-30

Windows laptop with WSL2 and the course image, branch `extra-report`. Run by hand in RViz with `--visualize --delay 0.02 --playback fast`; the results are from the user's report.

| Test | Result |
| --- | --- |
| Problem 5, wrong belief | Works. Tiago says that the bottle is in the way, makes a new plan with 15 steps and reaches the goal. The picture was a little unsteady at the start, without an effect on the result |
| Problem 6, wiping | Works |
| Problem 4, messy kitchen | Works |

The motion benchmarks of the messy kitchen and the comparison with Tiago Dual ran only in the course environment, not on the laptop.

## Gaps in the report closed — 2026-12-30

Branch `extra-report`. The project was compared with the course page and with Oriol's feedback, see [PROJECT_PLAN.md](PROJECT_PLAN.md#comparison-with-the-assignment-and-the-feedback-30-december). Only documents, pictures and one Kautham query were added. The program, the PDDL, the trees and the ontology did not change.

| Test | Result |
| --- | --- |
| Plans in the report | All six are the same as the saved plans. The new plan of Problem 5 is the one from the [log of the run](evidence/behavior_trees/problem_05/KitchenSortingProblem5_20261230T045110Z_4083.server.txt). `report.pdf` has all 94 steps |
| Protégé with HermiT, `problem_06_initial.owl` | `BlockedItem` and `NeedsEmptying` inferred for the glass, `RecyclingCandidate` for the bottle, nothing for the sponge ([pictures](ONTOLOGY_REASONING_TESTS.md#the-messy-kitchen-in-protégé--2026-12-30)) |
| `problem_04_bottle_arm_approach.xml` in the Kautham window | Path found after 13.6 s and shown with **Start Move** ([pictures](evidence/kautham/messy_bottle_approach_gui/sequence.png)). In the console 1.8, 2.8 and 6.4 s |
| From the folded arm in one search, Range 0.05 | No path in 15 s, neither to the bottle nor to the pose in front of the glass, one attempt each. So the query starts beside the counter, and the trees go there first |
| All six problems, fast, fresh clones as a normal user in the course image | BT SUCCESS for all six. The first start of Problems 4 and 5 was refused, because three problems were tested side by side and the start script allows only one Kautham server on a computer. Repeated one after the other |
| Plans of all six problems solved again | The same as the saved plans |
| Reasoning in the course image | All eight files consistent, ten negative tests as expected |
| Unit tests in the course image | 48/48 passed |
| Static validator, scene checks, links in all documents | 0 issues |

Not tested: the new query in the Kautham window of the Windows laptop.

This state is kept on the branch `complete-a-to-e`. It is the version to submit if later parts are not ready.

## Tiago finds out by itself — 2026-12-31

Branch `finds-out`, made from the safe version `complete-a-to-e`, which did not change. What changed:

- Problem 7 in the messy kitchen. Tiago does not know the bottle in the way, what is in the glass, or whether the places of the can and the glass are dirty.
- A fourth PDDL domain adds two actions, `look_into_glass` and `look_at_place`. The plan assumes the best about everything that Tiago has not seen.
- If a fact turns out to be wrong, Tiago corrects it and plans again, as often as needed in one run. A dirty place becomes a new goal.
- What is really there is in `config/kitchens/`. The server reads it only when Tiago looks, and once at the end to check the result.
- The condition `WayIsBlocked` of Problem 5 is now called `FoundSurprise`, because it stands for every finding.

| Test | Result |
| --- | --- |
| Problem 7, fast, in all eight possible kitchens | BT SUCCESS in all eight, 50 to 112 s. The number of new plans is the same as in the simulation: one for the bottle, one for a full glass, and one for each dirty place, so one to four |
| `--kitchen dirty` | Three new plans: glass full, bottle in the way, place of the glass dirty. 27 steps done. The third plan was made with the glass in the hand |
| `--kitchen clean` | One new plan, for the bottle. 20 steps done, the sponge was not used ([log](evidence/behavior_trees/problem_07/KitchenSortingProblem7_20261231T132701Z_6060.server.txt)) |
| Problem 7 with the dirty kitchen in RViz | BT SUCCESS in 256 s with `--playback fast` ([picture](evidence/behavior_trees/problem_07/rviz_finding_out.png), [log](evidence/behavior_trees/problem_07/KitchenSortingProblem7_20261231T133051Z_8564.server.txt)). In two earlier attempts RViz closed after a few seconds, because the software graphics used a processor instruction that the test computer does not have. `GALLIUM_OVERRIDE_CPU_CAPS=avx` solved it. The laptop uses software graphics too, but this never happened there |
| Problems 1 to 6, fast, with the changed program | BT SUCCESS, one run each |
| All eight kitchens played through without the robot, with the real planner | All objects sorted, all places clean, and the steps and drives of the [table](PDDL_DESIGN.md#tiago-finds-out-problem-7) |
| A kitchen that does not exist, and `--kitchen` with another problem | Refused with a clear message before anything moves |
| Reasoning in the course image | All nine files consistent, PDDL facts of all seven problems match, ten negative tests as expected ([output](evidence/ontology/finding_out_reasoning_20261231.txt)) |
| Fresh clone as a normal user in the course image | BT SUCCESS for all seven problems, one after the other (Problem 7 with the dirty kitchen) |
| Unit tests, also in the course image | 57/57 passed |
| Static validator and scene checks | 0 issues |

Two mistakes found on the way:

- Tiago said "The empty glass belongs in the glass storage" after it had found the glass full. The reasons now name only the kind of an object.
- The first two runs failed, because two old test scripts were still waiting and used the same servers. Repeated alone, both kitchens worked.

Not tested at that time: this change on the Windows laptop. It ran there later, see below.

## Problem 7 on the target laptop — 2027-01-02

Windows laptop with WSL2 and the course image, branch `finds-out`. Run by hand in RViz with `--visualize --delay 0.02 --playback fast`, after the steps and expected results of [LOCAL_TESTING_WSL.md](LOCAL_TESTING_WSL.md#10-messy-kitchen-new-plan-wiping-and-finding-out). The results are from the user's report, without logs or pictures.

| Test | Result |
| --- | --- |
| Problem 7, `--kitchen dirty` | Works |
| Problem 7, `--kitchen clean` | Works |

On the same day the details of Problem 7 and a list of all sources for the final report were written down in [WRITE_UP.md](WRITE_UP.md). The program did not change.

## A grasp that misses — 2027-01-02

Branch `failed-grasp`, course environment, no laptop. After every grasp the tree checks whether the object is in the hand. Kautham has no friction, so `--slips` says which grasps miss. All runs with `--playback fast`.

| Test | Result |
| --- | --- |
| Problem 2, `--slips glass=1` | BT SUCCESS in 28 s. The second try works, and the plan stays the same ([log](evidence/behavior_trees/problem_02/KitchenSortingProblem2_20270102T111732Z_25790.server.txt)) |
| Problem 2, `--slips glass=3`, in RViz | BT SUCCESS in 174 s. Three misses, then a new plan of 5 steps for the can. The glass stays on the counter with its liquid, and Tiago asks for help with it ([picture](evidence/behavior_trees/problem_02/rviz_failed_grasp.png), [log](evidence/behavior_trees/problem_02/KitchenSortingProblem2_20270102T111429Z_23983.server.txt)) |
| Problem 2, `--slips can=3,glass=2` | BT SUCCESS. The glass works at the third try. After the third miss at the can nothing is left to do |
| Problem 7, dirty kitchen, `--slips bottle=3` | BT SUCCESS. Without the bottle Tiago cannot reach the glass either, and says so |
| Problem 7, clean kitchen, `--slips can=3,bottle=1` | BT SUCCESS. Two new plans: without the can, and because of the bottle in the way |
| Planted fault: no path to the glass | No grasp is tried. New plan for the can, BT SUCCESS |
| Planted fault: a technical error during the grasp | BT FAILURE after 11 s. Tiago neither tries again nor gives up, because nobody knows where the arm is |
| Problems 1 to 7 without the option | BT SUCCESS, one run each, 20 to 110 s |
| Played through without the robot, with the real planner | Problem 2 with every combination of objects that cannot be picked up, Problem 7 with four combinations in both kitchens: every goal that is still possible is reached |
| Saved plans | The same as before for all seven problems |
| Unit tests, also in the course image | 62/62 passed |
| Static validator and scene checks | 0 issues |

One mistake found on the way: two log files of the same second had the same name. This error stopped a grasp, and the first version took it for a miss and gave the can up. Now only a real miss or a missing path counts, and the names have microseconds.

Not tested at that time: this change on the Windows laptop. It ran there on the same day, see the last entry.

## Ontology: where things are, fragile, too heavy, and questions — 2027-01-02

Branch `ontology-queries`, course environment, no laptop.

| Test | Result |
| --- | --- |
| HermiT on all nine OWL files, with Owlready2 0.46 in the course image and 0.51 | Consistent, same results ([output](evidence/ontology/questions_reasoning_20270102.txt)) |
| PDDL against OWL | Stated and inferred facts together are still the initial facts of all seven problems |
| Nine contradictions, two unknown facts | Found as expected. New: Tiago holds the pot of 4 kg |
| Five questions, `scripts/query_ontology.py` and Protégé with Snap SPARQL 6.0.0 | The same answers ([picture](evidence/ontology/protege_queries_20270102.png)). Without the reasoner no answers |
| Changed chain, missing transitivity, other limit, other mass, stated position, in test copies | Each refused by the checks |
| Problems 1 to 7, `--playback fast` | BT SUCCESS, one run each, 21 to 87 s. Tiago says "I put the drinking glass down slowly, because it is fragile." |
| Unit tests | 68/68 passed in the course image |
| Static validator and scene checks | 0 issues |

Found on the way: the plugin Snap SPARQL does not accept a query that starts with a comment line. So the questions stand as headings in `ontologies/QUERIES.md`, and only the query is copied.

Not tested at that time: this change on the Windows laptop. The questions and the picture in Protégé were checked there on the same day, see the last entry. Still not tested: installing the plugin through the menu of Protégé. Here the plugin file was put into the Protégé folder, because this environment does not reach the address that the menu uses.

## RRT* against RRTConnect — 2027-01-02

Branch `rrt-star`, course environment, no laptop. No Behavior Tree and no motion setting was changed.

| Test | Result |
| --- | --- |
| Five drives, five settings, 20 runs each, 500 trials | Completed. Trials in `benchmarking/raw/star_*_20270102_?.csv`, results in [BENCHMARK_RESULTS.md](BENCHMARK_RESULTS.md#rrt-for-the-drives--2027-01-02) |
| `./scripts/run_glass_benchmark.sh --drives --star --quick` | Completed in about 40 s |
| `--star` with an arm motion | Refused with a message, as intended |
| `python3 -m unittest discover -s tests` in the course image | 68 tests OK |
| Static validator and scene checks | 0 issues |
| Links in all Markdown files | 292 links, 0 broken |

Not tested at that time: the quick version on the Windows laptop. It ran there on the same day, see the last entry.

## A box in the way of a drive — 2027-01-02

Branch `obstacle`, course environment, no laptop. With `--box` a cardboard box appears 85 cm in front of Tiago during the first long drive.

| Test | Result |
| --- | --- |
| Problem 3, `--box`, in RViz | BT SUCCESS twice, in 168 s and in 291 s with smooth playback ([picture](evidence/behavior_trees/problem_03/rviz_box_in_the_way.png)). The camera stood further back for the picture |
| Problems 1, 2, 3, 4, 6 and 7, `--box --playback fast` | BT SUCCESS, 20 to 135 s, Problem 3 three times and the others at least once. In each one Tiago stopped once, planned on from there, and all later drives went round the box ([log of Problem 3](evidence/behavior_trees/problem_03/KitchenSortingProblem3_20270102T122556Z_17834.server.txt)) |
| Problem 6, `--box --replan` | BT SUCCESS in 114 s, with a tree that was built from a new plan |
| Problem 7, dirty kitchen, `--box --slips glass=1,can=2` | BT SUCCESS twice, in 150 and 92 s: three missed grasps, the box, the full glass, the bottle in the way and the dirty place in one run, with three new plans ([log](evidence/behavior_trees/problem_07/KitchenSortingProblem7_20270102T122558Z_17921.server.txt)) |
| Fresh clone from GitHub, normal user: Problems 1, 3, 4, 5, 6 and 7, Problem 2 with `--slips glass=1` and `glass=3`, Problem 3 with `--box` | BT SUCCESS, one run each, 13 to 66 s. `query_ontology.py` and `run_glass_benchmark.sh --drives --star --quick` also work there, the second in 48 s |
| Problem 5, `--slips glass=3` | BT SUCCESS with two new plans. Tiago sorts the bottle and the can and asks for help with the glass |
| Problem 1, `--slips can=3` | BT FAILURE, as intended: this problem has no other object and no planning again |
| Planted fault: a technical error during a drive | BT FAILURE after 10 s. Tiago does not plan or drive again, because nobody knows where it is |
| Planted fault: a box of 1.3 m that closes every way | BT FAILURE after 8 s. All planner settings fail, and nothing is driven |
| Problems 1 to 7 without the option | BT SUCCESS, one run each, 22 to 90 s. Also Problem 7 with the clean kitchen, Problem 2 with `--slips glass=3`, and Problem 1 with the older option for one failed plan |
| `python3 -m unittest discover -s tests` in the course image | 68 tests OK |
| Static validator and scene checks | 0 issues |
| Links in all Markdown files | 299 links, 0 broken |

Not tested at that time: this change on the Windows laptop. It ran there on the same day, see the last entry. Not handled: when every way is closed, Tiago does not wait for the box to go away.

## The four improvements on the target laptop — 2027-01-02

Windows laptop with WSL2 and the course image, branch `obstacle`. Run by hand after the steps and expected results of [LOCAL_TESTING_WSL.md](LOCAL_TESTING_WSL.md#11-last-improvements), the robot runs in RViz with `--visualize --delay 0.02 --playback fast`. The results are from the user's report. The output of the questions and of the benchmark was sent as text.

| Test | Result |
| --- | --- |
| Problem 2, `--slips glass=1` | Works |
| Problem 2, `--slips glass=3` | Works |
| Problem 3, `--box` | Works |
| `query_ontology.py` | The same five answers as in the course environment, line by line |
| Protégé, `located_at` of the glass and its explanation | As expected |
| `run_glass_benchmark.sh --drives --star --quick` | Completed, all 8 paths usable. Median planning time: RRTConnect 0.07 s, RRT* with a limit of 3 s 3.02 s and 3.37 s, with a limit of 10 s 10.44 s |
| Problem 7, `--box --slips glass=1,can=2` | Works: three missed grasps, the box and the dirty kitchen in one run |

## Report and README files — 2027-01-02

Branch `final-report`, which contains `obstacle`. Only documents, pictures of trees and `scripts/draw_tree.py`, which draws them. Nothing that the robot uses was changed.

Corrected: the first text about RRT* said that it never improves its first path with Range 0.10. That was read from 10 runs. In all runs with a complete log, 90 of 100, the first path got up to 0.7% cheaper, so it is hardly ever improved, but not never.

| Check | Result |
| --- | --- |
| Robot programs, scenes, PDDL, trees and ontology compared with `obstacle` | No difference |
| `python3 -m unittest discover -s tests` in the course image | 69 tests OK. New: every node of a tree is in its picture |
| Classes, properties and individuals in the report, compared with `problem_06_initial.owl` | The same 55 classes, 21 properties and 53 individuals |
| Problem 3, `--box --playback fast`, course environment | BT SUCCESS in 53 s |
| Static validator, links in all Markdown files | 0 issues; 357 links, 0 broken |
| `report.pdf` | 28 pages, built from `docs/REPORT.md` and looked through page by page |

## Reliability test — 2027-01-02

Branch `reliability`, which contains `final-report`. Course environment, no laptop. Method, table and figure: [RELIABILITY.md](RELIABILITY.md).

| Test | Result |
| --- | --- |
| 210 complete runs of Problems 1 to 7 with the program of `frozen-2027-01-02`, `--seed 2027` | 205 ended as they should, 97.6%, 95% interval 95 to 99% (`benchmarking/reliability.csv`) |
| Cases 27, 28, 133 and 160 with the correction for the sponge | All four end as they should (`benchmarking/reliability_repeat.csv`) |
| Case 126 with the same version, five times | SUCCESS each time, 171 to 282 s (the same file) |
| Unit tests on the host | 74 tests OK, 10 of them skipped because HermiT is not there |
| Static validator | 0 issues |

Found and corrected: after three misses at the sponge the run ended with FAILURE, because `TakeSpongeTask` had no `GiveUpObject`. Now Tiago gives the sponge up, sorts the rest and asks for help with the dirty place.

Three runs were disturbed when the computer had no memory left. The Kautham server grows by about 90 MB in every run. These runs were taken out and repeated, and the server is now started again after 12 runs.

Not tested at that time: the reliability test on the Windows laptop. Seven runs followed there on the same day, see the last entry.

## Problem 8, the dishwasher — 2027-01-02

Branch `dishwasher`, course environment, no laptop. `--playback fast`, with up to four other tests at the same time, so the times are longer than alone.

| Test | Result |
| --- | --- |
| Problem 8 | BT SUCCESS in 10 of 10 runs, 75 to 110 s |
| `--slips dishwasher=3` | BT SUCCESS in 52 s: gives up the dishwasher and the glass, recycles the can, asks for help |
| `--slips dishwasher=1,glass=1` | BT SUCCESS in 121 s, each at the second try |
| `--slips glass=3` | BT SUCCESS in 85 s: closes the dishwasher, recycles the can, asks for help with the glass |
| `--slips can=3` | BT SUCCESS in 106 s: asks for help with the can |
| `--box` | BT SUCCESS in 104 s |
| In RViz, `--visualize --delay 0.02` | BT SUCCESS twice, in 271 and 277 s ([pictures](evidence/behavior_trees/problem_08/rviz_dishwasher.png)) |
| Opening and closing without a tree, with the drawer measured in Kautham | The handle stayed in the middle of the fingers, 0.0 mm away |
| Problems 1 to 7 | BT SUCCESS, one run each, 30 to 133 s, Problem 7 with the dirty kitchen |
| `measure_drives.py --problem 8` | 200 paths between the five stations, 194 usable |
| Unit tests on the host, without HermiT | 77 tests OK, 10 of them skipped |
| HermiT, `validate_ontology.py --reason --negative-test` | All ten files consistent. The same glass, stated as unused, gets the blue tray. Used and unused, open and closed are contradictions |

Found on the way: the first way home from the rack did not exist, because the open hand was caught between the drawer and the counter. Two fixed arm poses solved it.

The server logs of the ten runs were deleted by mistake when a test copy was renewed. Their results are from the console output.

## Problem 9, a cold drink — 2027-01-02

Branch `cold-drink`, which contains `dishwasher`. Course environment, no laptop, `--playback fast`, with up to four other tests at the same time.

| Test | Result |
| --- | --- |
| Problem 9 | BT SUCCESS in 10 of 10 runs, 146 to 282 s, and once more with the final version, 103 s |
| `--slips drink=3` | BT SUCCESS in 212 and 106 s: gives up the drink, closes the fridge, asks for help with the drink |
| `--slips fridge=3` | BT SUCCESS in 116 s: gives up the fridge and the drink, asks for help with both. The dishwasher and the can were done before |
| `--slips fridge=1,drink=1` | BT SUCCESS in 187 s, each at the second try |
| `--box` | BT SUCCESS in 172 s |
| In RViz, `--visualize --delay 0.02` | BT SUCCESS twice, in 413 and 492 s with other tests running ([pictures](evidence/behavior_trees/problem_09/rviz_cold_drink.png)) |
| Problems 1 to 7, and Problem 8 three times | BT SUCCESS, 39 to 195 s, Problem 8 in 105, 104 and 86 s |
| `measure_drives.py --problem 9` | 360 paths from and to the three new stations, 359 usable |
| Plan with measured and with estimated distances | The same 24 steps, now with 7.54 m |
| HermiT, `validate_ontology.py --reason --negative-test` | All eleven files consistent. On the counter the drink has no destination. Already used, it goes to recycling ([output](evidence/ontology/drink_reasoning_20270102.txt)) |

The ten runs used the same steps and tree as the final version, but the plan file still had estimated distances. They only change the cost, not what the robot does.

Two faults were found and corrected on the way:

- With finer steps the arm reached the open door in another pose, in which the hand could not leave the handle. Now steps of 2 cm decide the way, and closing is the same way backwards. This also changed how the dishwasher is closed, so Problem 8 ran three more times.
- At arm home the held drink touched Tiago. It is carried in front of the robot now.

In the second run in RViz the text above Tiago did not appear. Five tests ran at the same time, and probably RViz did not connect to this topic. It did appear when Problem 9 ran alone. The sentences are also in the terminal.

## Live view — 2027-01-02

Branch `live-view`, which contains all the others. Course environment, no laptop. The page was tested with Chromium.

| Test | Result |
| --- | --- |
| Problem 9 in RViz with the final version, nothing else running | BT SUCCESS in 307 s, every sentence above Tiago, and the page followed the run ([saved page](evidence/live_view/problem_09.html)) |
| Problem 7 with `--slips can=1`, and the page open during the run | BT SUCCESS in 226 s. The page showed the new plans and the changed facts ([picture](evidence/live_view/problem_07_new_plan.png)) |
| Errors in the page, or parts wider than the window, at 760 and 1280 pixels, light and dark | None |
| An unknown run or another path | Answered with 404 |
| A saved page opened as a file, without the program | Works |
| Problems 1 to 9 with the final version, `--playback fast` | BT SUCCESS, one run each, 19 to 100 s, Problem 7 with the dirty kitchen |
| Fresh clone from GitHub, as a normal user | Problem 9, Problem 8 with `--slips dishwasher=3`, and Problem 1: BT SUCCESS in 94, 23 and 16 s. `run_reliability.sh --runs 7`: 7 of 7. The live view lists and saves these runs |
| Unit tests on the host, without HermiT | 85 tests OK, 10 of them skipped |
| Static validator | 0 issues |

Not tested at that time: the page in the browser of Windows, while the program runs in WSL. It ran there on the same day, see the next entry.

## The new abilities on the target laptop — 2027-01-02

Windows laptop with WSL2 and the course image, branch `live-view`. Run by hand after the steps and expected results of [LOCAL_TESTING_WSL.md](LOCAL_TESTING_WSL.md#12-reliability-test), Problems 8 and 9 with `--visualize --delay 0.02 --playback fast`.

| Test | Result |
| --- | --- |
| Problem 8 | Works |
| Live view in the browser of Windows, during Problem 8 | Works, but the run was slower with the page open. The other tests ran without it |
| Problem 9 | BT SUCCESS (`KitchenSortingProblem9_20270102T190110Z_579`) |
| `run_reliability.sh --runs 7`, one run of each of Problems 1 to 7, without graphics | 7 of 7 ended as they should |

The seven runs, with the same cases and the same results as in the course environment:

| Run | Problem and trouble | Result |
| --- | --- | --- |
| 1 | Problem 1, can misses once, box | SUCCESS in 21 s |
| 2 | Problem 2, can misses once, box | SUCCESS in 46 s |
| 3 | Problem 3, no trouble | SUCCESS in 34 s |
| 4 | Problem 4, bottle misses three times, box | FAILURE in 13 s, as it should: this problem cannot plan again |
| 5 | Problem 5, can misses once, box | SUCCESS in 74 s |
| 6 | Problem 6, can misses once, sponge twice, box | SUCCESS in 127 s |
| 7 | Problem 7, empty glass, both places dirty | SUCCESS in 105 s |

Together 9 missed grasps, 4 boxes, 4 new plans, and 2 refused motion plans, which were planned again. Median time 46 s.

Not tested on the laptop: Problem 8 with `--slips dishwasher=3`, Problem 9 with missed grasps or the box, and playing a saved run again in the live view.

## Tiago remembers — 2027-01-02

Course environment, branch `memory`, `--playback fast`, up to five runs at the same time, so the times are only a rough guide. Each series of visits starts with an empty memory.

| Test | Result |
| --- | --- |
| Dirty kitchen, first visit, three series | BT SUCCESS in 58, 112 and 113 s, three new plans, four facts remembered |
| Dirty kitchen, eleven more visits (one, five and five) | 11 of 11 BT SUCCESS in 67 to 152 s, no new plan, each time both places and the glass "as I remembered" |
| Clean kitchen after two visits to the dirty one, two visits | BT SUCCESS in 77 and 73 s. Glass and place "not as I remembered", two new plans each time. After the first clean visit Tiago still expects a dirty kitchen, because it found that more often |
| Nine visits to kitchens that change every time, with missed grasps and a box | 9 of 9 BT SUCCESS in 41 to 218 s, up to four new plans. Glass, sponge and bottle each could not be picked up once (`--slips OBJECT=3`), and once a box stood in the way. Tiago then asks for help with what is left |
| Problem 7 with a memory in RViz | BT SUCCESS in 298 s. Tiago drives to the bottle first and says "as I remembered" at both places and the glass |
| Problems 1 to 9 without memory | BT SUCCESS, one run each in 48 to 171 s, Problem 7 with the dirty kitchen |
| Fresh clone from GitHub, as a normal user, with nothing else running | On branch `requests`, which contains this one: dirty kitchen twice with `--memory`, BT SUCCESS in 56 and 48 s, the second time without a new plan |
| All eight kitchens with no, right and wrong memories, planner only | 72 of 72 reach the goal. `benchmarking/memory.csv` |
| Unit tests on the host, with planner and HermiT | 95 tests OK |
| Static validator | 0 issues |

Corrected on the way: the sentence about the plan always named the cleaning last, although Tiago may wipe before it takes the can. It now follows the order of the plan.

Not tested yet: on the laptop.

## Requests in words — 2027-01-02

Course environment, branch `requests`, `--playback fast`, up to five runs at the same time, so the times are only a rough guide.

| Problem | Request | Result |
| --- | --- | --- |
| 9 | "Bring me something cold to drink" | BT SUCCESS in 85 s. Only the fridge is opened |
| 9 | "Put away everything fragile" | BT SUCCESS in 64 s. The glass is in the dishwasher, the can stays |
| 9 | "Recycle everything made of aluminium" | BT SUCCESS in 44 s. The empty can is recycled. The drink is refused with the reason |
| 9 | "Do the dishes and bring me a cold drink please" | BT SUCCESS in 157 s |
| 6 | "Put away the glass" | BT SUCCESS in 74 s. The bottle first, because it is in the way |
| 6 | "Wipe the place of the can" | BT SUCCESS in 66 s. Takes the can away first |
| 6 | "Throw away the bottle and the can, then wipe the counter" | BT SUCCESS in 163 s |
| 2 | "Put away everything on the island" | BT SUCCESS in 78 s |
| 7, dirty | "Put away everything fragile" | BT SUCCESS in 88 s, two new plans: the glass is full, and the bottle is in the way |
| 7, dirty | "Clean the place of the glass" | BT FAILURE in 51 s at first, see below. After the correction BT SUCCESS in 115 s without memory, and in 89 s with it and without a new plan |
| 7, dirty, with memory | "Tidy up" | Three visits, BT SUCCESS in 122, 121 and 75 s |
| 4 | "Recycle everything made of plastic", with a box in the way | BT SUCCESS in 42 s |
| 5 | "Put away the glass" | BT SUCCESS in 81 s, one new plan: the bottle is in the way |
| 9 | "Bring me a drink", and it slips out of the hand three times | BT SUCCESS in 52 s. Tiago gives up, closes the fridge and asks for help, as intended |
| 9 | "Recycle the purple can" | Refused before the robot moves, as intended: "I do not know the word 'purple'" |
| 9 | "Bring me a can" | Refused before the robot moves, as intended: the can belongs in the recycling area |

| Other tests | Result |
| --- | --- |
| "Put away everything fragile" in RViz | BT SUCCESS in 161 s ([picture](evidence/behavior_trees/problem_09/rviz_request.png)) |
| The live view with a saved run that had a memory and a request | Shows plan, tree and sentences, no errors. Its code did not change |
| Problems 1 to 9 without a request | BT SUCCESS, one run each in 33 to 141 s, Problem 7 with the dirty kitchen |
| Fresh clone from GitHub, as a normal user, with nothing else running | "Put away everything fragile" in Problem 9: BT SUCCESS in 27 s. "Recycle the purple can": refused. Problem 1: BT SUCCESS in 13 s. Problem 7 twice with `--memory`: see the entry above. `run_reliability.sh --runs 7`: 7 of 7 |
| Unit tests on the host, with planner and HermiT | 110 tests OK |
| Static validator | 0 issues |

Corrected on the way:

- "Clean the place of the glass" in Problem 7 ended with BT FAILURE at first. Its goal was only to look at the place, so the plan could end with the glass in the hand, and then there was no way to put it down. Now every request also asks for an empty hand. A new test plays such requests through in all eight kitchens.
- A place that Tiago only remembered as clean was not looked at. Now it is.

Not tested yet: on the laptop.
