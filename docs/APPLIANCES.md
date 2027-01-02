# The dishwasher and the fridge: Problems 8 and 9

| | Problem 8 | Problem 9 |
| --- | --- | --- |
| Task | A used glass goes into the dishwasher | The same, and then a cold drink for the guest |
| Opens and closes | The dishwasher, a drawer | The dishwasher and the fridge, a door |
| Plan | 15 steps | 24 steps |
| Start | `run_bt_problem8.sh` | `run_bt_problem9.sh` |

Problem 8 comes first. [The fridge](#the-fridge-problem-9) explains what Problem 9 adds.

# The dishwasher: Problem 8

Somebody used the glass, and it is still half full. Now it does not belong on the blue tray but in the dishwasher. Tiago opens the dishwasher, empties the glass over the sink, puts it into the rack, closes the dishwasher and recycles the can.

```bash
./scripts/run_bt_problem8.sh --visualize --delay 0.02 --playback fast
```

This page has the details. The [report](REPORT.md) has the short version.

![Tiago opens the dishwasher, loads the glass and closes it](evidence/behavior_trees/problem_08/rviz_dishwasher.png)

## The scene

The scene is a third kitchen of its own, `scenarios/kitchen_sorting/kitchen_sorting_serving_kautham_problem.xml`. Problems 1 to 7 do not use it.

In the course model the whole kitchen is one mesh, so nothing in it can move. `scripts/make_kitchen_without_doors.py` makes our own copy of this mesh and leaves out the triangles of the dishwasher front and of the fridge. Nothing else is changed. The parts come back as models of their own, built from simple boxes:

| Model in `models/obstacles/kitchen_stuff/appliances/` | What it is |
| --- | --- |
| `dishwasher_drawer.urdf` | Front with a handle, a rack and low sides, as one drawer. It slides out by 28 cm |
| `fridge.urdf`, `fridge_door.urdf` | A hollow fridge with a shelf and a door. In Problem 8 it stays closed |

Tiago has three new stations:

| Station | Place | For |
| --- | --- | --- |
| `used_glass_area` | In front of the glass, which stands 20 cm nearer to the edge than in Problem 2 | Picking the glass |
| `dishwasher_front` | In front of the dishwasher, facing it | Opening and closing |
| `dishwasher_rack` | To the left of the open drawer, turned by 15 degrees | Emptying the glass over the right basin, and putting it into the rack |

The last one saves a step. From one place the arm reaches the basin and the rack.

## The plan

`domain_dishwasher.pddl` is `domain.pddl` with a new type and three new actions:

| New | Meaning |
| --- | --- |
| Type `appliance` | Something that can be open or closed |
| `(open ?a)`, `(closed ?a)` | Exactly one of them is true |
| `(handle_at ?a ?l)` | From this place the hand reaches the handle |
| `(inside ?l ?a)` | This place can only be used while the appliance is open |
| `open_appliance`, `close_appliance` | Need an empty hand |
| `load_dishwasher` | Needs an empty glass and an open dishwasher |

Fast Downward finds 15 steps with 4.02 m of driving:

```text
(return_empty tiago pickup_area dishwasher_front)
(open_appliance tiago dishwasher dishwasher_front)
(return_empty tiago dishwasher_front used_glass_area)
(classify_for_sorting tiago glass_1 used_glass_area dishwasher_rack)
(pick_for_sorting tiago glass_1 used_glass_area dishwasher_rack)
(transport_object tiago glass_1 used_glass_area dishwasher_rack)
(empty_glass tiago glass_1 dishwasher_rack)
(load_dishwasher tiago glass_1 dishwasher_rack dishwasher)
(return_empty tiago dishwasher_rack dishwasher_front)
(close_appliance tiago dishwasher dishwasher_front)
(return_empty tiago dishwasher_front pickup_area)
(classify_for_sorting tiago cokecan_1 pickup_area recycling_area)
(pick_for_sorting tiago cokecan_1 pickup_area recycling_area)
(transport_object tiago cokecan_1 pickup_area recycling_area)
(recycle_can tiago cokecan_1 recycling_area)
```

**Nobody tells the planner to open the dishwasher first.** It follows from two conditions: loading needs an open dishwasher, and opening needs an empty hand. With the glass in the hand it would be too late. The can comes last, because this is the shortest drive.

The driving distances are medians of up to 10 paths for each of the 20 drives, measured with the dishwasher open (`benchmarking/drive_lengths_dishwasher.csv`). 194 of 200 paths were usable.

## Opening with the hand

This is a new kind of motion. A planner such as RRTConnect tries random arm poses. When the hand holds a handle, nearly every random pose lets go of it. So the way of the handle is not searched, it is calculated:

1. **To the handle.** RRTConnect, from arm home to 12 cm in front of the handle, and then straight ahead. The fingers close.
2. **With the handle.** The handle goes 28 cm along a line, in steps of 5 mm. For each step inverse kinematics finds the arm pose, starting from the pose before. The hand may turn a little around the bar. Kautham checks every state for collisions, with the drawer where it is at that moment.
3. **Away from it.** The fingers open, the hand goes 12 cm straight back, and RRTConnect plans the way home.

If a state touches something, the tree tries steps of 2 mm, which lead to slightly other arm poses.

**Who moves the drawer?** Kautham knows no joints between obstacles. So the program moves the drawer together with the hand (`SetObstaclePos`), as [practical P2](https://teaching.ioc.upc.edu/muar/robotics-iii/) does with its obstacles. In every state it measures how far the handle is from the middle of the fingers, and stops above 3 mm. A glass in the rack moves with the drawer.

## The trees

![Open an appliance](evidence/behavior_trees/trees/OpenApplianceTask.png)

`OpenApplianceTask` and `CloseApplianceTask` are for any appliance: its name is a port. Both use `TakeHandle`, which repeats a grasp that missed up to three times, like `GraspWithRetries`, and `MoveWithHandle`, with the three parts from above. `LoadDishwasherTask` is `StoreGlassTask` with one more condition: the dishwasher is open.

![Take the handle, up to three tries](evidence/behavior_trees/trees/TakeHandle.png)

**If the handle cannot be grasped,** `--slips dishwasher=3`, Tiago leaves the dishwasher as it is. Without it there is no place for the glass, so Tiago drops both goals, recycles the can and asks for help.

## The ontology

The glass is the same as in Problem 2. What is different is one fact: there is something in it. The rest follows:

```text
UsedGlass           ≡ DrinkingGlass and ContainsLiquid          ⊑ UsedItem
DishwasherCandidate ≡ ReusableItem and UsedItem and IntactItem and (made_of some DishwasherSafeMaterial)
GlassStorageCandidate ≡ ReusableItem and UnusedItem and IntactItem and (made_of some GlassMaterial)
DishwasherCandidate(?o), DishwasherLocation(?l) -> valid_destination(?o, ?l)
```

| | Single-use | Reusable |
| --- | --- | --- |
| **Used** | Recycling tray | Dishwasher |
| **Unused** | | Blue tray |

Tiago says: "The drinking glass belongs in the dishwasher rack, because it is a reusable item, it is a used item, it is an intact item, and it is made of ordinary glass, which is a dishwasher safe material."

Two more things are inferred: in the rack the glass is *in the dishwasher*, by a property chain over `inside`, and an appliance that is open and closed is a contradiction. The same glass, stated as unused, gets the blue tray. `scripts/validate_ontology.py --reason --negative-test` checks all of this.

The files of Problems 1 to 7 do not have these classes. There a glass goes to the blue tray after it was emptied.

## Results

In the course environment, `--playback fast` ([log of one run in RViz](evidence/behavior_trees/problem_08/KitchenSortingProblem8_20270102T172403Z_16396.server.txt)):

| Test | Result |
| --- | --- |
| Problem 8 | SUCCESS in 10 of 10 runs, 75 to 110 s with other tests running at the same time |
| `--slips dishwasher=3` | SUCCESS: gives up the dishwasher, recycles the can, asks for help |
| `--slips dishwasher=1,glass=1` | SUCCESS at the second try of each |
| `--slips glass=3` | SUCCESS: leaves the glass, closes the dishwasher, recycles the can, asks for help |
| `--slips can=3` | SUCCESS: loads the glass, asks for help with the can |
| `--box` | SUCCESS: drives round the box |

# The fridge: Problem 9

The same kitchen, and a full can of drink in the fridge. Tiago does everything from Problem 8, and serves the drink on the island. At the end the dishwasher and the fridge have to be closed.

```bash
./scripts/run_bt_problem9.sh --visualize --delay 0.02 --playback fast
```

![Tiago opens the fridge, takes the drink out, serves it and closes the fridge](evidence/behavior_trees/problem_09/rviz_cold_drink.png)

## The plan with the drink

`domain_serving.pddl` is `domain_dishwasher.pddl` with two more actions:

| New | Meaning |
| --- | --- |
| `take_out_drink` | Like picking, but the place is in an appliance, which has to be open |
| `serve_drink` | Puts the drink in front of the guest |
| `(counter_place ?l)` | `pick_for_sorting` works only here. Otherwise the planner could take the drink through the closed door |
| `(serving_candidate ?o)`, `(serving_station ?l)` | What may be served, and where |

Fast Downward finds 24 steps with 7.54 m of driving. The first 15 are the plan of Problem 8. Then:

```text
(return_empty tiago recycling_area fridge_front)
(open_appliance tiago fridge fridge_front)
(return_empty tiago fridge_front fridge_shelf)
(classify_for_sorting tiago drink_1 fridge_shelf serving_area)
(take_out_drink tiago drink_1 fridge_shelf serving_area fridge)
(transport_object tiago drink_1 fridge_shelf serving_area)
(serve_drink tiago drink_1 serving_area)
(return_empty tiago serving_area fridge_front)
(close_appliance tiago fridge fridge_front)
```

**The planner chooses the order here too.** The drink comes last, because this is the shortest drive, not because it is written down. Only one thing is fixed: Tiago cannot open the fridge with the drink, the glass or the can in its hand.

The distances come from 360 more paths with the dishwasher and the fridge open (`benchmarking/drive_lengths_drink.csv`). 359 of them were usable.

## A door instead of a drawer

The program is the same. An appliance is described by a few numbers:

| | Dishwasher | Fridge |
| --- | --- | --- |
| Moves | Along a line, 28 cm | Around the hinge, 80 degrees |
| Way of the handle | 28 cm | 82 cm |
| Bar of the handle | Horizontal | Vertical |
| The hand may turn | Around the bar | Around the bar. On the arc it has to, because the door turns |

Two things were harder than with the drawer:

- **The arm chose different ways.** With steps of 5 mm and of 2 mm inverse kinematics ended in different arm poses at the open door, and some of them left no room to let go. Now steps of 2 cm decide the way, and the finer ones lie between them. Closing is the same way backwards.
- **Little room behind the open door.** There the hand cannot go back 12 cm in a straight line. It goes back as far as it is free, at least 5 cm, and then past two known arm poses home.

**Taking the drink.** The hand that takes the empty can comes steeply from above, which does not fit between the shelves. So the drink is taken from the side, with the fingers 26 degrees downwards. It goes up by 5 mm and straight out. In the normal pose for driving it would touch Tiago, so it is carried upright in front of the robot.

## What the ontology knows about the drink

Two cans stand in this kitchen, and they belong in different places:

| | Empty can | Drink |
| --- | --- | --- |
| Stated | A can of aluminium, used, on the island | A drink in a can of aluminium, unused, on the shelf of the fridge |
| Inferred | `RecyclingCandidate` | `ColdDrink`, because its place is inside a fridge, and `ServingCandidate` |
| Destination | Recycling tray | The guest |

```text
ColdDrink        ≡ Drink and (object_at some (inside some Fridge))
ServingCandidate ≡ ColdDrink and UnusedItem
```

Tiago says: "The drink belongs in the serving area, because it is a cold drink, and it is an unused item." A drink that stands on the counter is not served, and one that was opened goes to recycling. Both are checked with the reasoner.

With Problem 9 the table of the dishwasher is complete: used and single-use goes to recycling, used and reusable into the dishwasher, unused and reusable to the blue tray, and unused, single-use and cold to the guest.

## Results with the drink

In the course environment, `--playback fast`, with other tests running at the same time:

| Test | Result |
| --- | --- |
| Problem 9 | SUCCESS in 10 of 10 runs, 146 to 282 s ([log of a run](evidence/behavior_trees/problem_09/KitchenSortingProblem9_20270102T180508Z_11183.server.txt)) |
| `--slips drink=3` | SUCCESS in 212 and 106 s: gives up the drink, closes the fridge, asks for help with the drink |
| `--slips fridge=3` | SUCCESS in 116 s: gives up the fridge and the drink, asks for help with both. The dishwasher and the can were done before |
| `--slips fridge=1,drink=1` | SUCCESS in 187 s, each at the second try |
| `--box` | SUCCESS in 172 s |

In the 13 runs without the box the hand moved a handle 50 times, always with the first setting, steps of 5 mm. Measured in every state, the handle stayed in the middle of the fingers (0.0 mm).

## Limits

- The force on the handle, the weight of the drawer and a catch are not simulated.
- The rack has no pins. The glass stands upright on a flat surface.
- The fridge does not get warmer while it is open, and the plan does not know how long it is open. The drink is cold because of where it stands.
- The door opens by 80 degrees. Further the arm does not reach without touching something.
- The arm poses for the rack, the handles and the drink were found once with inverse kinematics. An appliance in another place needs new ones.
- In the plan, driving is the only cost. Opening and closing are free, although they take time.
