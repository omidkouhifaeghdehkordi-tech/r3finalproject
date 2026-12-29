# Controlled arm-planner comparison

> **Older plan, kept as a record.** Since 2026-12-29 the two benchmark files described below are named `kitchen_sorting_reference_arm_benchmarking.xml` and `kitchen_sorting_reference_arm_benchmarking_smoke.xml`. The name `kitchen_sorting_benchmarking.xml` now belongs to the benchmark reported in [BENCHMARK_RESULTS.md](BENCHMARK_RESULTS.md).

**Milestone 5B update:** The older reference-arm plan below records the preparation and one-run smoke tests from Milestone 5A. The current controlled task-aligned experiments use the can-1 west arm approach and the empty-hand pickup-to-recycling base route, each with RRT Range 0.10 and RRTConnect Range 0.10/0.05. See [BENCHMARK_RESULTS.md](BENCHMARK_RESULTS.md) for the current configuration, ten-run results, and limitations. Regenerate the comparison XML with `./scripts/run_all_benchmarks.sh --check`.

**Query:** reference-derived Tiago torso/arm motion in the custom two-object kitchen scene, `problem_01_reference_arm_approach.xml`. Its endpoints and a real RRTConnect path were checked in Kautham. It approaches the upstream raised endpoint near the former `cokecan_2` site; it is not yet a valid `cokecan_1` pickup query. A measured can pickup should replace it for the final rubric benchmark when available.

The two problem XMLs are identical in robot, obstacles, `tiago_torso_arm.cntr`, eight normalized start/goal values, 15 s planning budget, 0.1 Range and simplification settings. Only `<Name>` changes between `omplRRTConnect` and `omplRRT`. The installed Kautham console configured both successfully. The smoke XML uses one run per planner; `kitchen_sorting_benchmarking.xml` requests 10 independent runs each with a 15 s per-run cap and 8000 MB max-memory setting. PRM is supported by an upstream Tiago example but is deferred until a comparable parameter set is justified.

Run:

```bash
./scripts/run_problem1_geometry_checks.sh --smoke
./scripts/run_problem1_geometry_checks.sh --benchmark
```

The runner gives each run a unique log path under `benchmarking/raw/`. Kautham's OMPL log records `solved`, `status`, `time`, `solution length`, `simplified solution length`, and `collision checks`. Compute success fraction over all trials, report planning time/length for solved trials, and retain failures and raw logs. Report hardware, Kautham version and planner parameters. The final selection for BT motion nodes must be based on repeated results for the actual validated task motion.

**Real smoke test, 2026-11-20:** one RRTConnect trial solved exactly (`status=6`, time `7.77901` s, solution length `8.33915`, 31,147 collision checks). One RRT trial timed out (`status=5`, time `15.0154` s, 41,593 collision checks); its solution length field is not a successful path metric. These are individual stochastic runs, not a reliable performance ranking. Raw log: `benchmarking/raw/problem_01_reference_arm_smoke_2026-11-20.log`; console output is alongside it. The 10-run benchmark is configured but has not yet been executed.

The XML follows the [official Kautham benchmarking tutorial](https://sir.upc.edu/projects/kautham_tutorials/intermediate/benchmarking/benchmarking.html), which specifies same geometry/query/control across planner files and the `Benchmark` file's `maxTime`, `runCount`, `maxMem` and log parameters.

The runner's smoke mode was also exercised. Its first invocation exposed Kautham's relative benchmark filename rule: an absolute filename was prepended with the scenario path and could not be written; the planner execution ended, but that invocation is logged as a runner failure under `benchmarking/raw/`. The corrected runner writes a relative path. The second invocation completed and preserved a distinct raw log: RRTConnect exact (`status=6`, `8.37489` s, 35,317 collision checks); RRT timed out (`status=5`, `15.1094` s, 44,062 checks). Two one-run smoke samples remain too small for a planner ranking.
