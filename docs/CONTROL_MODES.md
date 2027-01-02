# Which joints move in which action

Kautham plans only the joints that a control file (`.cntr`) leaves free. All other joints stay at the values written in that file. This choice is called the control mode. The page lists the control mode of every action, the reasons for it, and what it does to motion planning.

## The joints of Tiago

| Part | Joints | Used in planning |
| --- | --- | --- |
| Base | 3: position x and y on the floor, and rotation | In every drive |
| Torso | 1: lifts 0 to 0.35 m | In every arm motion except the pour |
| Arm | 7 | In every arm motion; the pour uses only the last three |
| Gripper | 2 fingers, moved together by one control | Only in motions that start and end with the glass held, and in the 5 mm lift |
| Head | 2 | Never |
| Wheels | 2 | Never. Kautham moves the base as a whole |

## Control mode of each action

`classify_for_sorting` moves nothing. The files are in `scenarios/kitchen_sorting/controls/`.

| Action in the plan | Motion | Free joints | Fixed joints that matter | Control file |
| --- | --- | --- | --- | --- |
| `return_empty` | Drive | Base (3) | Arm folded at home, fingers open | `tiago_only_mobile` |
| `pick_for_sorting` | Approach | Torso and arm (8) | Base at the station, fingers open | `tiago_torso_arm_open_gripper_*` |
| | Lift by 5 mm | Torso, arm, fingers (9) | Base | `tiago_torso_arm_gripper_*` |
| | Retreat with the can | Torso and arm (8) | Base, fingers open | `tiago_torso_arm_open_gripper_can1_west_source` |
| | Retreat with the glass | Torso, arm, fingers (9) | Base | `tiago_torso_arm_gripper_glass_pickup` |
| `transport_object` | Drive with the can | Base (3) | Arm folded at home | `tiago_only_mobile` |
| | Drive with the glass | Base (3) | Arm in a pose that holds the glass upright | `tiago_only_mobile_glass_upright` |
| `empty_glass` | Pour | Last three arm joints (3) | Base, torso, the first four arm joints, fingers | `tiago_wrist_glass_sink` |
| `recycle_can` | Place, and retreat | Torso and arm (8) | Base, fingers open | `tiago_torso_arm_open_gripper_recycling` |
| `pick_blocking_object` | Approach, lift and retreat with the bottle | As for the glass | Base at the bottle, fingers open | `tiago_torso_arm_open_gripper_bottle_pickup`, `tiago_torso_arm_gripper_bottle_pickup` |
| `recycle_item` | Place, and retreat | As `recycle_can` | Base, fingers open | `tiago_torso_arm_open_gripper_recycling` |
| `take_sponge`, `put_back_sponge` | Approach, retreat, place and leave | As for the can | Base at the sponge, fingers open | `tiago_torso_arm_open_gripper_sponge`, `tiago_torso_arm_gripper_sponge` |
| `carry_sponge` | Drive | Base (3) | Arm folded at home | `tiago_only_mobile` |
| `wipe_place` | Down to the counter, strokes, and back | Torso and arm (8) | Base at the place, fingers open | The files of the can or the glass at this place |
| `store_glass` | Place | Torso, arm, fingers (9) | Base | `tiago_torso_arm_gripper_glass_storage` |
| | Retreat | Torso and arm (8) | Base, fingers open | `tiago_torso_arm_open_gripper_glass_storage` |

The can is held with open fingers, as in the Tiago example of the course, so its motions never need the ninth joint.

Problem 8 adds three control modes for the dishwasher: torso, arm and fingers from `dishwasher_front` and from `dishwasher_rack`, and the three wrist joints for the pour over the right basin. Problem 9 adds the same for `fridge_front` and `fridge_shelf`, and a mode for the drives in which the arm holds the drink upright in front of the robot. While the hand moves the handle, all eight joints of torso and arm follow it together, and the fingers stay closed.

## Why these joints

**The base and the arm are never planned together.** Together they would be 11 joints. Each station is a place from which the arm reaches its object, so a task splits into a drive with 3 joints and an arm motion with 8. The price is that the stations are fixed: an object in another place needs a new station and new arm poses.

**The arm is folded while Tiago drives.** The robot is then narrow, and the arm adds no joints to the drive.

**The control file keeps the glass upright, not the planner.** The base joints cannot tilt the glass, so no drive can spill, whatever path the planner returns. With the arm at home the glass would be tilted by 44°.

**The torso moves with the arm.** At home it is 7 cm up. The can is grasped with the torso at 31 cm and the glass at 28 cm, because the counter is high. The torso gives the arm this height with a single joint.

**The fingers stay open near an object.** They have only one useful position there. A planner that may move them mostly tries fingers that touch the object.

**The pour uses only the wrist.** From the pose in which the glass is carried, the last three arm joints can tip it over the basin. The rest of the arm has no reason to move, and every joint that may move can carry the rim away from the basin.

## Effect on planning

The numbers are from the [benchmarks](BENCHMARK_RESULTS.md), with 20 runs per setting. A path is usable if it touches nothing and spills nothing.

| Motion and planner | Control mode of the project | Alternative |
| --- | --- | --- |
| Pour, RRTConnect 0.02 (used) | Wrist, 3 joints: 20/20 | All 9 joints: 11/20 |
| Pour, RRTConnect 0.10, 0.05 and 0.02 together | Wrist: 53/60 | All 9 joints: 25/60 |
| Pour, PRM | Wrist: 20/20 | All 9 joints: 20/20 |
| Approach the glass, RRTConnect 0.10. Measured on 29 December, before the pose in front of the glass was added | Fingers fixed, poses on the way: 11/20 | Fingers fixed, one search: 1/20. Fingers planned, one search: 2/20 |
| Seven motions near the objects, RRTConnect 0.10 | Fixed poses as used now: 127/140 | One search, fingers planned: 37/140 |
| The same, RRTConnect 0.05 (used) | Fixed poses as used now: 138/140 | Not measured |

What this shows:

- **Joints that are not needed do harm.** With all nine joints the pour starts and ends in the same poses as with the wrist, but the planner also swings the arm. Of 60 paths, 19 would have spilled beside the basin and 14 touched something.
- **An easy problem hides it.** PRM first tries the straight line between start and goal. For the pour this line is free, so PRM moves only the wrist in both cases.
- **Fixing the fingers is not enough next to an object.** The way there is narrow for the arm too. Only the fixed poses made these motions reliable, because they cut one hard search into short, easy ones.
- **Three joints make a drive quick to plan.** With the first setting of the tree all five drives have a median below 0.1 s, although the two long ones lead around the corner of the counter.

## The two control modes in Kautham

The base mode: the first drive of Problem 3, from `problem_03_recycling_to_pickup_base_empty.xml`. The red line is the way of the base. The arm stays folded. In the last picture the line is the same path, and the thin lines are the two trees that RRTConnect grows from the start and from the goal.

![Drive in the Kautham GUI](evidence/kautham/base_drive_gui/sequence.png)

The arm mode: the approach to the can, from `problem_01_can1_west_arm_approach.xml`. The base stays in place while torso and arm move.

![Arm approach in the Kautham GUI](evidence/kautham/arm_approach_gui/sequence.png)

## Limits

- **The base moves in any direction, also sideways.** Its three joints are independent in Kautham. A Tiago with two driven wheels has to turn first, so its real path would need a planner that knows this rule.
- **No motion uses base and arm at the same time.** A mobile robot could reach while it drives. That would be faster and needs no fixed stations, but it is a search in 11 joints.
- **The head never moves.** The project has no camera.
