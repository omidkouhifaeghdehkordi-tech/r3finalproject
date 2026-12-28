# PDDL task design and experiments

The sorting domain uses STRIPS, typing and equality. `robot_at`, `object_at`, `holding` and `hand_empty` represent robot and gripper state. Directed `connected` edges represent station routes. Static `valid_destination` permissions come from known object and destination roles, represented by `recycling_candidate`, `glass_storage_candidate`, `recycling_station` and `glass_storage_station`.

| Action | Sorting constraint and effect |
| --- | --- |
| `classify_for_sorting` | With an empty gripper and the object present, consume `awaiting_classification` and record one permitted `assigned_destination`. |
| `pick_for_sorting` | Require the assignment, an empty gripper and co-location. Transfer the object from its source to the gripper. |
| `transport_object` | Require the held object and its matching destination assignment. Follow a directed link to that destination. |
| `return_empty` | Require an empty gripper and a directed station link. |
| `recycle_can` | Require a recycling candidate, recycling station, matching assignment and held object. Release the object, consume the assignment and establish `sorted_at`. |
| `empty_glass` | Require the held glass to contain liquid and the robot to stand at a sink. Replace `contains_liquid` with `is_empty`. |
| `store_glass` | Require `is_empty` and a glass storage candidate and station with the same assignment and holding checks. Consume the assignment and establish `sorted_at` on release. The BT verifies upright placement. |

`contains_liquid` and `is_empty` are complementary. The domain keeps to `:strips`, so it uses a positive predicate for each state instead of a negative precondition. Every glass has exactly one of them and cans have neither, which the replay validator checks. As a result `empty_glass` appears in a plan only when the problem says the glass holds liquid: Problem 2 needs it, and the same problem with a clean glass is solved in nine actions without it (`tests/test_pddl_plan.py`). `glass_storage` is also the `sink_station`, because Tiago reaches both the right basin and the blue tray from that stop.

The pending fact can be consumed once. Completion deletes the active assignment and leaves a distinct sorting goal fact. An object already sorted has no pending token. The replay validator also rejects contradictory pending, assigned or completed states, wrong destination roles, held objects without assignments and completion at the wrong location.

Problem 2 separates the can and glass pickup stations. Its directed network mirrors the executed route from can pickup through recycling and glass pickup to storage. Problem 3 leaves the already stored glass sorted in its initial state and requires Tiago to finish back at can pickup.

## Generated plans

Fast Downward 26.6 (release commit `7ea2755`) solved all three with `astar(lmcut())`. Unit costs equal action counts. The saved plans passed independent symbolic replay and goal checks.

| Problem | Saved action sequence | Cost |
| --- | --- | ---: |
| 1 | Classify can → pick can → transport can → recycle can | 4 |
| 2 | Problem 1 sequence → return empty to glass pickup → classify glass → pick glass → transport glass → empty glass → store glass | 10 |
| 3 | Return empty to can pickup → Problem 1 sequence → return empty to can pickup | 6 |

Problem 3 is validated symbolically. See [BT mapping](PDDL_TO_BT_MAPPING.md) for the geometric execution contract for Problems 1 and 2.

## Reproduction and independent replay

Fast Downward is not included in this repository. On an Ubuntu host with `cmake`, `g++`, `make`, and Python 3, clone and build the [official release](https://github.com/aibasel/downward/blob/main/BUILD.md) in a separate directory:

```bash
git clone --depth 1 --branch release-26.6.0 https://github.com/aibasel/downward.git /tmp/robotics3_fast_downward
cd /tmp/robotics3_fast_downward
./build.py -j 4
./fast-downward.py --version
```

From the final-work project root, set `FD_DIR` to that build and run each problem. The driver writes the plan files specified by `--plan-file`:

```bash
FD_DIR=/tmp/robotics3_fast_downward
PDDL=scenarios/kitchen_sorting/pddl
for name in 01_single_can 02_mixed_sorting 03_alternative_start; do
  number=${name%%_*}
  "$FD_DIR/fast-downward.py" --plan-file "$PDDL/solutions/problem_${number}_plan.txt" \
    "$PDDL/domain.pddl" "$PDDL/problem_${name}.pddl" --search 'astar(lmcut())'
  python3 scripts/validate_pddl_plan.py "$PDDL/domain.pddl" \
    "$PDDL/problem_${name}.pddl" "$PDDL/solutions/problem_${number}_plan.txt"
done
```

The standard-library replay script parses the supported PDDL subset from the domain and problem files, checks action argument types and every precondition, applies simultaneous add/delete effects, checks one robot location, one object location-or-holder and one-object gripper capacity, and exactly one sorting status per object after each step, then checks the declared goal. It rejects unsupported syntax. This is an independent project-specific action-state simulator, not VAL or a geometric validator. Fast Downward's translator provided the primary PDDL syntax/type/grounding check. Exact local commands and outcomes are in `VALIDATION_LOG.md`.
