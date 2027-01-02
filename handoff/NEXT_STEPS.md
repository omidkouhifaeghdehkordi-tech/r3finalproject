# Plan for the new features, 2 January 2027

**The user approved parts 1 to 4 on 2 January, and then parts 5 and 6.** See the last column. Part 7 is not started and waits for the user. The camera comes last, as the user decided. Never commit to `frozen-2027-01-02`, `final-report`, `obstacle` or an older branch.

## Rules for every part

- Its own branch, which starts from the last part that passed its tests. Problems 1 to 7 and their files stay as they are; new things get new files.
- A part is done when: unit tests and static checks pass, its problem ends with SUCCESS in 10 of 10 runs, a planned failure ends as intended, Problems 1 to 7 still work, a fresh clone works, and the report, the log and the READMEs are up to date.
- One page of explanation for both students.
- If a part does not pass, it stays out, and the next one starts from the last good branch.

## Parts

| | Part | Branch | Result | Helps with | Ready at the latest | Status |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | Reliability test | `reliability` | 200 complete runs of the frozen version with random kitchens, missed grasps and boxes: success rate and the reason of every failure | Trust in TAMP, live demo | 3 January | Done, 2 January, also ran on the laptop |
| 2 | Dishwasher | `dishwasher` | Problem 8: a used glass is emptied and goes into the dishwasher | PDDL, motion planning, BT, ontology | 4 January | Done, 2 January, also ran on the laptop |
| 3 | Cold drink | `cold-drink` | Problem 9: then Tiago takes a drink out of the fridge and serves it | The same, and the demo story | 5 January | Done, 2 January, also ran on the laptop |
| 4 | Live view | `live-view` | A page beside RViz: tree, step, beliefs, what Tiago says. Also replays a saved run | Presentation | 5 January | Done, 2 January, also ran on the laptop |
| 5 | Memory | `memory` | Tiago saves what it found, and plans with it the next time | Extra: learning is one of the deliberation functions of the course | 6 January | Done, 2 January. Not yet on the laptop |
| 6 | Requests in words | `requests` | "Put away everything fragile": words, ontology, PDDL goal, run | Extra: all parts together | 6 January | Done, 2 January. Not yet on the laptop |
| 7 | Camera | `camera` | Tiago finds the objects in a picture, not in a file | Extra: observing | 8 January | Not started |

Parts 5 and 6 are skipped first if time gets short, so that the camera can start on 6 January. Laptop tests: after part 3, after part 6 and after part 7. On 8 January the reliability test runs again on the final version, and the students choose what to submit. 9 January: no more changes. 10 and 11 January: practice. 12 January, 15:00: presentation.

### 1. Reliability test

- `scripts/run_reliability.sh` with a start number, so that every run can be repeated. Problems 1 to 7, random options, three runs at a time. At 50 to 120 s for a run, 200 runs take about one and a half hours.
- Output: a CSV file, a table with the success rate and its 95% interval, and the reasons of the failures. Runs that should fail, such as three missed grasps in Problem 1, count as right if they fail for that reason.
- Bugs that it finds are fixed on this branch.

### 2. Dishwasher, Problem 8

- Scene: our own copy of the kitchen without the dishwasher front, and a drawer as an object of its own: front, rack and low sides. The course file stays.
- Motion: pull the drawer 25 cm in a straight line, let go, and push it back. Load the glass from the left side, because the front is as high as the drawer. Benchmark for the new motions.
- PDDL: `domain_serving.pddl` with the type `appliance`, `open`, `closed`, `front_of`, and the actions `open_appliance`, `close_appliance`, `load_dishwasher`, `carry_to_sink`. Opening needs an empty hand.
- Trees: `OpenApplianceTask`, `CloseApplianceTask`, `LoadDishwasherTask`, with a second try if the handle slips.
- Ontology: a used glass belongs in the dishwasher, a clean one on the blue tray. `Dishwasher`, `UsedItem` and `DishwasherSafe`.

### 3. Cold drink, Problem 9

- Scene: a hollow fridge with a shelf and a door of its own, and a full can. The can looks like the empty one, but the ontology sends one to recycling and the other to the guest.
- Motion: pull the door open along an arc of up to 90 degrees while the hand turns around the vertical handle. The door follows the hand with `ObsPos`.
- PDDL: `take_out_drink`, `carry_drink`, `serve_drink`. The drink needs a place of its own on the island. The fridge has to be closed before Tiago does something else.
- The same open and close SubTrees as for the dishwasher. That shows that they are reusable.

### 4 to 6

- Live view: one HTML page and a small local server, no installation. It reads what the robot program already writes.
- Memory: a file with facts and the time they were found. Problem 7 twice: with all facts known, the drives are 11.57 m and not 13.44 m.
- Requests: fixed words for actions and ontology classes, no language model. For an unknown word Tiago says what it understands.

### 7. Camera

See the last sections. In short: calculated picture, markers as in the lab, depth for the exact position, TF. If time is short, only the simple version: is the object inside the camera's view, and does nothing stand in front of it?

## Dishwasher and fridge: what was checked before building

