# Project plan

Status on 2 January 2027.

| Milestone | Exit evidence | Status |
| --- | --- | --- |
| 0 Audit | Source and environment inventory, access blockers | Done |
| 1 Scaffold | Standalone Git repository, matrix, docs, static checks | Tested |
| 2 Reproduce Tiago example | GUI loaded scene and successful original query | User-verified GUI path and full animation |
| 3 Customized scene | Named authored Kautham XML, feasible objects/destinations, real path | Tested: both objects reach their trays in the main scene |
| 4 PDDL | Three different problems and real planner solutions | Tested: Fast Downward plans of 4, 11 and 6 steps with the shortest drive, replayed by the validator. Five search methods compared |
| 5 Benchmark | Challenging query, comparable planner runs, logs and interpretation | Tested: arm and base in Kautham, then all motions of Problem 2 and the empty drives in the task scene with 20 runs per setting. Pictures of an arm and a base query in the GUI |
| 6 Modular BTs | One SubTree per action, executed individually | Tested: one SubTree for each of the seven PDDL actions. Pick, Move and Place also run alone |
| 7 Integration | One PDDL plan solved by final BT, settings supported by benchmark | Tested for all three problems, with trees built from the plans |
| 8 Ontology | OWL model, actual inference and Protégé evidence | Tested: destinations inferred from material and use, and used by the robot. Protégé pictures before and after reasoning, class list and explanation |
| 9 Optional enhancement | One scoped improvement after required workflow | Tested: `empty_glass`, planner recovery in the trees, extra benchmarks |
| 10 Finalize | Complete report, reproduction, evidence, presentation, GitLab display name `Final Work` | Installation and tests reproduced on a second computer; report in `REPORT.md` and `report.pdf`; presentation and GitLab project are missing |

## Next steps

1. **Tidy up:** one main scene for GUI and trees, a settings file per problem, the main benchmark under its official name, correct texts. Done, see `VALIDATION_LOG.md`.
2. **Ontology:** infer the destination from the material, add the fridge, oven, hob and sink, Protégé pictures before and after reasoning. Done, see `ONTOLOGY_DESIGN.md`.
3. **PDDL:** links in both directions and driving costs, so that the planner chooses the order; compare search settings. Done, see `PDDL_DESIGN.md`.
4. **Behavior Trees:** a tree for Problem 3, and trees built from the plans, so that a new plan needs no new tree. Done, see `BT_ARCHITECTURE.md`.
5. **Motion planning:** measure new drives, explain the controlled joints of each action, picture the base query in the GUI. Done, see `CONTROL_MODES.md` and `BENCHMARK_RESULTS.md`.
6. **Report:** one complete text with the parts that the course requires. Done, see `REPORT.md`. After every change of it run `scripts/build_report_pdf.sh`, which writes `report.pdf` in the main folder.
7. **Final check** on the target laptop, review by both, merge into `main`, GitLab project.

Step 7 waits until the extra parts are done.

### Extra parts

