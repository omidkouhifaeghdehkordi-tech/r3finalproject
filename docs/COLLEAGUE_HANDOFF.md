# Colleague handoff — 24 November 2026

> **Old note, kept as a record.** It describes the project on 24 November 2026. The branch names and open tasks below are out of date. For the current state, see the [README](../README.md), the [project plan](PROJECT_PLAN.md) and the [requirements](REQUIREMENTS_MATRIX.md).

Continue from branch `feature/milestone-5b-benchmarking`. This branch contains Milestones 0–5B, including the custom Tiago scene, three solved PDDL problems, ROS can-attachment test, and the completed arm/base planner benchmarks. `main` remains an earlier reviewed baseline; do not start new work from `main` without bringing in the feature branch.

## Read first

1. `README.md` for the scenario and current report outline.
2. `docs/REQUIREMENTS_MATRIX.md` for the grading checklist and current statuses.
3. `docs/PROJECT_PLAN.md` and `docs/VALIDATION_LOG.md` for completed versus pending work.
4. `docs/ATTACHMENT_TEST.md` and `docs/BENCHMARK_RESULTS.md` for the latest real execution evidence.
5. `docs/TEAM_WORKFLOW.md` before editing shared scene or configuration files.

## Quick local checks

Run from the project root after installing the documented course dependencies:

```bash
python3 scripts/validate_project.py
python3 -m unittest discover -s tests -q
./scripts/run_kitchen_sorting.sh --check
./scripts/run_all_benchmarks.sh --check
```

`--check` commands are preflights; they do not rerun the Kautham GUI or the 60-trial benchmark. The benchmark's raw logs, SQLite databases, CSV summaries and charts are already committed. The ROS manipulation runtime is an **external** sibling workspace, not part of this repository; see `docs/ROS_RUNTIME_SETUP.md` for the exact course checkout and build recipe. If that runtime is installed, start `./scripts/run_kautham_ros_server.sh` in one terminal and run `./scripts/run_can1_attachment_test.sh --transport` in another.

## Next shared work

- Resolve the attached can's left-finger collision at the recycling arm goal, then verify a collision-free PLACE, detach, and retreat. Do not change collision geometry or mark the PDDL task complete until the physical simulation sequence is checked.
- Capture real Kautham GUI screenshots of the arm/base queries and paths; visually inspect the loaded base path at its waypoints and the gripper movement. The prior visual observations have no saved screenshots.
- Build and test the course BT runtime and modular Pick/Move/Place SubTrees. `docs/PDDL_TO_BT_MAPPING.md` gives the current service contract and the measured initial planner setting: RRTConnect Range `0.1` for the tested arm approach and empty-hand base route. The loaded route and PLACE were not benchmarked.
- Person A can continue the ontology and symbolic report sections in parallel; Person B owns motion and collision investigation. Both review BT integration and the final report.

Work in a new feature branch from `feature/milestone-5b-benchmarking`, keep raw evidence, and update the requirements matrix and validation log with every meaningful result. The course still requires a group GitLab project with display name **Final Work** by presentation day; a GitHub collaboration copy does not satisfy that separate delivery requirement.
