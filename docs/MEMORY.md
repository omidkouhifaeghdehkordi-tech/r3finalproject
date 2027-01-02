# Tiago remembers the kitchen

In Problem 7 Tiago finds out what the kitchen looks like, and corrects its plan up to four times. Afterwards it forgets everything. With `--memory` it writes down what it found, and the next time it plans with that from the start.

```bash
./scripts/run_bt_problem7.sh --visualize --delay 0.02 --playback fast --kitchen dirty --memory
```

Run this twice. Before the first visit Tiago says "I do not know this kitchen yet." Before the second one it says: "I was here before. I expect that the bottle stands in front of the drinking glass, the drinking glass is full, the place of the drinking glass is dirty and the place of the can is clean. So my plan is: first the bottle, then the drinking glass, then I clean the place of the drinking glass, then the can."

| The dirty kitchen | First visit | Second visit |
| --- | ---: | ---: |
| New plans | 3 | 0 |
| Driving | 13.44 m | 11.57 m |
| Steps | 27 | 26 |

## What it remembers

Every time Tiago looks at a thing, one line is added to `build/memory/kitchen.jsonl`: the time and the PDDL fact that it found.

```text
{"time": "2027-01-02T19:29:16Z", "fact": ["clean", "pickup_area"]}
{"time": "2027-01-02T19:29:25Z", "fact": ["contains_liquid", "glass_1"]}
{"time": "2027-01-02T19:29:25Z", "fact": ["blocks", "bottle_1", "glass_1"]}
{"time": "2027-01-02T19:29:40Z", "fact": ["dirty", "glass_pickup_area"]}
```

**It expects what it found most often**, and after a draw what it found last. So one unusual day does not change its mind, and a lasting change does after some visits.

```bash
python3 scripts/kitchen_memory.py            # what Tiago expects, and how often it found it
python3 scripts/kitchen_memory.py --forget   # start again with an empty memory
```

## How it plans with it

In the middle of a run, a surprise corrects the facts, adds a goal for a dirty place, and leads to a new plan. That part of the program did not change. With a memory it is used **before the first plan as well**: the facts that Tiago expects are treated like findings (`remembered_problem` in `scripts/kitchen_memory.py`). Then Fast Downward plans, and `build_tree.py` builds the tree.

**To expect is not to know.** The plan still has both looks at the places and the look into the glass. If something is different, Tiago says for example "I look into the drinking glass: it is empty, not as I remembered.", corrects the facts and plans again, as in Problem 7. The new finding goes into the memory too.

One thing is new in the PDDL. With a remembered dirty place, a plan could wipe first and look afterwards. So `domain_remembering.pddl` is `domain_finding_out.pddl` with one more condition: `wipe_place` needs `(place_seen ?at)`. Problem 7 without memory keeps its own domain.

## What the memory is worth

`scripts/compare_memory.py` plays all eight kitchens with every memory, right or wrong, with the real planner and without a robot (`benchmarking/memory.csv`):

| | New plans, mean | Driving, mean |
| --- | ---: | ---: |
| Without memory | 2.50 | 12.59 m |
| With the right memory | 0 | 11.18 m |
| With a wrong memory | 1.71 | 11.85 m |

- **The right memory never needs a new plan**, and no other memory leads to less driving.
- **Even a wrong memory saves driving in every kitchen**, because the bottle always stands in front of the glass, and that is remembered too. But it can lead to more new plans: a clean kitchen needs one without memory, and three if Tiago expects a full glass and two dirty places.

**Does it get better with time?** That needs a kitchen with habits. We assumed one in which the glass is full and its place is dirty on 80% of the days, and the place of the can on 20%. 5,000 such series of 20 visits were drawn, with the results from the table above:

![New plans at each visit, for three ways to remember](../benchmarking/memory_visits.png)

Most is learned in the first visit. To expect what was found most often is better than to expect what was found last: 0.6 and not 0.9 new plans at the 20th visit. It cannot become zero, because the kitchen is not the same every day.

## Why this counts as learning

The course names learning as one of the functions of a robot that deliberates. Tiago improves its own model of the world from experience, and its plans get better without a change in the program. It is a simple kind of learning: counting. Nothing is trained.

## Results

In the course environment, `--playback fast`:

| Visits | Result |
| --- | --- |
| Dirty kitchen with an empty memory | 3 of 3 BT SUCCESS, three new plans each |
| Dirty kitchen again, eleven visits | 11 of 11 BT SUCCESS, no new plan |
| Clean kitchen, but Tiago remembers a dirty one, two visits | 2 of 2 BT SUCCESS, two new plans each. After the first one Tiago still expects a dirty kitchen, because it found that more often |
| A different kitchen at every visit, nine visits | 9 of 9 BT SUCCESS, with up to four new plans. In four of them something also went wrong: the glass, the sponge or the bottle could not be picked up, or a box stood in the way |

If the sponge cannot be picked up, a remembered dirty place is given up in the same way as one that Tiago just found: "I did what I could. Please help me with the sponge and the dirty place of the drinking glass."

![A second visit in RViz: what Tiago expects, the place is dirty as it remembered, and wiping](evidence/behavior_trees/problem_07/rviz_memory.png)

## Limits

- It only remembers what Tiago can find out in Problem 7: the glass, the two places, and what is in the way. Places of objects are known.
- It counts, but it does not weigh: nine of ten times and six of ten times lead to the same plan.
- The habits of the kitchen in the figure are an assumption. The table does not depend on them.
- As in Problem 7, a file says what Tiago sees, because there is no camera.
