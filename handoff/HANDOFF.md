# Handoff: Robotics III final work (kitchen sorting with Tiago)

Written 28 December 2026 after a full review of the zip `Robotics-3-final-work--main` (files dated 19 December).
**For a new Claude session: read this file, then `AGENTS.md` and `README.md` in the project.** You should not need to repeat the review.

This is a working note containing a frank critique. Delete the `handoff/` folder before the GitLab submission.

## 1. Where things stand

- Students: Costin and Omid (group of two). Supervisor who gave feedback: Oriol.
- **Oral presentation: 12 January 2027, 15:00** (from the course intro slides). By then the GitLab project named exactly **Final Work** must exist.
- The review is finished. **Step 1 (core fixes) is done on branch `core-fixes`** and tested in the course environment; see the last entry of `docs/VALIDATION_LOG.md`. `main` does not contain it: the user and Costin have not reviewed it yet.
- Findings 1 (hidden BT logic) and 2 (no can approach) below describe `main` and are fixed on that branch. New layout: decisions in `BTs/sorting_subtrees.xml`, conditions and plan cursor in `scripts/bt_stage_server.py`, geometry plus plan/execute steps in `scripts/sorting_motions.py`, structure test in `tests/test_bt_structure.py`.
- **Step 2 (`empty_glass`) is done on branch `empty-glass`**, which contains `core-fixes`. Problem 2 has ten actions. The glass is carried upright (`GLASS_CARRY`), driven with its own base control file and poured with a wrist-only control file. Details: "Emptying the glass" in `docs/BT_ARCHITECTURE.md`.
- The course image runs RViz here with Xvfb and `LIBGL_ALWAYS_SOFTWARE=1`; `import` takes screenshots. The user tests on a Windows laptop with WSL and Docker Desktop: `docs/LOCAL_TESTING_WSL.md`. All tests there passed on 29 December, see the last entry of `docs/VALIDATION_LOG.md`.
- Trap: Kautham seems to reseed its planners from the clock in whole seconds, so runs started together repeat each other. Stagger repeated trials.
- Trap: every control file fixes the joints it does not control. Changing files can move the arm and a held object.
- **Step 3 (glass benchmark) is done on branch `glass-benchmark`**, which contains `empty-glass`. Results: `docs/BENCHMARK_RESULTS.md`.
- **Step 3b (its consequences) is done on branch `touch-free-paths`**, which contains `glass-benchmark`: `PlanMotion` refuses paths that touch something, the can and the glass have fixed poses on the way (`ABOVE_CAN`, `IN_FRONT_OF_GLASS`, `ABOVE_GLASS_TRAY`, ...), and arm motions start with Range 0.05. See "Paths that touch nothing" in `docs/BT_ARCHITECTURE.md`.
- **The base clean-up is done on branch `base-cleanup`**, which contains `touch-free-paths`: main scene for the trees, `config/problem_NN_tampconfig.xml` read by `scripts/tamp_config.py`, main benchmark in `kitchen_sorting_benchmarking.xml`. The agreed next steps are in `docs/PROJECT_PLAN.md`.
- **The ontology work is done on branch `ontology-reasoning`**, which contains `base-cleanup`. HermiT infers the destinations from material and use; `scripts/build_ontology.py` (needs owlready2 0.51, run it after any PDDL or scene change) writes the OWL files and `ontologies/inferred_facts.json`, which the BT server reads.
- **The PDDL work is done on branch `pddl-costs`**, which contains `ontology-reasoning`. Driving distances measured in Kautham are the action costs, all four stations are linked both ways, and Problem 2 sorts the glass first (11 steps). `scripts/plan_tasks.py` solves, compares and saves plans (`FAST_DOWNWARD` or `fast-downward` on the PATH). After a change of the PDDL run it with `--save`, then `scripts/build_ontology.py`.
- **The trees are done on branch `plan-trees`**, which contains `pddl-costs`. `scripts/build_tree.py` builds the main trees from the saved plans (run it after `plan_tasks.py --save`), Problem 3 runs on the robot, and `--replan` or `--problem-file FILE` of the start scripts plans first and runs the new tree from `build/plan_and_go/`. `StageSession.arrange_start` sets the start station and the objects that are already sorted. 
- **Motion planning is done on branch `motion-planning`**, which contains `plan-trees`: benchmark in the new order with the empty drives (`run_glass_benchmark.sh --drives`), `docs/CONTROL_MODES.md`, GUI pictures of a drive. No planner setting changed.
- **A working version of the report is on branch `report`**, which contains `motion-planning`: `docs/REPORT.md`. Update it when the project changes. Part 7, the final check, the merge and GitLab, waits: the user has other ideas first.
- **Extra part A is done on branch `explain-sorting`**, which contains `report`: condition of an object (intact, broken), `ontologies/more_objects.owl`, reasons in words (`explain` in `ontology_reasoning.py`, saved in `inferred_facts.json`), `scripts/ask_ontology.py`, and Tiago's text in RViz (`robot_speech.py`). The agreed extra parts A to E are in `docs/PROJECT_PLAN.md`.
- **Extra part B is done on branch `messy-kitchen`**, which contains `explain-sorting`: second scene with a bottle in front of the glass, `pddl/domain_messy.pddl`, Problem 4 (`run_bt_problem4.sh`), one OWL file per settings file, comparison of both kitchens in `docs/BENCHMARK_RESULTS.md`, new arm poses `BOTTLE_PAST_CAN` and `UNFOLD_AT_COUNTER` for the can.
- **Extra part C is done on branch `replanning`**, which contains `messy-kitchen`: Problem 5 (`run_bt_problem5.sh`). `CanReach` asks Kautham before every pick; `plan_again="yes"` in the settings file adds the branch with `PlanAgain` (server) and `RunNewPlan` (`bt_runtime/main.cpp`, nested tree). Files of the last run: `build/new_plans/`.
- **Extra part D is done on branch `wipe-counter`**, which contains `replanning`: Problem 6 (`run_bt_problem6.sh`), `pddl/domain_cleaning.pddl`, sponge in the messy scene, wiping poses `WIPING` in `sorting_motions.py`, brown spots `DirtySpots` in `robot_speech.py`.
- **Extra part E is done on branch `extra-report`**, which contains `wipe-counter`: report, README, matrix and laptop guide for all six problems, and `scripts/compare_robots.py` with Tiago Dual. Problems 4 to 6 ran on the laptop on 30 December. Still open: step 7 (final check, merge into `main`, GitLab), only when the user says so.
- **The gaps found in a comparison with the assignment are closed on `extra-report`** (30 December): full plans of Problems 4 to 6 in the report, `report.pdf` in the main folder (`scripts/build_report_pdf.sh`, run it after every change of `docs/REPORT.md`; here with `CHROME=/opt/pw-browsers/chromium`), Protégé pictures of the messy kitchen, a Kautham query with the bottle.
- **The branch `complete-a-to-e` is the safe version. Never commit to it, and do not use `extra-report` for part F.** (Pushing tags is refused in the cloud environment, so it is a branch.) If part F is not ready on 9 January, it is dropped and this branch is submitted.
- **Extra part F is done on branch `finds-out`**, which contains `extra-report` (31 December): Problem 7 (`run_bt_problem7.sh --kitchen dirty|clean|FILE`), `pddl/domain_finding_out.pddl` with `look_into_glass` and `look_at_place`, `scripts/finding_out.py` (what a finding does to facts and goals), hidden kitchens in `config/kitchens/`. The condition `WayIsBlocked` became `FoundSurprise` for all findings, and new plans can be nested. Both kitchens ran on the laptop (2 January). `docs/WRITE_UP.md` has all details for the final report and the list of open points. Still open: the user decides between `finds-out` and `complete-a-to-e`; step 7 only when the user says so.
- **The review of 2 January** compares the project with the course pages, the slides and the feedback, and has the plan for the last days: [REVIEW_2027-01-02.md](REVIEW_2027-01-02.md). The user approved parts B1 to B4 on 2 January.
- **`finds-out` is frozen too, like `complete-a-to-e`. Never commit to either.** Each part B has its own branch and contains the one before, so the last good one can be taken:
  - **B1, `failed-grasp`** (contains `finds-out`): `GraspWithRetries`, `StepBack`, `GiveUpObject`, option `--slips glass=3`. `Findings.write_problem` drops goals without a plan; `impossible_goals` in `plan_tasks.py` asks the planner for each goal alone.
  - **B2, `ontology-queries`**: property chain `located_at` over the transitive `part_of`, `FragileItem`, `LiftableItem`, `TooHeavyItem`, `ontologies/QUERIES.md`, `scripts/query_ontology.py`. The server refuses objects that are not known to be light enough, and `SortingMotions.fragile` are put down slowly.
  - **B3, `rrt-star`**: `run_glass_benchmark.sh --drives --star`. No tree changed.
  - **B4, `obstacle`** (the newest version): option `--box`. `SortingMotions._watch` adds the box during the first long drive and raises `Stopped`; `_plan_base` then plans from `self.stopped`.
