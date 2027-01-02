# Benchmarking

Milestone 5B contains two completed real Kautham experiments: ten runs each for three planner configurations on the can-1 west arm approach and the task-aligned **empty-hand** base route. `raw/` preserves uniquely named OMPL and console logs; the two `.db` files are produced by the official OMPL converter, while `benchmark_trials.csv`, `benchmark_summary.csv`, and eight PNG figures are recreated by `scripts/analyze_benchmarks.py`. See `../docs/BENCHMARK_RESULTS.md` for full results and exact commands. The upstream `Tiago_BT/benchmarking.xml` refers to a missing `tiago_kitchen_scenario_rrt_connect.xml`, so it was not used unchanged.


## Glass motions in the task scene

`glass_motions_summary.csv`, `glass_motions_outcomes.png` and `glass_motions_times.png` summarize 700 trials with the glass, measured through the ROS services. The trials are `raw/glass_*_20261229_?.csv`; the `.log` files of the same name hold the console output. `scripts/run_glass_benchmark.sh` repeats the experiment and writes new files to `raw/`.

`poses_summary.csv`, `poses_outcomes.png` and `poses_times.png` summarize 1,000 trials of the glass and can motions with the fixed poses that were introduced afterwards. The trials are `raw/poses_*_20261229_?.csv`.

`glass_first_arm_*` and `glass_first_drives_*` summarize 1,560 trials in the order of the present plan, glass first. They also cover the empty drives and the pour with all joints. The trials are `raw/glass_first_*_20261230_?.csv`.

`kitchens_*` summarize 1,520 trials of the can in the simple and in the messy kitchen, and of the bottle. The trials are `raw/{simple_can,messy_can,bottle}_*_20261230_?.csv`. `kitchens_new_pose_*` summarize 600 trials after one more arm pose was added for the can and one for the bottle, from `raw/new_pose_*_20261230_?.csv`. In the tables `cokecan_1@messy` is the can in the messy kitchen.

`star_drives_*` compare RRT* with RRTConnect on the five drives, 500 trials. The trials are `raw/star_*_20270102_?.csv`. They also have the turning of the base.

`robot_comparison.csv` holds 240 empty drives of Tiago and of Tiago Dual (`scripts/compare_robots.py`).

## Complete runs

`reliability.csv` holds 210 complete runs of Problems 1 to 7 with random trouble, one line for each run, and `reliability.png` shows them. `reliability_repeat.csv` holds the wrong ones again after the correction (`scripts/run_reliability.sh`). See [RELIABILITY.md](../docs/RELIABILITY.md).

## Memory

`memory.csv` holds Problem 7 in all eight kitchens with every memory, planned with Fast Downward and without a robot. `memory_visits.csv` and `memory_visits.png` show what follows from it for 20 visits (`scripts/compare_memory.py --save`). See [MEMORY.md](../docs/MEMORY.md).

## Drives and search methods for the PDDL

`drive_lengths.csv` holds 120 planned base paths between the four stations, `drive_lengths_bottle.csv` 80 paths from and to the station of the bottle, `drive_lengths_sponge.csv` 100 paths from and to the sponge, and `drive_lengths_dishwasher.csv` 200 paths between the stations of Problem 8, with the dishwasher open. `drive_lengths_drink.csv` holds 360 paths to and from the three new stations of Problem 9, with the dishwasher and the fridge open. Their medians are the driving distances in the PDDL problems (`scripts/measure_drives.py`). `planner_comparison.csv` compares five search methods of Fast Downward (`scripts/plan_tasks.py --compare --save`). Both are explained in [PDDL_DESIGN.md](../docs/PDDL_DESIGN.md).

## Milestone 5A raw experiments

`raw/` also retains the earlier one-run reference-arm smoke test. That older query is distinct from the Milestone 5B can-1 arm query and is excluded from its statistics. `./scripts/run_problem1_geometry_checks.sh` wrote those earlier logs with unique names; `./scripts/run_all_benchmarks.sh` writes the Milestone 5B logs without replacing them.