**Correction.** These first tests used a wrong axis of the hand: in the model of the gripper the fingers point along -z, not along x. So the numbers for the arm below are not reliable. What was built and tested with collisions is in `docs/APPLIANCES.md`: the drawer opens by 28 cm, the door by 80 degrees and not 90, from other stations than below.

The old text, only with inverse kinematics, joint limits and distances:

- The kitchen is one mesh, `kitchen_simple.dae`, but its parts are separate. The dishwasher is at x .52 to .96, y .93 to 1.54, hollow, with its own front panel. The fridge is a closed block at x -1.31 to -.75, y -1.55 to -.92. Its upper door panel covers z .60 to 1.82, and the long vertical handle is on the side of the oven.
- Pulling the front by up to 35 cm works from (.45 to .60, .15), facing it. Only 25 cm are used: then Tiago still has 4 cm beside the open drawer at the glass station, with a radius of 27 cm.
- At today's place for the sink and the tray, (.40, .50), Tiago would stand in the open drawer. The sink has a second basin 35 cm to the left. From (.05, .50) Tiago should pour there with the same arm pose, and from the same place the arm reaches the drawer from the side.
- Opening the fridge door by 90 degrees works from (0, -1.0), if the hand may turn around the handle. A drink 10 cm behind the front is in reach, one at 20 cm was not.
- `ObsPos` sets the position of an object, and practical P2 moves its obstacles in the same way. It will be tested with a door first.
- Draft rules solved with Fast Downward, `astar(lmcut())`: Problem 8 has 15 steps and Problem 9 has 21. In both the dishwasher is opened before the glass is picked up. Two lessons: `transport_object` only goes to the destination, so the way to the sink needs `carry_to_sink`; and without a rule the planner leaves the fridge open while it recycles the can, because only driving has a cost.

## Camera: what the course has

- Practical P1 says "no vision system is used to locate objects". Positions come from `cells.yaml` with `GetPregraspAndGraspFromCell`. The only sensor in the trees is the gripper, `ObjectDetected`.
- Practical P2 starts from the position that Kautham knows (`GetGraspingPose`), adds an offset and uses inverse kinematics. It says that its Gazebo and Kautham setup gives no real vision feedback.
- The TAMP tutorial says that in a real application "an additional part of the BT would query the robot's perception system to obtain the poses of the objects", and that this is not covered in the course.
- The lab repository (`gitioc.upc.edu/teaching/muar/robotics-iii/sources/robotics-iii-labs`, public) still has the camera programs. `tablesens` starts a RealSense camera and `aruco_ros`, and finds where the camera is from fixed markers. `aruco_broadcaster` publishes a TF frame for every marker and has the service `get_marker_Tf`. The chess pieces of `chesslab_setup2` carry ArUco markers.
- Tiago's head has an Orbbec Astra camera, but it is commented out in `head.urdf.xacro`. Its place on `head_2_link` is still in `eye_hand_calibration.urdf.xacro`: (.0908, .08, 0). The angle of view in the camera files is 63 degrees.

## Camera: the ways to do it

| Way | For | Against |
| --- | --- | --- |
| **A. Markers in a calculated picture** | The method of the lab programs. Real OpenCV detection, tells which object it is | Objects need stickers |
| **B. Colour and depth in a calculated picture** | No stickers, most exact in the first test | Needs clearly different colours |
| C. Simulated sensor, no picture: inside the view, and nothing in front? | Small and safe | No image processing |
| D. Gazebo camera | A known simulator, real ROS camera | A second simulator beside Kautham that has to show the same thing. P2 keeps the two apart |
| E. Trained network, such as YOLO | Modern | Not in the course image, needs training pictures |
| F. Real webcam with printed markers | A live effect | Not part of Kautham, and a webcam is hard to use in WSL |

Choice: A and B together, markers for "which object" and depth for "where exactly". C is the fallback.

## Camera: proposal

1. A camera program calculates a colour and a depth picture from the scene, at the place of the camera. Only this program may read what is really there.
2. OpenCV finds the ArUco markers: which object, and where from the camera.
3. TF, from the camera over the head to the room, as in the lab.
4. A `LookAround` SubTree raises the torso, turns the head, takes the picture and looks again if nothing is found. An object that is not seen stays unknown.
5. The results become PDDL facts through `Findings`. A difference leads to a new plan, as in Problem 7.
6. Second step: Tiago grasps at the position that it saw, with an offset and inverse kinematics as in P2.

Liquid in the glass and dirt have no marker. They have to be drawn and found by colour, or stay simulated.

## Camera: first test, not part of the project

Calculated pictures, torso at .35 m, head tilted down by 32 degrees, markers of 26 and 30 mm, arm not drawn:

| Pictures | Error of the position |
| --- | --- |
| Markers, 1280 x 960 | 0.1 to 2.0 cm |
| Markers, 640 x 480 | 0.8 to 11.4 cm, and some markers were missed |
| Colour and depth without markers, 640 x 480 | 0.1 to 0.5 cm for most objects, up to 3.7 cm for the sponge and objects at the edge |

With the bottle in front of it, the marker of the glass was not found in any setting. Without the bottle it was. Still open: does the arm hide something, how exact must a grasp be, and the camera on the laptop.
