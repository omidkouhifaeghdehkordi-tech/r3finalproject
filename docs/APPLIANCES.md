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
| `fridge.urdf`, `fridge_door.urdf` | A hollow fridge with a door. In Problem 8 it stays closed |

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

## Limits

- The force on the handle, the weight of the drawer and a catch are not simulated.
- The rack has no pins. The glass stands upright on a flat surface.
- The arm poses for the rack and the handle were found once with inverse kinematics. A dishwasher in another place needs new ones.
- In the plan, driving is the only cost. Opening and closing are free, although they take time.