| Part | Content | Status |
| --- | --- | --- |
| A | More kinds of objects in the ontology, and Tiago explains its decisions | Done, see `ONTOLOGY_DESIGN.md` |
| B | Messy kitchen: a bottle blocks the glass; second domain, second scene, comparison of both | Done, see `PDDL_DESIGN.md` and `BENCHMARK_RESULTS.md` |
| C | Tiago notices during the task that the way is blocked, plans again and continues | Done, see `BT_ARCHITECTURE.md` |
| D | Wipe the counter after sorting | Done, see `PDDL_DESIGN.md` and `BT_ARCHITECTURE.md` |
| E | Update the report, and a second robot in the benchmark | Done, see `REPORT.md`. Not included: objects in any position |
| F | Tiago finds out by itself what the kitchen looks like, sets itself goals and plans again | Done on the branch `finds-out`, see [below](#part-f-tiago-finds-out-by-itself). Tested on the laptop with both kitchens |

### Comparison with the assignment and the feedback, 30 December

All expected points of the course page and Oriol's feedback are covered. The comparison found these gaps, and they are closed:

- The report had no full plans of Problems 4, 5 and 6.
- The Protégé pictures did not show the messy kitchen.
- The main folder had no report. It has `report.pdf` now.
- Kautham queries were shown only in the simple kitchen.

Still open: the presentation, the GitLab project, and the review by both.

### The safe version

The branch **`complete-a-to-e`** is the project with parts A to E, all tests passed and the report finished. **It can be submitted as it is.** Nobody commits to this branch any more. Later work is done on a new branch. If a new part is not ready and tested on **9 January**, it is left out and the final check starts from `complete-a-to-e`.

### Part F, Tiago finds out by itself

Approved on 31 December, and made on the branch `finds-out`. The safe version does not have it.

In Problem 7 Tiago does not know everything at the start. It looks at the glass and the places when it reaches them, corrects its facts, sets itself a new goal if a place is dirty, and plans again. The same start leads to different behaviour in different kitchens. All motions are those of Problems 4 to 6. See [PDDL_DESIGN.md](PDDL_DESIGN.md#tiago-finds-out-problem-7) and [BT_ARCHITECTURE.md](BT_ARCHITECTURE.md#tiago-finds-out).

Not included: a camera (a file says what Tiago sees), and a new attempt after a failed grasp.

The second of these came with [part B1](#last-improvements-january).

[WRITE_UP.md](WRITE_UP.md) has every detail of Problem 7 for the final report, the sources of all other parts, and a list of what is still open.

### Last improvements, January

Approved on 2 January, after a review of the course pages, the slides and the feedback. Each part has its own branch and contains the one before, so a part that causes trouble can be left out. `finds-out` and `complete-a-to-e` stay as they are.

| Part | Content | Branch | Status |
| --- | --- | --- | --- |
| B1 | A grasp that misses is repeated up to three times. Then Tiago leaves the object and plans again for the others | `failed-grasp` | Done, see [BT_ARCHITECTURE.md](BT_ARCHITECTURE.md#a-grasp-that-misses). Ran on the laptop on 2 January |
| B2 | Ontology: property chain, fragile objects, weight limit, queries | `ontology-queries` | Done, see [ONTOLOGY_DESIGN.md](ONTOLOGY_DESIGN.md#where-things-are). Ran on the laptop on 2 January |
| B3 | RRT* for the drives, compared with RRTConnect | `rrt-star` | Done, see [BENCHMARK_RESULTS.md](BENCHMARK_RESULTS.md#rrt-for-the-drives--2027-01-02). The trees keep RRTConnect. The quick benchmark ran on the laptop on 2 January |
| B4 | Something stands in the way of a drive | `obstacle` | Done, see [BT_ARCHITECTURE.md](BT_ARCHITECTURE.md#something-in-the-way-of-a-drive). Ran on the laptop on 2 January |
| Report | New plans of Problem 7, pictures of trees, tables of the ontology, README files | `final-report` | Done. Only documents and `scripts/draw_tree.py`, the robot program is that of `obstacle` |

### New abilities, January

Approved on 2 January, after the version until then was frozen as `frozen-2027-01-02`. Again each part has its own branch and contains the one before.

| Part | Content | Branch | Status |
| --- | --- | --- | --- |
| 1 | 210 complete runs with random trouble, and how many end as they should | `reliability` | Done, see [RELIABILITY.md](RELIABILITY.md) |
| 2 | Problem 8: Tiago opens the dishwasher, loads the glass and closes it | `dishwasher` | Done, see [APPLIANCES.md](APPLIANCES.md) |
| 3 | Problem 9: then it serves a cold drink from the fridge | `cold-drink` | Done, see [APPLIANCES.md](APPLIANCES.md#the-fridge-problem-9) |
| 4 | A page that shows what Tiago thinks, live or later | `live-view` | Done, see [LIVE_VIEW.md](LIVE_VIEW.md) |
| 5 | Tiago remembers what it found in Problem 7, and plans with it | `memory` | Done, see [MEMORY.md](MEMORY.md). Not yet on the laptop |
| 6 | Requests in words, with the ontology and without a language model | `requests` | Done, see [REQUESTS.md](REQUESTS.md). Not yet on the laptop |

The first four ran on the laptop on 2 January, see the [validation log](VALIDATION_LOG.md#the-new-abilities-on-the-target-laptop--2027-01-02). The steps are in [LOCAL_TESTING_WSL.md](LOCAL_TESTING_WSL.md#12-reliability-test).

## Milestone history

These notes were written during each milestone and are kept as a record. Many of their open points are solved since; the table above is current.

Milestone 8B (2026-11-26) moves the orange can tray to the exposed island corner and the blue glass tray beside the sink. A fresh full Problem 1 BT returned `SUCCESS` at the new can target. The standalone `glass_1` task replayed real pickup, loaded arm/base travel, placement and postrelease retreat to the blue tray. A seeded post-can empty-hand return probe passed. The complete seven-action Problem 2 BT and continuous state handoff are the next integration milestone. See `SCENE_ENHANCEMENTS.md` and `VALIDATION_LOG.md`. The visual-run Kautham server has exited after closing a successful problem, so restart it between visual runs if services disappear.

During preparation for Problem 2, a real glass pose/TF probe found that the installed Kautham `CheckCollision` service temporarily applies its queried robot configuration while RViz publishes the resulting attached-object pose. The local server launcher now removes orphaned `/kthm/` model publishers from earlier closed runs; the glass runner restores the last verified robot configuration after arm-planner queries. A full visual regression of these changes is recorded in `VALIDATION_LOG.md`. Build the continuous seven-action Problem 2 BT next; defer arm trajectory smoothing to Milestone 9A.

Person A owns symbolic work, Person B owns motion work, and both own integration and review. Prioritize rubric weights: TAMP/BT 40%, motion/benchmark 30%, PDDL 15%, ontology 10%, scenario 5%; optional work only after core completion.


Milestone 5A (geometry preparation, 2026-11-20): two isolated reference-derived Kautham paths solved; can-1 grasp, attachment, task-station mapping, attached transport, placement and GUI screenshots remain pending. A one-run RRTConnect/RRT smoke test was recorded; the controlled 10-run benchmark is prepared but not yet run. See `PROBLEM_01_MOTION_TEST.md` and `BENCHMARK_PLAN.md`.

Milestone 5A.2 (2026-11-20): task-aligned pickup and recycling base stations are identified. The can-1 arm approach, empty-hand station route, static-can destination approach, corresponding unattached retreats, and partial gripper closure solved in Kautham console. Full finger closure collides with can-1; `kautham_ros`/`ktmpb` are absent, so attach/carry/release remain blocked or untested. Full Problem 1 execution and BT integration are not yet ready. See `CAN_TRANSFER_TEST.md`.

Milestone 5A.3 (2026-11-21): `kautham_ros` and interfaces built and launched in an external ROS workspace. A real service test attached can-1, moved it with a 5 mm arm lift and full arm retreat, solved a loaded base path and moved to its endpoint, then detached. Continuous path replay and collision-free recycling placement remain pending; an attached place-goal collision was measured. `ktmpb_client` and `downward_ros2` remain unbuilt, and no BT was implemented. See `ROS_RUNTIME_SETUP.md` and `ATTACHMENT_TEST.md`.

Milestone 5B (2026-11-21): Kautham console completed 60 controlled trials on two task-aligned queries. RRTConnect Range 0.10 is the measured first choice for both the static-object can-1 arm approach and empty-hand base route. Raw logs, SQLite databases, summary tables and eight charts are archived. Screenshot evidence and actual BT/loaded-motion planner integration remain. See `BENCHMARK_RESULTS.md`.

Milestone 6B (2026-11-25): corrected URDF FK root handling, verified all returned paths in a real complete Kautham transfer, built BehaviorTree.CPP 4.11 action nodes and modular Pick/Move/Place SubTrees, and executed the saved Problem 1 plan through the main BT to a measured recycling goal. A bounded pre-motion PLACE planning retry was demonstrated with one explicitly injected failure. Physical grasp force, gravity-supported placement, screenshots, multi-object execution and ontology remain for later milestones. See `ATTACHMENT_TRANSFORM_DIAGNOSTIC.md`, `BT_ARCHITECTURE.md` and `BT_EXECUTION_TEST.md`.

Milestone 6A (2026-11-24): prepared a real ROS transfer runner and BT action contract. A preliminary service sequence replayed a 53-state loaded base plan and detached the can at the target. A stricter independent URDF FK check then measured 0.10897 m can/gripper local translation drift during arm retreat; actual arm-path replay reproduced the discrepancy. The guarded full run now stops as BLOCKED at retreat. No BT is implemented. See `COMPLETE_CAN_TRANSFER.md` and `BT_IMPLEMENTATION_PLAN.md`.
