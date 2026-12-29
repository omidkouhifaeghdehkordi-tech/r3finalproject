# Project plan

| Milestone | Exit evidence | Status |
| --- | --- | --- |
| 0 Audit | Source and environment inventory, access blockers | Implemented; source runtime still unverified |
| 1 Scaffold | Standalone Git repository, matrix, docs, static checks | Tested static checks; runtime pending milestone 2 |
| 2 Reproduce Tiago example | GUI loaded scene and successful original query | User-verified GUI path and full animation; screenshot evidence pending |
| 3 Customized scene | Named authored Kautham XML, feasible objects/destinations, real path | User-verified custom GUI path and animation; destination placement clearance and screenshots pending |
| 4 PDDL | Three different problems and real planner solutions | Tested: three Fast Downward plans and action-state replay; future BT/geometry mapping pending |
| 5 Benchmark | Challenging query, comparable planner runs, logs and interpretation | Tested: can-1 arm and empty-hand base, 10 runs × 3 configs each, raw logs/DB/CSV/charts; GUI screenshots and loaded-object benchmark remain pending |
| 6 Modular BTs | Move/Pick/Place action SubTrees executed individually | Tested for Problem 1; only can-1 geometry mapped |
| 7 Integration | One PDDL plan solved by final BT, settings supported by benchmark | Tested for Problem 1 in Kautham ROS; screenshots pending |
| 8 Ontology | OWL model, actual inference and Protégé evidence | OWL model and HermiT inference tested; Protégé screenshots of the glass captured, class hierarchy and can pending. Called Milestone 7 in the current work request. |
| 9 Optional enhancement | One scoped improvement after required workflow | Optional, not started |
| 10 Finalize | Complete report, reproduction, evidence, presentation, GitLab display name `Final Work` | Not started |

The current extension milestone **8B (2026-11-26)** moves the orange can tray to the exposed island corner and the blue glass tray beside the sink. A fresh full Problem 1 BT returned `SUCCESS` at the new can target. The standalone `glass_1` task replayed real pickup, loaded arm/base travel, placement and postrelease retreat to the blue tray. A seeded post-can empty-hand return probe passed. The complete seven-action Problem 2 BT and continuous state handoff are the next integration milestone. See `SCENE_ENHANCEMENTS.md` and `VALIDATION_LOG.md`. The visual-run Kautham server has exited after closing a successful problem, so restart it between visual runs if services disappear.

During preparation for Problem 2, a real glass pose/TF probe found that the installed Kautham `CheckCollision` service temporarily applies its queried robot configuration while RViz publishes the resulting attached-object pose. The local server launcher now removes orphaned `/kthm/` model publishers from earlier closed runs; the glass runner restores the last verified robot configuration after arm-planner queries. A full visual regression of these changes is recorded in `VALIDATION_LOG.md`. Build the continuous seven-action Problem 2 BT next; defer arm trajectory smoothing to Milestone 9A.

Person A owns symbolic work, Person B owns motion work, and both own integration and review. Prioritize rubric weights: TAMP/BT 40%, motion/benchmark 30%, PDDL 15%, ontology 10%, scenario 5%; optional work only after core completion.


Milestone 5A (geometry preparation, 2026-11-20): two isolated reference-derived Kautham paths solved; can-1 grasp, attachment, task-station mapping, attached transport, placement and GUI screenshots remain pending. A one-run RRTConnect/RRT smoke test was recorded; the controlled 10-run benchmark is prepared but not yet run. See `PROBLEM_01_MOTION_TEST.md` and `BENCHMARK_PLAN.md`.

Milestone 5A.2 (2026-11-20): task-aligned pickup and recycling base stations are identified. The can-1 arm approach, empty-hand station route, static-can destination approach, corresponding unattached retreats, and partial gripper closure solved in Kautham console. Full finger closure collides with can-1; `kautham_ros`/`ktmpb` are absent, so attach/carry/release remain blocked or untested. Full Problem 1 execution and BT integration are not yet ready. See `CAN_TRANSFER_TEST.md`.

Milestone 5A.3 (2026-11-21): `kautham_ros` and interfaces built and launched in an external ROS workspace. A real service test attached can-1, moved it with a 5 mm arm lift and full arm retreat, solved a loaded base path and moved to its endpoint, then detached. Continuous path replay and collision-free recycling placement remain pending; an attached place-goal collision was measured. `ktmpb_client` and `downward_ros2` remain unbuilt, and no BT was implemented. See `ROS_RUNTIME_SETUP.md` and `ATTACHMENT_TEST.md`.

Milestone 5B (2026-11-21): Kautham console completed 60 controlled trials on two task-aligned queries. RRTConnect Range 0.10 is the measured first choice for both the static-object can-1 arm approach and empty-hand base route. Raw logs, SQLite databases, summary tables and eight charts are archived. Screenshot evidence and actual BT/loaded-motion planner integration remain. See `BENCHMARK_RESULTS.md`.

Milestone 6B (2026-11-25): corrected URDF FK root handling, verified all returned paths in a real complete Kautham transfer, built BehaviorTree.CPP 4.11 action nodes and modular Pick/Move/Place SubTrees, and executed the saved Problem 1 plan through the main BT to a measured recycling goal. A bounded pre-motion PLACE planning retry was demonstrated with one explicitly injected failure. Physical grasp force, gravity-supported placement, screenshots, multi-object execution and ontology remain for later milestones. See `ATTACHMENT_TRANSFORM_DIAGNOSTIC.md`, `BT_ARCHITECTURE.md` and `BT_EXECUTION_TEST.md`.

Milestone 6A (2026-11-24): prepared a real ROS transfer runner and BT action contract. A preliminary service sequence replayed a 53-state loaded base plan and detached the can at the target. A stricter independent URDF FK check then measured 0.10897 m can/gripper local translation drift during arm retreat; actual arm-path replay reproduced the discrepancy. The guarded full run now stops as BLOCKED at retreat. No BT is implemented. See `COMPLETE_CAN_TRANSFER.md` and `BT_IMPLEMENTATION_PLAN.md`.
