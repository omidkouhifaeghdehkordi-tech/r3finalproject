# Project plan

Status on 30 December 2026.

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
| 10 Finalize | Complete report, reproduction, evidence, presentation, GitLab display name `Final Work` | Installation and tests reproduced on a second computer; working version of the report in `REPORT.md`; presentation and GitLab project are missing |

## Next steps

1. **Tidy up:** one main scene for GUI and trees, a settings file per problem, the main benchmark under its official name, correct texts. Done, see `VALIDATION_LOG.md`.
2. **Ontology:** infer the destination from the material, add the fridge, oven, hob and sink, Protégé pictures before and after reasoning. Done, see `ONTOLOGY_DESIGN.md`.
3. **PDDL:** links in both directions and driving costs, so that the planner chooses the order; compare search settings. Done, see `PDDL_DESIGN.md`.
4. **Behavior Trees:** a tree for Problem 3, and trees built from the plans, so that a new plan needs no new tree. Done, see `BT_ARCHITECTURE.md`.
5. **Motion planning:** measure new drives, explain the controlled joints of each action, picture the base query in the GUI. Done, see `CONTROL_MODES.md` and `BENCHMARK_RESULTS.md`.
6. **Report:** one complete text with the six parts that the course requires. Working version done, see `REPORT.md`. To be updated when the project changes.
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
