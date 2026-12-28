# Milestone 6B execution evidence — 2026-11-25

## Final runtime verification on the sorting domain — 2026-12-19

Use a fresh `./scripts/run_kautham_ros_server.sh` launch for each visual run, then run `./scripts/run_bt_problem2.sh --visualize --delay 0.02 --playback smooth`. Close the previous RViz window before relaunching. For fast visual playback, replace `--playback smooth` with `--playback fast`. Omit `--visualize --delay 0.02` for headless runs. Both modes keep collision, attachment, sorting assignment, and final goal checks.

The sorting branch inherits the bounded glass placement schedule from `e47ab56` (RRTConnect Range 0.10/30 s, 0.05/60 s, and 0.10/90 s). It restores the verified robot state and checks the grasp after planning queries. Smoothing preflights interpolation and replays the original checked path if a candidate collides.

The installed Kautham `CloseProblem` handler closes the scene without stopping the RViz scene timer, whose callback reads obstacle data. This supports a lifecycle explanation for the visual shutdown crash. The available services provide no scene-visualization stop or query-only collision check. Stopping path animation resumes the scene timer, and starting path animation moves through the planner path. Keep restoring committed robot poses after queries and expect transient RViz previews. Use the fresh-server workaround for repeated visual demonstrations.

Both visual modes completed all nine actions and verified both detached, upright objects. Glass placement solved on the first query in each run. Kautham exited with code `-11` after closing both visual scenes, after the trees reported success. The server stayed up after the headless Problem 1 and invalid-assignment tests. See [final runtime results](VALIDATION_LOG.md#final-runtime-reliability--2026-12-19) for timings and the observed planner failures.

## Milestone 8D sorting-specific execution — 2026-12-19

Start `./scripts/run_kautham_ros_server.sh`. With it running, execute `./scripts/run_bt_problem1.sh --playback smooth` or `./scripts/run_bt_problem2.sh --playback smooth`. Add `--visualize --delay 0.02` for RViz playback. `./scripts/run_bt_problem1.sh --tree TestInvalidAssignment` should return BT FAILURE at `ClassifyForSorting` before pick.

Both updated main trees returned `BT RESULT: SUCCESS` and passed their sorting goals. Problem 2 executed all nine saved actions continuously, including a 99-state return from the actual can placement state. The independently checked final can and glass were detached and upright at `(1.470000267, -0.579999924, 0.909999669)` m and `(0.750000060, 1.199999571, 0.903999448)` m. Glass placement solved on the first Range 0.10/30 s query. Collision preflight rejected interpolation on the glass approach, attached placement and postrelease retreat. Each used its original checked path. See [validation and trace references](VALIDATION_LOG.md).

## Milestone 9A.2 runtime reliability — 2026-11-27

Start `./scripts/run_kautham_ros_server.sh`, then use `./scripts/run_bt_problem2.sh --playback fast` for minimal replay delay or `./scripts/run_bt_problem2.sh --visualize --delay 0.02 --playback smooth` for paced 20 Hz visual updates and collision-validated arm interpolation. Both modes check every replay state, rigid attachment, and final object goals. Smooth is the default. A colliding interpolation candidate uses the original valid planner path.

Glass `PlanPlace` now makes at most three pre-motion queries: RRTConnect Range 0.10/30 s, then 0.05/60 s, then a single BT retry at 0.10/90 s. Only an unsolved planner query triggers another attempt. Start and goal collision checks, state restoration, and rigid-grasp checks must pass before each attempt. Prior failures had collision-free endpoints but unsolved `Solve` calls, consistent with stochastic planning exhaustion. The 90 s recovery was not exercised in this milestone's successful runs; two successes do not establish a failure rate.

Targeted `./scripts/run_glass_transfer.sh --stage full --playback fast`, `./scripts/run_bt_problem1.sh --playback fast`, and two complete Problem 2 runs passed. The [fast BT trace](evidence/behavior_trees/milestone8c/KitchenSortingProblem2_20261127T170043Z_44067.bt.txt) and [smooth BT trace](evidence/behavior_trees/milestone8c/KitchenSortingProblem2_20261127T170240Z_44496.bt.txt) show seven actions in one scene each, including actual empty-hand returns of 79 and 99 states. Both final independent checks found detached can `(1.470000267,-0.579999924,0.909999669)` m and glass `(0.750000060,1.199999571,0.903999448)` m. The visual run rejected a colliding glass-placement interpolation candidate and safely replayed its original 248-state path.

The Kautham visual server still exited `-11` after `closeProblem`, after BT SUCCESS. The university ROS wrapper exposes no RViz stop service; its visualization timer still reads scene objects while `closeProblem` closes them. This is a plausible shutdown cause, not a confirmed stack-trace diagnosis. Restart `./scripts/run_kautham_ros_server.sh` before another visual run. `CheckCollision` also changes the displayed query pose and its service has no query-only option; the integration restores the last verified robot state after planning, but transient previews remain. No university source was modified.

## Milestone 9A.1 motion replay — 2026-11-27

The shared arm replay now subdivides any normalized joint step above `0.012`, preflights every candidate state with Kautham collision checking, restores the verified start configuration, and uses the original planner path if a candidate collides. Attached-object rigidity is checked after restoration and throughout actual replay. Arm and mobile-base replay use a paced visual update interval of at least `0.05 s`, matching the scene's 20 Hz RViz publication more closely than sleeping `0.02 s` after each group of ROS calls. This is discrete waypoint execution, not physical velocity or acceleration control. Kautham's `_Simplify Solution` parameter remains disabled for attached paths because earlier simplified paths collided; this milestone did not accept an unvalidated OMPL shortcut.

Targeted command: `./scripts/run_bt_problem1.sh --tree TestPick --visualize --delay 0.02`. Both the [baseline stage log](evidence/behavior_trees/milestone6b/TestPick_20261127T161829Z_38623.server.txt) and [paced/interpolated stage log](evidence/behavior_trees/milestone6b/TestPick_20261127T162136Z_39223.server.txt) returned BT `SUCCESS`. The baseline attached retreat used 125 states, with normalized joint-step median/max `0.018329/0.031493`, replay time `4.098 s`, and move-interval median/max `0.0321/0.0590 s`. The improved retreat's own planner path had 132 states and step median/max `0.017792/0.032453`; validated interpolation replayed 275 states at `0.008670/0.011879`, preserving the planner polyline's normalized step sum `2.480243`. Replay took `16.171 s`, with move-interval median/max `0.0588/0.0720 s`. These are separate stochastic plans, so the within-run planner/replay step comparison is the direct geometry comparison. The reduced maximum step and narrower interval spread cost additional execution time.

Full visual command: `./scripts/run_bt_problem2.sh --visualize --delay 0.02`. The [first BT trace](evidence/behavior_trees/milestone8c/KitchenSortingProblem2_20261127T162251Z_39715.bt.txt) returned `FAILURE` at glass `PlanPlace`: both 0.10/30 s and 0.05/60 s queries failed on each of the BT's two bounded pre-motion attempts. No glass placement was executed. A fresh [second BT trace](evidence/behavior_trees/milestone8c/KitchenSortingProblem2_20261127T163017Z_40759.bt.txt) returned `SUCCESS` for all seven actions; its [stage log](evidence/behavior_trees/milestone8c/KitchenSortingProblem2_20261127T163017Z_40759.server.txt) independently verified detached can `(1.470000267,-0.579999924,0.909999669)` m and glass `(0.750000060,1.199999571,0.903999448)` m. The can stayed at recycling through glass handling. The successful glass placement path grew from 244 to 547 collision-checked states; its maximum normalized joint step fell from `0.042890` to `0.011998` while the polyline step sum stayed `5.093002`. Attached local drift was at most `0.000001 m / 0.000001 rad`. Other interpolation candidates, including an attached-glass retreat, were rejected for collision and replayed through their original valid paths.

Baseline stutter is consistent with uneven planner waypoint spacing plus variable latency from per-state collision, move and pose ROS calls; the `0.02 s` post-call sleep produced `0.0321 s` median intervals in the targeted baseline, while RViz publishes at 20 Hz. This is an inference from timing and path measurements, not a frame-by-frame visual measurement. The longer paced execution, unsmoothed fallback segments, occasional Kautham query-state previews, and stochastic glass planning remain limitations.

## Milestone 8C continuous Problem 2 — 2026-11-27

Start `./scripts/run_kautham_ros_server.sh` in one terminal, then run `./scripts/run_bt_problem2.sh --visualize --delay 0.02` in another. The first real BehaviorTree.CPP run returned `BT RESULT: SUCCESS` after the saved seven actions: can Pick, loaded Move, Place, actual empty-hand Move back, glass Pick, loaded Move, Place. One `OpenProblem` served the full sequence; no object pose was seeded or set between transfers. The empty return replayed 73 collision-checked states from the actual post-can state, with the released can checked at every state.

The can ended at `(1.470000267,-0.579999924,0.909999669)` m and glass at `(0.750000060,1.199999571,0.903999448)` m. Both were detached, upright, and independently queried in `VerifyGoal`. The can remained stationary through glass navigation and placement. Glass placement solved on its first Range `0.10`, 30 s attempt, so Range `0.05`, 60 s fallback was not used. The [BT trace](evidence/behavior_trees/milestone8c/KitchenSortingProblem2_20261127T105845Z_32907.bt.txt) and [stage log](evidence/behavior_trees/milestone8c/KitchenSortingProblem2_20261127T105845Z_32907.server.txt) record all transitions, planner attempts, attachment checks and replay evidence paths. The post-`CloseProblem` Kautham process exited with code `-11` after BT success, as in prior runs.

A second `./scripts/run_bt_problem2.sh --visualize --delay 0.02` also returned `BT RESULT: SUCCESS`. It replayed 91 actual empty-return states. Its first glass placement query failed at Range `0.10`/30 s; after restoring the committed arm state, Range `0.05`/60 s solved, and 476 attached placement states were replayed. The final independent can and glass queries returned the same poses and detached states. See the [second BT trace](evidence/behavior_trees/milestone8c/KitchenSortingProblem2_20261127T110307Z_33683.bt.txt) and [stage log](evidence/behavior_trees/milestone8c/KitchenSortingProblem2_20261127T110307Z_33683.server.txt). Kautham again exited with code `-11` after `CloseProblem` and BT success.

`./scripts/run_bt_problem1.sh` returned `SUCCESS` with `VerifyGoal: PASS` in the same code revision; its trace is under `evidence/behavior_trees/milestone1/` because the wrapper briefly used that log directory before correction. `python3 -m unittest discover -s tests -p 'test_*.py'` passed 9/9 tests. The earlier manual-test CSVs were left untouched.

**Historical Milestone 8B regression:** A full Problem 1 BT run on the relocated orange/blue tray scene returned `BT RESULT: SUCCESS` and `VerifyGoal: PASS`; see the 2026-11-26 entry in [validation log](VALIDATION_LOG.md). The original coordinates and traces below describe earlier geometry and are retained as historical evidence. The standalone glass ROS transfer preceded the 8C BT integration.

**Result:** the main BehaviorTree.CPP tree returned `SUCCESS` after executing the saved PDDL Problem 1 action sequence through Kautham ROS. The final can pose was `(1.170000315,-0.399999976,0.909999669)` m, within 1 mm of the configured recycling target. It was detached, upright (tilt below displayed precision), and remained at that pose during the arm retreat. The robot ended collision-free at the recycling station. This is a geometric Kautham simulation result; tabletop support under gravity, grip force and GUI screenshots remain unverified.

## Recorded tests

| Test | Actual result and evidence |
| --- | --- |
| Attachment-only diagnostic | `./scripts/run_can_transfer.sh --diagnose` PASS; 501 actual arm-retreat states, maximum 0.00000077 m / 0.00000138 rad local can/gripper error; `evidence/kautham/milestone6b/attachment_diagnostic.txt` and CSV. |
| Strict standalone complete transfer | PASS with real arm, loaded base, placement and postrelease paths, final can position and upright orientation checked; `evidence/kautham/milestone6b/full_final_strict.txt`. A previous simplified PLACE path failed collision at state 9/26; `full_all_paths.txt` is retained. |
| Pick SubTree | `./scripts/run_bt_problem1.sh --tree TestPick` returned `BT RESULT: SUCCESS`; trace `evidence/behavior_trees/milestone6b/TestPick_20261125T092316Z_16310.bt.txt`. |
| Move SubTree | `--tree TestMove` returned `BT RESULT: SUCCESS`; trace `TestMove_20261125T092452Z_16727.bt.txt`. It includes the required verified Pick prerequisite. |
| Place SubTree | `--tree TestPlace` returned `BT RESULT: SUCCESS`; trace `TestPlace_20261125T092726Z_17216.bt.txt`. It includes Pick and Move prerequisites. The earlier failed trace found that full quaternion yaw changed by 90°; the final check constrains can tilt, since the can's azimuth is irrelevant to an upright sorting goal. |
| Main BT | `./scripts/run_bt_problem1.sh` returned `BT RESULT: SUCCESS`; final trace `KitchenSortingProblem1_20261125T093746Z_19087.bt.txt` and matching `.server.txt`. It checked 4 lift, 144 pickup retreat, 77 loaded base, 669 placement approach and 1130 postrelease retreat states. Maximum attached local error across those CSVs was 0.000000891 m / 0.000001101 rad. |
| Recovery | `./scripts/run_bt_problem1.sh --inject-place-plan-failure-once` returned `BT RESULT: SUCCESS`; `KitchenSortingProblem1_20261125T093512Z_18704.bt.txt` shows PlanPlace FAILURE, the built-in retry, a real successful second plan, and final goal SUCCESS. The first failure was injected before motion; it does not claim an actual planner failure. |
| Rejected loaded path | One main BT run correctly returned `FAILURE` when a simplified loaded path collided at state 38/54; raw `KitchenSortingProblem1_20261125T093154Z_17966.*`. The subsequent implementation disables simplification and preflights all returned loaded states before movement, with at most three planning attempts. |

The final main BT server log records `Range=0.1` for loaded MOVE and PLACE, `_Simplify Solution=0` for attached paths, and `_Max Planning Time=30` for PLACE. The selected Range is supported by the earlier arm and empty-hand base benchmark, not by a new loaded-object benchmark.

## Reproduce

From the project root on the verified ROS 2 Jazzy/Kautham host:

```bash
# Terminal 1
./scripts/run_kautham_ros_server.sh

# Terminal 2
./scripts/check_bt_runtime.sh
./scripts/run_can_transfer.sh --diagnose
./scripts/run_bt_problem1.sh --tree TestPick
./scripts/run_bt_problem1.sh --tree TestMove
./scripts/run_bt_problem1.sh --tree TestPlace
./scripts/run_bt_problem1.sh
# Optional controlled recovery experiment:
./scripts/run_bt_problem1.sh --inject-place-plan-failure-once
```

Each BT run opens a fresh Kautham problem and writes unique transition and ROS stage logs under `docs/evidence/behavior_trees/milestone6b/`; actual waypoint CSVs go under `docs/evidence/kautham/milestone6b/`. `scripts/test_bt_subtrees.sh` runs the three test trees in sequence. The wrapper builds the small C++ BT executor under ignored `build/bt_runtime/`, validates the saved PDDL plan, checks required ROS services, and closes the scene on completion.

For manual RViz inspection on a graphical desktop, start the server in Terminal 1 and run `./scripts/run_bt_problem1.sh --visualize --delay 0.1` in Terminal 2. This requests the course Kautham RViz service with `scenarios/kitchen_sorting/rviz/kautham_tiago_kitchen.rviz` (fixed frame `kthm_world`) and slows actual waypoint replay. It has **not** been GUI verified in this milestone; capture real grasp, loaded-route, placement and final-state screenshots before using visual evidence in the report. Do not infer physical grip or stable tabletop support from the ROS pose alone.

## Later RViz follow-up — 2026-11-25

Two additional complete run traces returned `BT RESULT: SUCCESS`: `KitchenSortingProblem1_20261125T095439Z_21374.bt.txt` and `KitchenSortingProblem1_20261125T095553Z_21678.bt.txt`, each with a matching Kautham stage log and waypoint CSVs. The second stage log explicitly says `RViz scene loaded through Kautham service`; the user also reported seeing Tiago pick, carry and place the can. The updated RViz configuration is stored under `scenarios/kitchen_sorting/rviz/`. This is a reported visual observation backed by real BT and service logs; no screenshots or screen recording have been archived.

An attempted third visual run, `KitchenSortingProblem1_20261125T100931Z_22566.*`, was interrupted during placement after Pick, loaded Move and PlanPlace passed. Its stage log reports an invalid ROS context during waypoint replay and a shutdown traceback; it has **no final BT result**. Keep this log as a diagnostic, not as evidence of a completed transfer. The two earlier complete runs and the 2026-11-26 regression above establish the successful path independently.
