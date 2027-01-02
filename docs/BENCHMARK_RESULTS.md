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

The arm experiment is also available as `kitchen_sorting_benchmarking.xml`, the benchmark file name that the course asks for. It has the same three configurations, runs and limits as `benchmark_arm_10runs.xml`. Repeated with that file on 2026-12-29 on another computer, the order was the same: RRT 0/10, RRTConnect 0.10 10/10 with a median of 4.64 s, RRTConnect 0.05 10/10 with 6.29 s (`benchmarking/raw/kitchen_sorting_benchmarking_20261229.log`).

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

# Glass motions in the task scene — 2026-12-29

The experiment above uses static objects and a scene without the trays. This one measures the six motions that handle the glass in Problem 2, in the state where the Behavior Tree plans them: the can is already sorted, both trays are present, and the glass is attached whenever the robot carries it. Since 30 December the plan sorts the glass first, so a new run of the script measures the glass motions with the can still on the counter. The numbers here and in the next section belong to the earlier order. The [last section](#all-motions-in-the-order-of-the-plan--2026-12-30) repeats the measurement in the new one.

## Method

`kautham-console -b` cannot hold an object, so `scripts/benchmark_glass_motions.py` uses the Kautham ROS services. It executes the saved Problem 2 plan with the project's motion code, stops before each glass motion, and plans it 20 times with every setting without moving the robot. All settings of a motion take turns, so a slow phase of the computer affects all of them. Trials start in different seconds, because Kautham seeds its planners from the clock in whole seconds.

- **Limit:** 15 s per Kautham query, as in the first benchmark. The approach consists of two queries and the retreat from the glass of four. The BT allows 30 s or more.
- **Planners:** RRT and RRTConnect with several values of Range, and PRM with Kautham's default settings.
- **Usable:** Kautham solved the query, the path does not spill, and an independent check finds no collision. That check tests the whole path in steps of at most 0.005 of each joint's range.

SBL, KPIECE and ProjEST crashed Kautham 5.3.0 in this scene. In three short attempts each, TRRT and LazyRRT solved nothing. TRRTConnect has no Range setting in Kautham. These planners are not part of the comparison.

## Results

![Usable paths](../benchmarking/glass_motions_outcomes.png)

![Planning times](../benchmarking/glass_motions_times.png)

| Motion | Planned joints | First setting in the BT | Usable | Median time | Best setting tested | Usable | Median time |
| --- | --- | --- | ---: | ---: | --- | ---: | ---: |
| Approach the glass | torso and arm (8) | RRTConnect 0.10 | 11/20 | 3.71 s | the same | 11/20 | 3.71 s |
| Lift away, glass full | torso, arm, gripper (9) | RRTConnect 0.02 | 20/20 | 0.17 s | PRM | 20/20 | 0.01 s |
| Drive with the glass | base (3) | RRTConnect 0.10 | 20/20 | 0.05 s | PRM or the same | 20/20 | 0.04 s |
| Tip over the sink | wrist (3) | RRTConnect 0.02 | 20/20 | 0.71 s | PRM | 20/20 | 0.02 s |
| Place the glass | torso, arm, gripper (9) | RRTConnect 0.10 | **5/20** | 0.20 s | RRTConnect 0.05 | 20/20 | 1.26 s |
| Retreat from the glass | torso and arm (8) | RRTConnect 0.10 | **9/20** | 1.49 s | RRTConnect 0.02 | 20/20 | 2.49 s |

Times are medians over the solved runs. The full table with 95% intervals is `benchmarking/glass_motions_summary.csv`.

## What the results show

**Kautham accepts paths that touch something.** Neighbouring states in its arm paths are up to 0.027 of a joint's range apart, and no setting for a closer check was found. In 130 of 577 solved runs the independent check found contacts in between: the gripper with the glass, the arm with the counter, or the carried glass with the tray rim or the counter. They are short, at most 4% of a path. Earlier logs of the project contain them as `MOTION FALLBACK` messages.

**A smaller Range gives cleaner paths and costs time.** Its tree edges are shorter, so they are checked at closer intervals. Placing the glass goes from 5/20 usable paths at Range 0.10 to 20/20 at 0.05. The retreat goes from 9/20 to 13/20 at 0.05 and 20/20 at 0.02. The larger detours of a large Range also matter for liquid: two of 20 paths at Range 0.10 would have spilled.

**The approach needs a better geometric description, not another planner.** Its last few degrees pass the glass so closely that every setting either fails or touches it often. RRTConnect 0.05, the second choice of the BT, touched the glass in 20 of 20 runs.

**The control mode matters more than the planner.** For the two empty-handed motions, RRTConnect 0.10 was also measured in two simpler ways:

| Control mode | Approach | Retreat |
| --- | ---: | ---: |
| Fingers fixed open, fixed poses on the way (used) | 11/20 | 9/20 |
| Fingers fixed open, one search | 1/20 | 0/20 |
| Fingers planned as a ninth joint, one search | 2/20 | 0/20 |

**PRM is fast where the task is easy.** It first tries to join start and goal directly. For the lift, the drive and the pour that straight line is free, so all 20 runs returned the same path. For the approach the straight line touches the glass, and PRM returned it every time.

## Consequences for the Behavior Tree

Applied later the same day and measured in [the next section](#motions-next-to-the-objects-with-fixed-poses--2026-12-29).

1. Start the placement with RRTConnect 0.05 and the retreat with RRTConnect 0.02.
2. Refuse a planned path that touches something, as is already done for spilling, so that the Fallback tries the next setting.
3. Add a pose directly in front of the glass, so that the last part of the approach and the first part of the retreat follow the gripper's own direction.

## Limits

- One computer with 4 cores, on which three benchmark processes ran at the same time. Times are measured at the service call and are typically 0.007 s longer than Kautham's own, which matters only for the values near 0.01 s.
- With 20 runs, a result of 20/20 means a success rate of at least 84% (95% interval).
- **Kautham does not free the memory of its queries.** One server reached 7 GB after 119 trials and was stopped by the system. The interrupted rounds were dropped, and the missing ones were measured with new servers. Finished rounds show no slowdown. `run_glass_benchmark.sh` now uses a new server for each motion and at most 10 runs.
- The can motions were not measured this way. They also use RRTConnect 0.10, so contacts between the checked states are likely there too. The next section confirms this.

## Reproduction

```bash
./scripts/run_glass_benchmark.sh --runs 20
```

The figures and the table above come from the archived trials:

```bash
python3 scripts/analyze_glass_benchmark.py benchmarking/raw/glass_*_20261229_?.csv --folder benchmarking --name glass_motions
```

Bold in the figures is the setting used at that time. To repeat this experiment, or to redraw the figures with the same bold settings, use the project at commit `b298dc5`.

# Motions next to the objects with fixed poses — 2026-12-29

The section above ends with three consequences. This one describes how they were applied, and measures the result for the glass and, for the first time, for the can.

## What changed

- **Refusal.** `PlanMotion` checks each planned path in small steps and refuses one that touches something. The Behavior Tree then tries its next setting.
- **Poses.** Every arm motion next to an object now passes one or more fixed poses, except lifting the full glass away, which was already usable in 20 of 20 runs. The poses were found by a search in Kautham for places with room on all sides, so that a straight line between neighbouring poses touches nothing. With an open hand the planner no longer moves the fingers.
- **Range.** Arm motions start with RRTConnect 0.05 instead of 0.10. The base keeps 0.10, and the two motions with liquid keep 0.02.

The can got its poses because refusal alone was not enough. Its single search with Range 0.10 often touched something, and the finer second choice then needed up to 22 s for one approach.

## Method

As above: 20 runs of every setting in the task state of Problem 2, 15 s per query, settings taking turns, three benchmark processes at a time. "Before" is the first setting the tree used until now. For the can it was measured in the same experiment as one search with Range 0.10 in which the planner also moves the fingers. For the glass it comes from the section above.

A path refused by `PlanMotion` counts as touching. If one leg fails, the later legs are not planned, so the time of a refused run is the time until the refusal.

## Results

| Motion | Before: usable | Median time | Now: first setting | Usable | Median time | Longest |
| --- | ---: | ---: | --- | ---: | ---: | ---: |
| Approach the glass | 11/20 | 3.71 s | RRTConnect 0.05 | 20/20 | 0.36 s | 0.42 s |
| Place the glass | 5/20 | 0.20 s | RRTConnect 0.05 | 20/20 | 0.27 s | 0.30 s |
| Retreat from the glass | 9/20 | 1.49 s | RRTConnect 0.05 | 20/20 | 0.69 s | 0.90 s |
| Approach the can | 3/20 | 0.77 s | RRTConnect 0.05 | 20/20 | 0.33 s | 0.40 s |
| Lift the can away | 7/20 | 2.07 s | RRTConnect 0.05 | 20/20 | 0.34 s | 0.50 s |
| Place the can | 8/20 | 0.47 s | RRTConnect 0.05 | 20/20 | 0.29 s | 0.46 s |
| Retreat from the can | 7/20 | 0.42 s | RRTConnect 0.05 | 20/20 | 0.12 s | 0.17 s |
| **The seven arm motions** | **50/140** | | | **140/140** | | |
| Drive with the can | not changed | | RRTConnect 0.10 | 19/20 | 0.09 s | 0.17 s |
| Drive back empty | not changed | | RRTConnect 0.10 | 20/20 | 0.11 s | 0.18 s |

![Usable paths with fixed poses](../benchmarking/poses_outcomes.png)

![Planning times with fixed poses](../benchmarking/poses_times.png)

The full table is `benchmarking/poses_summary.csv`. It covers 1,000 trials.

## What the results show

**The poses matter more than the planner.** With them, RRTConnect at Range 0.05 and 0.02 and PRM gave a usable path in every run of all seven arm motions. Without them, one search with Range 0.10 was usable in 28 of 140 runs of the same experiment. RRT stays unreliable even with the poses, from 1/20 to 18/20.

**A smaller Range is still the safer choice.** With the poses, Range 0.10 is faster, but 5 of 20 retreats from the glass and 1 of 20 approaches to the can touched something. Range 0.05 costs 0.1 to 0.3 s more.

**The arm takes a shorter way.** The typical travel of the arm joints falls from 12.5 to 5.6 rad for the approach to the can and from 14.1 to 5.9 rad for the approach to the glass, compared with one search.

**PRM is the fastest here,** because the straight line between the poses is free and PRM tries it first. The tree keeps RRTConnect: the difference is below a second, and PRM drives the base on longer routes, 3.8 instead of 2.2 m with the can.

**The Fallback is still needed.** One of 20 drives with the can touched something. In one full run of Problem 2 the first plan for leaving the glass was refused, although this motion had 20/20 here, and the second setting solved it.

## Correction to the check of the base

The base yaw wraps: 0 and 1 are the same direction. A first version of the finer check interpolated the long way round there and reported contacts on the empty drive back that do not happen. `spaced_base_controls` now turns the short way. The published result for driving with the glass is not affected: that check found no contact in any run.

## Limits

- One computer with 4 cores and three benchmark processes at a time. With 20 runs, 20/20 means a success rate of at least 84% (95% interval).
- The poses belong to these object positions and base stations. Another position needs new poses, or a search without them.
- The check is finer than Kautham's, but still in steps. An arm joint moves at most 0.005 of its range between two states, about 1 to 2 degrees.

- After the measurement, a repeated lookup in the path check was removed and playback was changed to skip nearly identical states. Neither affects the measured planning.

## Reproduction

```bash
./scripts/run_glass_benchmark.sh --runs 20 approach place clear
./scripts/run_glass_benchmark.sh --can --runs 20
```

The figures and the table above come from the archived trials:

```bash
python3 scripts/analyze_glass_benchmark.py benchmarking/raw/poses_*_20261229_?.csv --folder benchmarking --name poses
```

# All motions in the order of the plan — 2026-12-30

Since 30 December the planner decides the order of Problem 2 and starts with the glass. The two sections above were measured with the can first. This one repeats them in the new order and adds two things that were never measured: the empty drives, and the pour with all nine joints.

## Method

As above: 20 runs of every setting in the task state, 15 s per query, settings taking turns, three benchmark processes at a time. In total 1,560 trials.

- **State of the scene.** The glass motions are planned with the can still on the counter, the can motions with the glass already in its tray.
- **Empty drives.** Can pickup to glass pickup and glass storage to can pickup are the two empty drives of Problem 2. Recycling to can pickup is the empty drive of Problem 3, measured in the initial state of that problem.
- **Pour.** The same start and goal, planned once with the three wrist joints, as in the project, and once with torso, arm and fingers.

## Arm motions

![Usable paths of the arm motions](../benchmarking/glass_first_arm_outcomes.png)

![Planning times of the arm motions](../benchmarking/glass_first_arm_times.png)

First setting of the Behavior Tree, compared with the earlier order:

| Motion | Setting | Usable, can first | Usable, glass first | Median time, can first | Median time, glass first |
| --- | --- | ---: | ---: | ---: | ---: |
| Approach the glass | RRTConnect 0.05 | 20/20 | 20/20 | 0.36 s | 0.32 s |
| Lift away, glass full | RRTConnect 0.02 | 20/20 | 20/20 | 0.17 s | 0.16 s |
| Tip over the sink | RRTConnect 0.02 | 20/20 | 20/20 | 0.71 s | 0.64 s |
| Place the glass | RRTConnect 0.05 | 20/20 | 20/20 | 0.27 s | 0.25 s |
| Retreat from the glass | RRTConnect 0.05 | 20/20 | 18/20 | 0.69 s | 0.61 s |
| Approach the can | RRTConnect 0.05 | 20/20 | 20/20 | 0.33 s | 0.30 s |
| Lift the can away | RRTConnect 0.05 | 20/20 | 20/20 | 0.34 s | 0.30 s |
| Place the can | RRTConnect 0.05 | 20/20 | 20/20 | 0.29 s | 0.25 s |
| Retreat from the can | RRTConnect 0.05 | 20/20 | 20/20 | 0.12 s | 0.10 s |

**The order does not matter for the arm.** No path planned with the settings of the tree touched the other object. In the whole experiment one path did: an approach to the glass in one search with planned fingers touched the can. The two refused retreats from the glass touched the kitchen with the third arm link on the last leg. All times are slightly shorter than on 29 December, which points to the computer and not to the order.

## Pour with the wrist or with all joints

| Setting | Wrist, 3 joints | All 9 joints |
| --- | ---: | ---: |
| RRTConnect 0.10 | 13/20 | 5/20 |
| RRTConnect 0.05 | 20/20 | 9/20 |
| RRTConnect 0.02 (used) | 20/20 | 11/20 |
| PRM | 20/20 | 20/20 |

With all joints, 19 of the 60 RRTConnect paths tilt the glass beside the basin and 14 touch something. PRM joins start and goal with a straight line, which is free here, so it never moves the other joints. [CONTROL_MODES.md](CONTROL_MODES.md) discusses what this means for the choice of joints.

## Drives

![Length of the drives](../benchmarking/glass_first_drives_lengths.png)

![Usable paths of the drives](../benchmarking/glass_first_drives_outcomes.png)

| Drive | RRTConnect 0.10 (used) | RRTConnect 0.05 | PRM | RRT 0.10 |
| --- | --- | --- | --- | --- |
| With the glass, pickup to storage | 20/20, 0.24 m, 0.05 s | 20/20, 0.20 m, 0.90 s | 20/20, 0.16 m, 0.04 s | 20/20, 0.43 m, 0.18 s |
| With the can, pickup to recycling | 18/20, 2.17 m, 0.07 s | 20/20, 2.18 m, 1.37 s | 20/20, 5.03 m, 0.11 s | 18/20, 2.40 m, 0.21 s |
| Empty, can pickup to glass pickup | 20/20, 0.52 m, 0.01 s | 20/20, 0.48 m, 0.09 s | 20/20, 0.45 m, 0.01 s | 20/20, 0.61 m, 0.07 s |
| Empty, glass storage to can pickup | 20/20, 0.63 m, 0.04 s | 20/20, 0.56 m, 0.64 s | 20/20, 0.54 m, 0.03 s | 20/20, 0.93 m, 0.13 s |
| Empty, recycling to can pickup | 16/20, 2.15 m, 0.07 s | 20/20, 2.13 m, 1.30 s | 19/20, 3.16 m, 0.11 s | 20/20, 2.76 m, 0.19 s |

Usable runs, median length and median planning time. The times are also in `glass_first_drives_times.png`.

**PRM is best where the way is free and worst where it is not.** On the three short drives it returns the straight line. The two long drives lead around the corner of the counter, and there its paths are up to 8.9 m long.

**The long drives pass the corner closely.** Range 0.10 was usable in 34 of 40 long drives, Range 0.05 in 40 of 40. The refused paths touched the kitchen with the base or the torso.

## Consequences for the Behavior Tree

**No setting was changed.** Range 0.05 is more reliable for the long drives, but it plans for 1.3 to 1.4 s instead of 0.07 s. The tree already contains both: it starts with 0.10, refuses a path that touches something, and then tries 0.05. That costs the longer time in about one of seven long drives instead of in all of them. The retreat from the glass works the same way, with 0.02 as its second setting.

**The distances in the PDDL stay.** The medians of the five drives differ by at most 14 cm from the values in the problem files, and glass first remains 1.8 m shorter than can first.

## Limits

The limits of the sections above also apply here. In addition, the pour with all joints was measured with one start and one goal only.

## Reproduction

```bash
./scripts/run_glass_benchmark.sh --runs 20
./scripts/run_glass_benchmark.sh --can --runs 20
./scripts/run_glass_benchmark.sh --drives --runs 20
```

The figures and tables above come from the archived trials:

```bash
python3 scripts/analyze_glass_benchmark.py benchmarking/raw/glass_first_*_{approach,retreat,tip,place,clear}_*.csv --folder benchmarking --name glass_first_arm
python3 scripts/analyze_glass_benchmark.py benchmarking/raw/glass_first_*{transport,to_glass,to_can}_*.csv --folder benchmarking --name glass_first_drives
```

# Simple and messy kitchen — 2026-12-30

Problem 4 uses a second scene. A bottle stands in front of the glass, and later beside the can in a longer tray. Does the same motion become harder in this kitchen? The four can motions were measured in both scenes in the same session, and the motions of the bottle were measured for the first time.

## Method

As above: 20 runs of every setting in the task state, 15 s per query, settings taking turns, two to four benchmark processes at a time. In the second part other simulations ran beside them for some minutes, so small differences in time mean nothing. In total 2,120 trials.

- **Same motion, two scenes.** Start, goal, arm poses and planner settings are the same. Only the obstacles differ.
- **State of the scene.** In the simple kitchen the glass is already sorted, as in Problem 2. In the messy kitchen the bottle and the glass are already sorted, as in Problem 4.
- The sponge of Problem 6 was added to the messy scene after these measurements. It stands 35 cm from the can.

## First result: one motion becomes much harder

![Usable paths in both kitchens](../benchmarking/kitchens_outcomes.png)

![Planning times in both kitchens](../benchmarking/kitchens_times.png)

Usable runs and median planning time of the solved runs, first setting of the tree (RRTConnect 0.05):

| Motion | Simple kitchen | Messy kitchen |
| --- | ---: | ---: |
| Approach the can | 20/20, 0.28 s | 20/20, 0.29 s |
| Lift the can away | 20/20, 0.28 s | 20/20, 0.28 s |
| Place the can | 20/20, 0.26 s | 16/20, 10.55 s |
| Retreat from the can | 20/20, 0.10 s | 12/20, 2.18 s |

**At the pickup nothing changes.** The bottle is gone when Tiago takes the can.

**At the tray everything changes.** The bottle stands 6 cm beside the can. In the simple kitchen the straight way from the folded arm to the pose above the can is free, so RRTConnect and PRM find it at once. In the messy kitchen the hand hits the bottle on this way, and the planner has to find a detour in a space of 8 joints:

| Setting | Place, simple | Place, messy | Retreat, simple | Retreat, messy |
| --- | ---: | ---: | ---: | ---: |
| RRTConnect 0.05 (used) | 20/20, 0.26 s | 16/20, 10.55 s | 20/20, 0.10 s | 12/20, 2.18 s |
| RRTConnect 0.10 | 20/20, 0.07 s | 11/20, 1.26 s | 20/20, 0.13 s | 20/20, 3.72 s |
| RRTConnect 0.02 | 20/20, 0.62 s | 0/20 | 20/20, 0.24 s | 12/20, 9.97 s |
| PRM | 20/20, 0.02 s | 17/20, 0.07 s | 20/20, 0.03 s | 20/20, 0.06 s |
| RRT 0.10 | 10/20, 1.06 s | 1/20, 6.54 s | 18/20, 1.18 s | 18/20, 3.78 s |

**The finest Range is the worst here.** RRTConnect 0.02 found no way to place the can within 15 s in 20 runs. It grows its trees in tiny steps, which is good along a known direction and bad for a search. PRM is fast, because its samples are spread over the whole space, but some of its paths touch something.

## Second result: a better description solves it

The arm now passes one more pose on this way, `UNFOLD_AT_COUNTER`, which was already used at the glass. From there the hand reaches the can from the free side. The same poses are used in both kitchens.

![Usable paths with the additional pose](../benchmarking/kitchens_new_pose_outcomes.png)

| Setting | Place, simple | Place, messy | Retreat, simple | Retreat, messy |
| --- | ---: | ---: | ---: | ---: |
| RRTConnect 0.05 (used) | 20/20, 0.24 s | 20/20, 0.23 s | 20/20, 0.24 s | 20/20, 0.24 s |
| RRTConnect 0.10 | 20/20, 0.10 s | 20/20, 0.10 s | 18/20, 0.10 s | 20/20, 0.11 s |
| RRTConnect 0.02 | 20/20, 0.55 s | 20/20, 0.52 s | 20/20, 0.56 s | 20/20, 0.57 s |
| PRM | 20/20, 0.04 s | 20/20, 0.03 s | 20/20, 0.04 s | 20/20, 0.04 s |
| RRT 0.10 | 18/20, 0.90 s | 0/20 | 17/20, 0.88 s | 9/20, 6.73 s |

With the setting of the tree, placing the can beside the bottle now takes as long as in the empty tray. **Again the description of the motion matters more than the planner**, as in the [experiment with the glass](#motions-next-to-the-objects-with-fixed-poses--2026-12-29). In the simple kitchen the additional leg costs at most 0.15 s.

Plain RRT stays unreliable. It has to find a path for every leg, and beside the bottle it often runs out of time. The project does not use it.

## The bottle

| Motion | Usable, median time | Setting of the tree |
| --- | ---: | --- |
| Approach the bottle | 20/20, 0.30 s | RRTConnect 0.05 |
| Drive with the bottle | 17/20, 0.08 s | RRTConnect 0.10 |
| Place the bottle | 20/20, 0.23 s | RRTConnect 0.05 |
| Retreat from the bottle | 20/20, 0.10 s | RRTConnect 0.05 |

Lifting the bottle away was the weak motion: 11/20, 0.31 s with RRTConnect 0.05, because the held bottle passed the can too closely. With the further pose `BOTTLE_PAST_CAN` it is 20/20, 0.33 s. PRM, which takes the straight line when it can, went from 0 to 20 usable paths.

## Reproduction

```bash
./scripts/run_glass_benchmark.sh --can --runs 20 approach retreat place clear
./scripts/run_glass_benchmark.sh --can-messy --runs 20 approach retreat place clear
./scripts/run_glass_benchmark.sh --bottle --runs 20
```

The figures and tables come from the archived trials, before and after the additional pose:

```bash
python3 scripts/analyze_glass_benchmark.py benchmarking/raw/{simple_can,messy_can,bottle}_*_20261230_*.csv --folder benchmarking --name kitchens
python3 scripts/analyze_glass_benchmark.py benchmarking/raw/new_pose_*.csv --folder benchmarking --name kitchens_new_pose
```

# Tiago and Tiago Dual — 2026-12-30

Does our choice of the base settings also hold for another robot? Tiago Dual is in the course examples. It has the same mobile base and two arms instead of one.

## Method

- Both robots drive the three empty drives of Problems 2 and 3 in the main scene, with all arms folded. The base positions are the same.
- The first two base settings of the Behavior Trees, 20 runs each, 15 s per query: 240 trials.
- Every path is checked in small steps, as during the task. The time contains this check.
- Both robots were measured at the same time in two separate Kautham servers. Other simulations ran beside them, so the times compare the robots with each other, not with the earlier tables.

Tiago Dual only drives here. The sorting tasks need arm poses that were found for Tiago.

## Results

Usable paths, median length and median time:

| Drive | Range | Tiago | Tiago Dual |
| --- | --- | ---: | ---: |
| Can pickup → glass pickup | 0.10 | 20/20, 0.52 m, 0.21 s | 20/20, 0.52 m, 0.22 s |
| Can pickup → glass pickup | 0.05 | 20/20, 0.48 m, 0.52 s | 20/20, 0.48 m, 0.58 s |
| Glass storage → can pickup | 0.10 | 20/20, 0.60 m, 0.65 s | 20/20, 0.56 m, 0.63 s |
| Glass storage → can pickup | 0.05 | 20/20, 0.56 m, 3.61 s | 20/20, 0.55 m, 4.26 s |
| Recycling → can pickup | 0.10 | 18/20, 2.34 m, 0.89 s | 13/20, 2.30 m, 0.98 s |
| Recycling → can pickup | 0.05 | 20/20, 2.18 m, 4.93 s | 20/20, 2.15 m, 5.71 s |

- **The settings work for both robots.** With Range 0.05 every path of both robots was usable.
- **The lengths are the same**, within 4 cm. The base decides the way, and it is the same base.
- **Tiago Dual needs up to 18% more time** with Range 0.05. Its second arm adds links to every collision check.
- **The long drive with Range 0.10 touched the counter more often**, in 7 of 20 paths against 2 of 20. This can be chance: with 20 runs each, such a difference appears in about one of eight comparisons of equal robots. In all nine cases the base or the torso touched, never an arm. The tree refuses such paths and tries Range 0.05.

## Reproduction

With a running Kautham server, and a new server for the second robot:

```bash
python3 scripts/compare_robots.py tiago --output tiago.csv
python3 scripts/compare_robots.py tiago_dual --output tiago_dual.csv
```

`python3 scripts/compare_robots.py --show` prints the saved results, `benchmarking/robot_comparison.csv`.

# RRT* for the drives — 2027-01-02

RRTConnect stops at the first path. RRT* goes on and shortens it until the time is over. This benchmark asks whether that pays for the drives.

## Method

- The five drives of Problems 2 and 3, each in the state of the scene in which the robot plans it, as in the sections above.
- Five settings, 20 runs each, taking turns: RRTConnect with Range 0.10, as in the Behavior Trees, and RRT* with Range 0.10 for 3 s and with Range 2 for 3, 10 and 30 s. In total 500 trials, three benchmark processes at a time. Other simulations ran on the same computer at low priority, so RRT* could find a little more in the same time on a free one.
- RRT* in Kautham minimizes the length of the path by default. This length counts metres and turning together.
- The turning is new in the table: the sum of all changes of the heading.

## Results

![Length of the drives with RRTConnect and RRT*](../benchmarking/star_drives_lengths.png)

![Usable paths with RRTConnect and RRT*](../benchmarking/star_drives_outcomes.png)

| Drive | RRTConnect 0.10 | RRT\* 0.10, 3 s | RRT\* 2, 3 s | RRT\* 2, 10 s | RRT\* 2, 30 s |
| --- | --- | --- | --- | --- | --- |
| With the glass | 20/20, 0.27 m, 90°, 0.05 s | 18/20, 0.42 m, 90°, 3 s | 20/20, 0.16 m, 90°, 3 s | 20/20, 0.16 m, 90°, 10 s | 20/20, 0.16 m, 90°, 30 s |
| With the can, long | 17/20, 2.26 m, 111°, 0.09 s | 20/20, 2.32 m, 111°, 3 s | 19/20, 2.15 m, 90°, 3 s | 19/20, 2.00 m, 90°, 10 s | 18/20, 1.91 m, 90°, 30 s |
| Empty, can to glass | 20/20, 0.52 m, 5°, 0.01 s | 20/20, 0.52 m, 17°, 3 s | 20/20, 0.45 m, 0°, 3 s | 20/20, 0.45 m, 0°, 10 s | 20/20, 0.45 m, 0°, 30 s |
| Empty, glass storage to can | 20/20, 0.58 m, 90°, 0.04 s | 19/20, 0.85 m, 97°, 3 s | 20/20, 0.54 m, 90°, 3 s | 20/20, 0.54 m, 90°, 10 s | 20/20, 0.54 m, 90°, 30 s |
| Empty, recycling to can, long | 15/20, 2.18 m, 110°, 0.08 s | 20/20, 2.69 m, 129°, 3 s | 20/20, 2.11 m, 90°, 3 s | 20/20, 2.01 m, 90°, 10 s | 20/20, 1.90 m, 90°, 30 s |

Usable runs, median length, median turning, median planning time.

**RRT* finds the shortest way.** On the three short drives it returns the straight line in every run with Range 2. On the two long drives around the corner of the counter it gets shorter with time: 1.9 m after 30 s, against 2.2 m with RRTConnect, and it turns only the 90 degrees that are needed.

**With the usual Range RRT* is useless.** Range is the largest step of the tree, but in RRT* it also limits which states are joined to shorten the path. In 3 s the tree gets about 1,500 states for the whole kitchen, so hardly any two are closer than 0.10. The log of OMPL shows it. OMPL counts metres and turning together as the cost of a path. With Range 0.10 no first path got more than 0.7% cheaper in its 3 s, in 90 runs on all five drives. With Range 2 and 30 s the two long drives got 31% cheaper, the median of 40 runs. On the short drives the first path of Range 2 was already the straight line. The paths with Range 0.10 are even longer than those of RRTConnect.

**A short path is a close one.** The shortest way leads along the corner of the counter. RRT* with Range 2 touched it in 4 of 120 long drives, RRTConnect with Range 0.10 in 8 of 40. The check after planning refuses all of them.

## Consequence for the Behavior Tree

**No setting was changed.** RRT* saves 0.3 m on a long drive and nothing that matters on a short one. At half a metre per second these are about 0.6 s of driving, for 30 s of planning instead of 0.1 s. It would pay if the same drive were planned once and then repeated many times, or if the robot drove much farther.

## Limits

- RRT* always uses its whole time, so its result depends on the computer. A faster one needs less time for the same path.
- Only Range 2 was measured with 20 runs. In short trials with 3 or 4 runs 1.5 and 3 were as good, 1 and 5 a little worse.
- Half a metre per second is our assumption. The simulation has no real speed.

## Reproduction

```bash
./scripts/run_glass_benchmark.sh --drives --star --runs 20
./scripts/run_glass_benchmark.sh --glass transport --star --runs 20
./scripts/run_glass_benchmark.sh --can transport --star --runs 20
```

`--drives --star --quick` needs about one minute. The figures and the table come from the archived trials:

```bash
python3 scripts/analyze_glass_benchmark.py benchmarking/raw/star_*_20270102_*.csv --folder benchmarking --name star_drives
```
