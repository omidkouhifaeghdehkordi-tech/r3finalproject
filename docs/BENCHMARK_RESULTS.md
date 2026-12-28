# Milestone 5B: controlled Kautham motion-planning comparison

The experiment follows the [official Kautham benchmarking tutorial](https://sir.upc.edu/projects/kautham_tutorials/intermediate/benchmarking/benchmarking.html): each planner has its own Kautham problem file, and a common benchmark XML supplies the same time and run count. Results below come from actual `kautham-console -b` runs and OMPL logs. Generated configurations are under `scenarios/kitchen_sorting/benchmark_*.xml`; `scripts/prepare_benchmark_configs.py` regenerates them from the verified task XML.

## Experiment design

| Experiment | Query and control mode | Active controls | Object state |
| --- | --- | --- | --- |
| Arm | Can-1 west pickup approach from arm home to the source-derived grasp-side endpoint; `tiago_torso_arm_can1_west.cntr` | Torso lift plus seven arm joints (8 normalized controls) | Can and glass remain static; no attachment. This is an approach path, not a verified force grasp. |
| Base | Pickup station `(0.300,-0.030,0.0055)`, yaw 0°, to recycling station `(1.200,-1.200,0.0055)`, yaw 90°; `tiago_only_mobile.cntr` | `tiago_x`, `tiago_y`, `tiago_rz` (3 normalized controls) | **Empty-hand**; can and glass remain static. Loaded-route feasibility was tested separately through ROS, not benchmarked here. |

Each experiment compares `omplRRT` Range `0.10`, `omplRRTConnect` Range `0.10`, and `omplRRTConnect` Range `0.05`. All configurations within an experiment share the same robot and obstacles, control file, query endpoints, collision checking, solution simplification setting `2`, and 15 s limit. The only planner-file changes are planner name and Range; the Kautham problem's descriptive name also differs. Ten independent OMPL trials per configuration were requested. These are stochastic trials on one machine, not paired random seeds; CPU load can influence measured wall time. No collision geometry or grasp setting was altered.

PRM was not included in this controlled comparison. The required RRT/RRTConnect and supported Range comparison already provide a common, directly comparable parameter study; a PRM roadmap configuration would need its own documented tuning and extra runtime. No PRM result is inferred.

The OMPL log reports planning time in seconds, solution length in **state-space units** (not metres), and collision-check count. Success rate uses all ten trials. Time and length summaries use **solved trials only**; a failed run's 15 s timeout is excluded from successful-path time and its length is not a valid solution metric. Collision checks use all trials, including failures. Raw per-trial fields and status are in `benchmarking/benchmark_trials.csv`; summaries are in `benchmarking/benchmark_summary.csv`. The official `ompl_benchmark_statistics.py` converts each raw log to SQLite `.db` files. `scripts/analyze_benchmarks.py` recreates the CSV and charts; no figure is manually entered.

## Measured results

Kautham 5.3.0 ran on an Intel Core i7-10510U (8 logical CPUs). The two full experiments each used 10 trials per configuration at a 15 s planning cap. Both official SQLite conversions contain 30 trial rows. The independent one-run smoke checks validated configuration loading and log conversion but are excluded from these summaries.

**Arm can-1 approach:**

| Planner, Range | Exact solutions | Solved time median / mean / IQR (s) | Solved path length median / mean / IQR | Collision checks median / mean, all trials |
| --- | ---: | ---: | ---: | ---: |
| RRT, 0.10 | 0/10 | — | — | 52,721 / 52,676 |
| RRTConnect, 0.10 | 10/10 | 4.99 / 5.32 / 2.15 | 12.86 / 12.63 / 2.16 | 33,820 / 34,454 |
| RRTConnect, 0.05 | 10/10 | 7.44 / 7.89 / 2.67 | 13.41 / 13.04 / 1.71 | 44,568 / 45,680 |

All ten RRT runs reached timeout (`status=5`); their duration median was 15.05 s (range 15.00–15.09 s). Those unsuccessful durations are retained in the trial CSV, **not** included as solved planning times. Both RRTConnect configurations returned exact solutions (`status=6`).

**Empty-hand base navigation:**

| Planner, Range | Exact solutions | Solved time median / mean / IQR (s) | Solved path length median / mean / IQR | Collision checks median / mean, all trials |
| --- | ---: | ---: | ---: | ---: |
| RRT, 0.10 | 10/10 | 4.10 / 4.80 / 1.43 | 2.90 / 3.06 / 0.42 | 43,162 / 45,401 |
| RRTConnect, 0.10 | 10/10 | 0.93 / 1.11 / 0.53 | 2.53 / 2.65 / 0.13 | 35,648 / 36,452 |
| RRTConnect, 0.05 | 10/10 | 1.25 / 1.29 / 0.36 | 2.59 / 2.70 / 0.09 | 40,814 / 41,202 |

All base runs returned exact solutions. RRTConnect Range 0.10 was fastest by median and mean here, had the shortest median path, and required fewer median collision checks. Path lengths are OMPL state-space lengths, so arm and base lengths cannot be compared against each other or read as metres.

| Experiment | Success | Solved planning time | Solved path length | Collision checks, all trials |
| --- | --- | --- | --- | --- |
| Arm | ![Arm success](../benchmarking/arm_success_rate.png) | ![Arm time](../benchmarking/arm_planning_time.png) | ![Arm length](../benchmarking/arm_path_length.png) | ![Arm checks](../benchmarking/arm_collision_checks.png) |
| Base, empty-hand | ![Base success](../benchmarking/base_empty_success_rate.png) | ![Base time](../benchmarking/base_empty_planning_time.png) | ![Base length](../benchmarking/base_empty_path_length.png) | ![Base checks](../benchmarking/base_empty_collision_checks.png) |

Raw logs: `benchmarking/raw/benchmark_arm_10runs_20261121T193202Z_20625.log` and `benchmarking/raw/benchmark_base_empty_10runs_20261121T194553Z_21764.log`, with matching `.console.txt` files. Converted databases: `benchmarking/arm_10runs.db`, `benchmarking/base_empty_10runs.db`. Exact per-trial values, including statuses and failures, are in `benchmarking/benchmark_trials.csv`; `benchmarking/benchmark_summary.csv` contains unrounded summary fields where available. The plots are regenerated by the analysis script from these logs.

## Interpretation for the future BT

Use **`omplRRTConnect` with `Range=0.1`** as the initial configuration for both the can-approach arm query and the empty-hand base route. It solved 10/10 in both experiments, versus arm RRT's 0/10, and had the lowest median solved time and median collision checks among the tested choices. Shrinking RRTConnect Range to 0.05 did not improve success and was slower in both measured queries. The arm path-length medians differ modestly and their trial distributions overlap; this is not evidence of a universal path-quality advantage. The base query also favored Range 0.10 on median length. These are recommendations for the **specific static-object queries**. Planner behavior on the attached-can route and PLACE remains unbenchmarked; no BT configuration is executed yet.

Ten runs per configuration are enough to demonstrate the large arm reliability gap on this query, but small timing and length differences can vary with random seed and machine load. No significance test or clearance distribution was measured. Benchmark paths do not resolve the attached-can finger collision at PLACE. The gripper was not visibly seen moving in the recent GUI checks, and the loaded base path has not yet been visually checked at every waypoint. GUI screenshots are still required for the motion-planning submission.

The user visually observed Kautham robot movements avoiding obstacles with small apparent clearance. No minimum-distance measurement or new screenshot is available, so the plots do not claim a quantified safety margin.

## Reproduction

From the project root, on a machine with Kautham 5.3.0 and the copied project models:

```bash
./scripts/run_all_benchmarks.sh --check
./scripts/run_all_benchmarks.sh --smoke arm
./scripts/run_all_benchmarks.sh --smoke base_empty
./scripts/run_all_benchmarks.sh --run arm
./scripts/run_all_benchmarks.sh --run base_empty
python3 scripts/analyze_benchmarks.py \
  benchmarking/raw/benchmark_arm_10runs_20261121T193202Z_20625.log \
  benchmarking/raw/benchmark_base_empty_10runs_20261121T194553Z_21764.log
```

Each invocation writes uniquely named raw logs under `benchmarking/raw/`; use the actual printed filenames for analysis. Do not combine these empty-hand measurements with the separate ROS loaded-object test. For visual evidence, open both task query XMLs in Kautham GUI, use GetPath and Start Move, and capture real arm and base path screenshots under `docs/evidence/kautham/`. Screenshot evidence remains pending.