- All four are done and tested in the course environment and in a fresh clone as a normal user. **All ran on the laptop on 2 January** (section 11 of `docs/LOCAL_TESTING_WSL.md`), also Problem 7 with the box and missed grasps together. What changed since `finds-out`, with questions that may come: Part 3 of `docs/WRITE_UP.md`.
- **M1 (report and README files) is done on branch `final-report`**, which contains `obstacle`. Only documents, `scripts/draw_tree.py` and the pictures of trees are new. Do not commit to `obstacle` any more: it is the version that ran on the laptop. Still open: M2 presentation, M3 both can explain everything, M4 final check with merge and GitLab. Only when the user says so.
- **`frozen-2027-01-02` is the safe version since 2 January** (the same commit as `final-report`). Never commit to it. The plan for the new parts is [NEXT_STEPS.md](NEXT_STEPS.md). Parts 1 to 4 are done, each on a branch that contains the one before:
  - **Part 1, `reliability`**: `scripts/run_reliability.sh`, results in `docs/RELIABILITY.md`. It found that Tiago could not give up the sponge; that is corrected there.
  - **Part 2, `dishwasher`**: Problem 8, `scripts/appliances.py`, `pddl/domain_dishwasher.pddl`, `docs/APPLIANCES.md`.
  - **Part 3, `cold-drink`**: Problem 9, fridge, `pddl/domain_serving.pddl`.
  - **Part 4, `live-view`**: `scripts/live_view.py`, `live_view.html`, `live_events.py`, `TreeRecorder` in `main.cpp`, `docs/LIVE_VIEW.md`.
  - All four ran on the laptop on 2 January, see the last entry of `docs/VALIDATION_LOG.md`. The live view made the run slower there. The user may work on it later; do not change it unasked.
