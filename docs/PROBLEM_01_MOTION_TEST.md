# Problem 1 isolated motion tests

| Motion | XML | Real result | Meaning / limit |
| --- | --- | --- | --- |
| Reference-derived arm home → raised endpoint | `problem_01_reference_arm_approach.xml` | Kautham console `EXACT_SOLUTION`, exit 0 | Collision-checked arm path with static can; endpoint is upstream `cokecan_2` topgrasp tuple, not a `cokecan_1` grasp |
| Reference-derived mobile-base route | `problem_01_reference_base_route.xml` | Kautham console `EXACT_SOLUTION`, exit 0 | Empty-hand route between upstream base stations with arm home; no attached can |
| Original custom arm retract | `kitchen_sorting_kautham_problem.xml` | Previous user GUI GetPath/Start Move and console exact path | Reverse arm motion only |
| Can pickup, attachment, carry, placement | No validated query yet | Unverified | Requires grasp state, attached-object collision and final-pose checks |

Raw console outputs: `benchmarking/raw/problem_01_reference_arm_console_2026-11-20.txt` and `problem_01_reference_base_console_2026-11-20.txt`. They include resolved Kautham states and the `EXACT_SOLUTION` line. Console path success does not confirm an object's final pose.

Reproduce from the project root:

```bash
./scripts/run_problem1_geometry_checks.sh --check
./scripts/run_problem1_geometry_checks.sh --run arm
./scripts/run_problem1_geometry_checks.sh --run base
./scripts/run_problem1_geometry_checks.sh --gui arm
./scripts/run_problem1_geometry_checks.sh --gui base
```

`--run` calls `kautham-console -s` with the selected absolute XML and model root, and retains a uniquely named raw log under `benchmarking/raw/`. `--gui` prints the exact XML and manual File > Open, GetPath, Start Move steps. Launch the GUI with `QT_QPA_PLATFORM=xcb ./scripts/run_kitchen_sorting.sh` and use the printed file path. Inspect the arm endpoint relative to `cokecan_1`, then the base path relative to the kitchen counters. Capture screenshots manually in `docs/evidence/kautham/`. Automated window capture was black in the prior session; that is not evidence of path failure.

Next geometric tests: measure a can-1 grasp/pregrasp and approach direction; verify finger clearance, attach to `gripper_link`, retreat with can collision enabled; define pickup/recycling base-station tolerances; plan attached transport; check placement contact, detach and retreat. None is marked passed yet.
