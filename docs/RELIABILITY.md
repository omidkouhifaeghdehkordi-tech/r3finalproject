# How often does it work?

One good run proves that a task can work. It does not say how often. So 210 complete runs of Problems 1 to 7 were started, each with trouble drawn at random, and each was compared with what should happen.

## Method

`scripts/run_reliability.sh` makes the cases and runs them, one after the other, with the same Behavior Trees and the same commands as always:

| Drawn at random | How |
| --- | --- |
| Problem | 1 to 7 in turn, 30 runs each |
| Missed grasps | Each object slips with a probability of 35%: once (50% of these), twice (30%) or three times (20%) |
| Box on the way | In 40% of the runs |
| Kitchen of Problem 7 | Glass full or empty, each of two places dirty or clean, 50% each |

Every case is made from a start number, 2027, and its own number. So each one can be repeated:

```bash
./scripts/run_reliability.sh --first 126 --runs 1
```

**When is a run right?** SUCCESS alone is not enough:

- If nothing slips three times, the run has to end with SUCCESS, and nothing may be left behind.
- If an object slips three times, Tiago cannot pick it up. In Problems 2, 5 and 7 it has to sort the rest, end with SUCCESS and ask for help with this object. The other trees cannot plan again. There the run has to end with FAILURE, and for this reason.
- SUCCESS with something forgotten, or FAILURE for another reason, counts as wrong.

The intervals are 95% intervals after Wilson. Three runs at a time, each with a Kautham server of its own, in the course environment without a laptop.

## Result

The frozen version, branch `frozen-2027-01-02`:

| Runs | Ended as they should | Share | 95% interval |
| --- | --- | --- | --- |
| All runs | 205 of 210 | 97.6% | 95 to 99% |
| Problem 1 | 30 of 30 | 100.0% | 89 to 100% |
| Problem 2 | 30 of 30 | 100.0% | 89 to 100% |
| Problem 3 | 30 of 30 | 100.0% | 89 to 100% |
| Problem 4 | 30 of 30 | 100.0% | 89 to 100% |
| Problem 5 | 30 of 30 | 100.0% | 89 to 100% |
| Problem 6 | 28 of 30 | 93.3% | 79 to 98% |
| Problem 7 | 27 of 30 | 90.0% | 74 to 97% |
| No trouble | 49 of 49 | 100.0% | 93 to 100% |
| Missed grasps, up to two for an object | 95 of 95 | 100.0% | 96 to 100% |
| An object that the hand always misses | 30 of 34 | 88.2% | 73 to 95% |
| A box on the way | 82 of 85 | 96.5% | 90 to 99% |
| At least one new plan | 57 of 60 | 95.0% | 86 to 98% |

![Share of the runs that ended as they should, with intervals](../benchmarking/reliability.png)

284 missed grasps, 85 boxes, 115 new plans and 51 refused motion plans. Median time 98 s, longest 361 s. Together 6.3 hours of robot time, three runs at a time.

**205 of 210 runs ended as they should, 97.6%.** Without trouble all 49 did, and with up to two misses for an object all 95. In 14 of the right runs the task ended with FAILURE, as it has to in a problem that cannot plan again.

## What went wrong, and what we changed

**A sponge that Tiago cannot pick up (4 runs).** Runs 27, 28, 133 and 160 are all the runs in which the sponge slipped three times, and all four were wrong for the same reason. The SubTree `TakeSpongeTask` had no `GiveUpObject`. So the tree did not say that it gave up, and in Problem 7 it did not make a new plan. None of our tests by hand had tried this.

Now the sponge is given up like an object. Tiago drops the goals that need it, sorts the rest, and says "I did what I could. Please help me with the sponge and the dirty place of the can." All four cases were repeated with the correction, and all four ended as they should: the two of Problem 7 with SUCCESS, and the two of Problem 6, which cannot plan again, with FAILURE for the planned reason.

**A box beside the sponge (1 run).** In run 126 the box appeared 65 cm from the station of the sponge, the smallest distance that the program allows. On the way back with the sponge the arm came too close to it. Three paths in a row touched the box, and the run ended with FAILURE. Tiago did not hit anything: a path that touches something is refused before the arm moves. The same case ran again five times and ended with SUCCESS each time, because the planner draws new random samples. So this is rare. We did not change anything for it: more tries would only make it a little rarer.

## Limits

- Kautham has no physics, so the misses are drawn and not caused. The test shows how the plan, the trees and the motion planner deal with trouble, not how good a real gripper is.
- The probabilities are much higher than in a real kitchen, on purpose.
- The Kautham server needs about 90 MB more memory after every run. After 30 runs it has more than 3 GB. Three runs were lost when the computer had no memory left. They do not count and were repeated. Since then the server is started again after 12 runs, see `--stop-after`.

## Reproduction

With the Kautham server running in another terminal, two runs of each problem, about 15 minutes:

```bash
./scripts/run_reliability.sh --runs 14
```

The same command goes on where it was stopped. To see the cases without running them, add `--list`. To read results again, which needs no server:

```bash
python3 scripts/reliability_test.py --summary benchmarking/reliability.csv
```