- **Part 5, `memory`**: `run_bt_problem7.sh --memory`, `scripts/kitchen_memory.py` (`remembered_problem` uses the findings of earlier visits before the first plan), `pddl/domain_remembering.pddl`, `scripts/compare_memory.py`, `docs/MEMORY.md`. The memory is `build/memory/kitchen.jsonl`, not in git.
- **Part 6, `requests`** (the newest version): `--request "WORDS"` for every start script, `scripts/understand_request.py` (tables `ACTIONS` and `THINGS`), `tests/test_requests.py`, `docs/REQUESTS.md`. Together with `--memory` the request is planned on top of `build/memory/plan/`.
- Trap: a goal that is only `(place_seen …)` can end with the object in the hand. Every request also asks for `(hand_empty tiago)`.
- Not done, only when the user says so: part 7 (camera), M2 presentation, M3 practice, M4 final check, merge and GitLab.
- Trap: in `gripper_link` the fingers point along -z and open along x. The grip point is (0, 0, -.195). The first reach tests for the fridge used the wrong axis.
- Trap: inverse kinematics in steps of different size can end in different arm poses. `_way_of_handle` lets steps of 2 cm decide and fills in the rest.
- Trap: `inferred_facts.json` belongs to the exact PDDL and OWL files. After a change of a distance run `plan_tasks.py N --save`, `build_tree.py` and `build_ontology.py`.
- Trap: two programs on the same ROS domain close each other's scene. Use one `ROS_DOMAIN_ID` for each server.
- Trap: in OMPL's RRT*, Range also limits which states are joined to shorten a path. With Range 0.10 the first path gets at most 0.7% cheaper in 3 s; with Range 2 it works.
- Trap: Kautham's `AddObstacle` needs the absolute path of the model. The name of the new obstacle is the name of the robot in the URDF. `GetObstaclePos` answers "true" with random numbers for a name that does not exist.
- Trap: Kautham shows RViz only the objects that a scene had at the start. A box that is added later is there for the planner, but not in the picture. `FloorBox` in `robot_speech.py` draws it.
- Trap: after a restart of the cloud container the mounts of `course_env.sh` are gone. Without them there is no `/dev/pts` and no `/proc`, and ROS fails in strange ways. Any `course_env.sh run` mounts them again; a plain file `dev/null` must be removed first.
- Trap: the plugin Snap SPARQL does not accept comment lines, and `SPARQL Query` of the course image does not see inferred facts.
- Trap: RViz in the cloud container can crash with "invalid opcode" (`dmesg`) when the kitchen appears. Set `GALLIUM_OVERRIDE_CPU_CAPS=avx`.
- Trap: a class that HermiT inferred is also in `is_a` of an object. `kind_of` in `ontology_reasoning.py` leaves out states and inferred classes, otherwise the reasons name the wrong thing.
- Trap: RViz draws spaces in text markers far too wide. `robot_speech.py` uses tabs.
- Trap: build each OWL file in its own Owlready2 `World`, otherwise the SWRL variables are only declared in the first file and the rules never fire.
- Trap: the base yaw wraps, 0 equals 1. Interpolate it with `spaced_base_controls`, otherwise a check turns the long way round and reports contacts that do not happen.
- Trap: Kautham leaks memory, about 7 GB after 120 planning queries. Restart the server in long experiments.
- Trap: Kautham checks paths only every 0.027 of a joint's range, so a "solved" path can touch something in between.
- **Work only in `omidkouhifaeghdehkordi-tech/r3finalproject`. The user said it is crucial that none of their other repositories is changed**, including the original project repository. Do not attach, push to or edit any other one.
- `main` starts with an unmodified import of the 19 December project. Make changes on a separate branch.
- The repository was public on 28 December. The user was told that and chose to include this file.
- User preference: explain simply, be honest about what was and was not tested.

## 2. What the course requires

Spec: https://teaching.ioc.upc.edu/muar/robotics-iii/tutorials/course-index/final_work/index.html
(The site was added to the allowed hosts of the user's Default cloud environment.)
Related tutorials: `/muar/robotics-iii/tutorials/tamp/tamp_bt/tamp_bt.html`, `.../tamp/scenario_config/scenario_config.html`, `.../kautham-tutorials/intermediate/benchmarking/benchmarking.html`.

| Section | Weight | Expected minimum |
|---|---|---|
| TAMP with BTs | 40% | PDDL files used in the TAMP BT; planner choice justified by benchmarks; SubTrees per action; final BT solving at least one PDDL problem; design discussion |
| Motion planning + benchmarking | 30% | Kautham problem file; one challenging query; discussion of DOF and control modes; at least one benchmark; Kautham GUI screenshots of queries and paths |
| PDDL | 15% | One domain with several actions, predicates and types; varied problem files; design discussion |
| Ontology | 10% | Same information as the PDDL; **also objects not used in planning (the page's example is a fridge)**; at least one real inference; Protégé screenshots before and after reasoning |
| Scenario | 5% | Coherent, complex, original |
| Supplementary | up to +20% | Domain variants, extra benchmarks (control modes, scenes, robots), complex or reusable BTs, control switching, recoveries, several BTs |

The spec says reused examples "must be expanded and improved" and "Not everything is a pick and place". The report (`readme.md` or PDF) must itself contain: scenario, tasks, PDDL with the solutions found, motion planning with benchmark results, TAMP with the BTs, ontology with reasoning tests.
Folder layout: `models/{robots,obstacles}`, `scenarios/<name>/{pddl,rviz,controls,config,initial_robot_config,robot_joint_limits,BTs}`, `<name>_kautham_problem.xml`, `<name>_benchmarking.xml`, `benchmarking/`, `ontologies/`, report.

**Oriol's feedback on the earlier proposal:** the scenario is valid, but Move-Pick-Place comes from the course examples and must be extended, either with variations per object or target location, or with entirely new actions plus their BT subtrees. Make the sorting aspect explicit.

Useful slide content: BT design principles (explicit success conditions, Fallback decision trees, safety through sequences, implicit sequences, backchaining / PPA); Fast Downward configurations to compare (blind, hmax, lmcut, ff, add); action costs; ontology inference methods (property chains, inverse, transitive, SWRL, DL queries); RRT*, PRM and sampling bias; task constraints such as keeping an object upright.

## 3. How the project works

Can to the orange recycling tray, wine glass to the blue tray beside the sink, one Tiago, one Kautham scene.

| Piece | File |
|---|---|
| PDDL | `scenarios/kitchen_sorting/pddl/domain.pddl`, 3 problems, `solutions/` |
| BTs | `BTs/problem_01_can_transfer.xml`, `BTs/problem_02_multi_object_sorting.xml`, shared `BTs/sorting_subtrees.xml` |
| BT executor (C++) | `scripts/bt_runtime/main.cpp`: one generic `StageAction` node type registered under 12 names; ports `robot, object_id, source, destination` |
| Stage server (Python) | `scripts/bt_stage_server.py`: gets each tick over a Unix socket, checks it against the saved plan at a cursor (`action_index`), then calls Kautham |
| Can motions | `scripts/can_transfer_runtime.py` |
| Glass motions and return base | `scripts/run_glass_transfer.py` |
| Path replay | `scripts/arm_path_runtime.py` |
| ROS client | `scripts/test_can1_attachment.py` (class `Client`, despite the name) |
| Ontology | `scripts/ontology_contract.py`, `build_ontology.py`, `validate_ontology.py`, `ontologies/*.owl` |
| Launch | `scripts/run_kautham_ros_server.sh`, then `scripts/run_bt_problem1.sh` / `run_bt_problem2.sh` |

Flow: BT XML -> C++ `StageAction` -> Unix socket -> `StageSession.execute` -> Kautham ROS services. The students built this bridge instead of using the course's `ktmpb` nodes, so both must be able to justify it orally.

Key numbers (metres, yaw in degrees; arm vectors are normalised 0-1 in the scripts):

| Item | Value |
|---|---|
| Can start / target | (1.1, 0, 0.905) / (1.47, -0.58, 0.91) |
| Glass start / target | (1.3, 0.4, 0.9) / (0.75, 1.2, 0.904) |
| Can pickup base / recycling base | (0.30, -0.03, 0) / (1.50, -1.38, 90) |
| Glass pickup base / storage base | (0.50, 0.37, 0) / (0.40, 0.50, 90) |
| Sink basins (project's estimate) | roughly x 0 to 0.5, y 1.0 to 1.4, just west of the blue tray |

### Things that will trip you up
- The BTs load `kitchen_sorting_kautham_problem.xml` since branch `base-cleanup` (before: `problem_01_can1_west_gripper_partial_close.xml`, same objects). The benchmark scenes `benchmark_*.xml` do not contain the trays.
- Kautham's `CheckCollision` and `Solve` can leave the robot (and an attached object) at the queried or sampled pose. Always restore the last verified state afterwards, as the existing code does.
- One Kautham server and one client at a time per `ROS_DOMAIN_ID`. Restart the server before each visual (RViz) run; it may exit with -11 after a successful visual run.
- Kautham services become visible one by one after the server starts. The run scripts wait up to 30 s for them; a client started without those scripts must wait itself.
- **Changing the PDDL breaks hard-coded checks.** Update together: `validate_pddl_plan.py` (`invariants`), `ontology_contract.py` (`EXPECTED_SIGNATURES`, `SCENE_IDS`, `LOCATIONS`, `MADE_OF`), `build_ontology.py`, `validate_ontology.py` (`CLASSES`, `ROLE`, axiom checks), the tests, the plans in `solutions/`, the node list in `main.cpp`, and `bt_stage_server.py`.
- `validate_pddl_plan.py` accepts only `:strips :typing :equality :action-costs`, with costs given in the problem file. Other features need validator support first.
- `validate_ontology.py --reason` works with owlready2 0.46 (course image) and 0.51.
- BT runs write logs and CSVs into `docs/evidence/`. Run tests on a copy.
- `robot_joint_limits` differs from the web tutorial but **matches this project's URDF** (single-arm Tiago). Leave it.

## 4. Test results, 28 December 2026

Run in the official course image (Kautham 5.3.0, BehaviorTree.CPP 4.11.0) on copies of the project:

| Test | Result |
|---|---|
| Problem 1 BT, fast playback | SUCCESS in all runs (21 to 24 s in total) |
| `TestInvalidAssignment` | FAILURE as intended |
| Problem 2 BT, fast playback | SUCCESS in all 7 runs that started (71 to 89 s where timed). One more did not start because the test harness launched it before the server was ready |
| Fast Downward (`lmcut`) | Plans of 4, 9 and 6 steps, identical to the saved ones |
| Static validator, 10 unit tests, 3 plan replays, ontology checks, HermiT + 2 contradiction tests | All pass |
| Kautham GUI and Protégé on a virtual display | Both open the project's files. The 3D workspace view, planned paths and reasoner views were **not** captured yet |

Not tested: smooth or RViz playback, rerunning the benchmarks, Problem 3 in Kautham (it has no BT).

## 5. Findings

1. **BT logic is hidden (40%).** The XML has only Sequences, SubTrees and one `RetryUntilSuccessful`; no Fallback, no Condition nodes. Planner name, Range, time limits and most retries live in Python.
2. **The can pick has no approach.** `InitializeScenario` sets the robot straight to the grasp pose (`c.move(PICKUP, "initial pickup configuration")`), and `pick_and_retreat` starts there. The arm benchmark measures exactly that missing approach (home to grasp). The glass pick does plan its approach.
3. **The hardest motion is not benchmarked.** Glass placement, from the project's own logs: Range 0.10 / 30 s solved 8 of 14, 0.05 / 60 s solved 2 of 6, 0.10 / 90 s solved 2 of 2. It caused the one failed Problem 2 run. In the 5 runs whose planner logs were checked it solved first time every time, so it varies by machine and luck. Existing benchmarks: RRT 0.10, RRTConnect 0.10 and 0.05, 10 runs each, on the can approach and the empty base, in scenes **without the trays**.
4. **PDDL is nearly forced.** Only 7, 28 and 8 reachable states. Problem 2's links are one-way, so there is no choice of order. `pick_for_sorting` needing `connected` is an odd precondition.
5. **Ontology reasoning is circular (fixed on branch `ontology-reasoning`).** `valid_destination` is asserted, then the candidate class is inferred from it. The runtime uses the hard-coded `SORTING_ROUTES`. Fridge, oven, hob and sink are visible in the kitchen mesh but not modelled.
6. **Oriol's feedback is only partly met.** `return_empty` is a move, `recycle_can` / `store_glass` are places, `classify_for_sorting` has no motion.
7. **Missing deliverables:** Kautham query/path screenshots, Protégé screenshots, a complete report (README mostly links elsewhere), the GitLab project.
8. **Leftovers (fixed on branch `base-cleanup`):** `scenarios/kitchen_sorting/README.md` calls PDDL and BTs future work; the tray colour comment in `kitchen_sorting_kautham_problem.xml` is wrong (should be orange recycling, blue glass); `kitchen_sorting_benchmarking.xml` is an old configuration rather than the reported benchmark; `config/` is empty; display names in the RViz file are stale (`COKECAN_2`, `CUBE_1`).

## 6. Proposed work, in order

1. **Core fixes.** Start at arm home and plan the can approach. Expose planner, Range and time as BT ports. Add Condition nodes and Fallbacks so recoveries are visible in the XML.
2. **New action `empty_glass`.** Tip leftover liquid into the sink before storing, with a wrist-only control file. The course has a basic "Pour" exercise, so extend it: only glasses that contain liquid need emptying, and `store_glass` requires an empty glass. Needs a collision-free pose over the sink, not yet searched for.
3. **Benchmark glass placement** with more planners, in the real scene with trays and the glass attached. First find out whether `kautham-console -b` can represent the attached glass; otherwise time the ROS `Solve` service.
4. **Harder PDDL:** two-way links, more objects, a real choice of order, and a Problem 3 BT. Compare heuristics.
5. **Ontology:** infer the destination from the material (for example aluminium -> recyclable -> recycling station) by property chain or SWRL, and add the appliances.
6. **Report, screenshots, clean-up, presentation practice.**

After each step: rerun both BTs and all validators, record real results in `docs/VALIDATION_LOG.md`, and update `docs/REQUIREMENTS_MATRIX.md` (project rule in `AGENTS.md`).

## 7. Rebuilding the test environment

`course_env.sh` (delivered with this file) rebuilds the course image without Docker, as root:

```bash
./course_env.sh setup  /tmp/rob3env --restore-links
./course_env.sh copy   /tmp/rob3env /path/to/Robotics-3-final-work--main proj
./course_env.sh bt     /tmp/rob3env proj 2
./course_env.sh umount /tmp/rob3env     # always do this before deleting the folder
```

**Link restoration: approved.** In the cloud container, `tar` saves the image's absolute links as plain files because the archive came from someone else, and the environment does not run without them. On 28 December 2026 the user approved restoring them for this course image, so `setup DIR --restore-links` is fine for it. Afterwards write only to `DIR/root/work`, or from inside with `run`.

State of the script: download, checksums, unpacking and link restoration were tested from scratch (about 2 minutes), and `bt` was run for Problems 1 and 2 with SUCCESS and a clean shutdown. The `--restore-links` switch itself was added afterwards around the same tested code and has not been run through a fresh download.

For screenshots, inside the environment: switch the apt sources to `https://`, install `xvfb imagemagick xdotool openbox`, start Xvfb, then run `kautham-gui` with ROS loaded (it needs `xacro`) and open the problem with Ctrl+O; for Protégé, run `/opt/protege/run.sh FILE.owl`.
