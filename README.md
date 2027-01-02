# Autonomous Kitchen Sorting with Task and Motion Planning

**Costin Boiciuc and Omid Kouhifaeghdehkordi**
Robotics III · UPC Master in Automatic Control and Robotics

Tiago clears a kitchen counter and sorts a can into the **orange recycling tray** and a drinking glass into the **blue sink-side storage tray**. The multi-object demonstration runs in one Kautham scene. The planner starts with the glass: Tiago picks it up, empties it over the sink and stores it. Then it drives back empty from its actual robot configuration, picks up the can and recycles it. The goal check verifies the sorting records and independently queries both object poses.

A second, **messy kitchen** has a plastic bottle in front of the glass. Tiago takes the bottle away first (Problem 4), notices the bottle itself and plans again if its facts were wrong (Problem 5), and wipes the counter at the end (Problem 6). In Problem 7 Tiago does not know the kitchen: it looks into the glass and at the places, sets itself new goals and changes its plan. In Problem 8 somebody used the glass: Tiago opens the dishwasher by its handle, loads the emptied glass and closes it again. In Problem 9 it then opens the fridge, serves a cold drink and closes the fridge. In every problem Tiago tries again if its hand misses an object, and drives round a box that appears in its way.

![The messy kitchen](docs/evidence/behavior_trees/problem_04/rviz_messy_kitchen.png)

**Start here:** the [project report](docs/REPORT.md), also as [report.pdf](report.pdf), explains the whole project in one text.

## Task planning and Behavior Trees

Fast Downward solves the typed STRIPS domain with action costs, using `astar(lmcut())`. The cost is the driving distance between the stations, measured in Kautham, so the planner chooses the order: in Problem 2 it sorts the glass first, which needs one step more than the other order but 33% less driving. The [PDDL design](docs/PDDL_DESIGN.md) explains the choices and compares five search methods. The ROS stage server matches each BT action against the saved plan and advances it after the runtime checks pass.

| PDDL action | Behavior and BT entry |
| --- | --- |
| `classify_for_sorting` | `ClassifyTask` checks the object and destination against known semantic permissions and records an assignment. |
| `pick_for_sorting` | `PickForSortingTask` requires the assignment, source poses and an empty gripper, follows a planned approach, then verifies attachment. |
| `transport_object` | `TransportObjectTask` follows a loaded path to the recorded destination while checking the grasp. |
| `return_empty` | `ReturnEmptyTask` checks that the hand is empty and plans the drive from the actual robot state. Like the loaded drive, it stops if something stands in the way, and plans on from there. |
| `recycle_can` | `RecycleCanTask` uses the recycling approach and verifies the can after release and retreat. |
| `empty_glass` | `EmptyGlassTask` tips a glass that holds liquid over the sink with the wrist joints only, then turns it upright. An empty glass skips this step. |
| `store_glass` | `StoreGlassTask` requires an empty glass, uses the glass approach, verifies upright placement, releases the glass and opens the fingers. |
| `pick_blocking_object`, `recycle_item` | The same work as `pick_for_sorting` and `recycle_can`, for the bottle in the messy kitchen. |
| `take_sponge`, `carry_sponge`, `put_back_sponge` | Like picking, driving and placing, for a tool that is not sorted. |
| `wipe_place` | `WipePlaceTask` checks that the place is empty, plans three arm motions and then follows two strokes on the counter. |
| `open_appliance`, `close_appliance` | `OpenApplianceTask` and `CloseApplianceTask` take the handle, pull or push it, let go and check the result. The name of the appliance is a port. |
| `load_dishwasher` | `LoadDishwasherTask` is `StoreGlassTask` with one more condition: the dishwasher is open. |
| `take_out_drink`, `serve_drink` | `TakeOutDrinkTask` is `PickForSortingTask` behind a door that has to be open. `ServeDrinkTask` places the drink upright in front of the guest. |
| `look_into_glass`, `look_at_place` | `LookIntoGlassTask` and `LookAtPlaceTask` find out what the plan could only assume. They fail if a fact was wrong. |

Before every pick the tree asks Kautham whether the hand can reach the object. In Problem 5 the answer is no. Then the server corrects the PDDL facts, runs Fast Downward from the present state and builds a new tree, which continues in the same session.

In Problem 7 three more findings lead to a new plan: a full glass, and a dirty place of the can or of the glass. For a dirty place Tiago adds the goal to clean it.

Each task checks measured conditions first, then plans, then moves. If planning fails, a Fallback in the XML tries other planner settings, starting from the benchmarked choice. After a grasp the tree checks whether the object is in the hand. If not, the hand goes back and tries again, up to three times. Then Tiago leaves the object and plans again for the others. No other started motion is repeated.

The assignment constrains pickup, transport and placement. Verified placement consumes it and records completion. The main tree of each problem is built from its plan (`scripts/build_tree.py`). All trees share the sorting subtrees and use one ROS client per scene. See the [PDDL design](docs/PDDL_DESIGN.md), [BT architecture](docs/BT_ARCHITECTURE.md), and [PDDL-to-BT mapping](docs/PDDL_TO_BT_MAPPING.md).

| Problem | Saved plan | Validation |
| --- | ---: | --- |
| 1 · Single can | 4 actions | Independent PDDL replay and live BT SUCCESS. Can upright and detached at `(1.470000267, -0.579999924, 0.909999669)` m. |
| 2 · Mixed sorting | 11 actions, glass first | Independent PDDL replay and continuous BT SUCCESS. The glass holds liquid, is carried upright and emptied at the sink. Can at the same target and glass upright and detached at `(0.750000060, 1.199999571, 0.903999448)` m. |
| 3 · Alternative start | 6 actions | Independent PDDL replay and continuous BT SUCCESS. Tiago starts at recycling, the glass is already sorted, and Tiago returns to can pickup after recycling the can. |
| 4 · Messy kitchen | 17 actions, bottle first | Independent PDDL replay and live BT SUCCESS |
| 5 · Wrong belief | 16 actions, glass first | The glass turns out to be blocked after 3 actions. New plan of 15 actions, live BT SUCCESS |
| 6 · Wipe the counter | 25 actions, wiping at the end | Independent PDDL replay and live BT SUCCESS |
| 7 · Tiago finds out | 18 actions, can first | Never works as it is. Dirty kitchen: three new plans, 27 actions done. Clean kitchen: one new plan, 20 actions done. Live BT SUCCESS in all eight possible kitchens |
| 8 · Dishwasher | 15 actions, opens the dishwasher before it takes the glass | Independent PDDL replay and live BT SUCCESS in 10 of 10 runs. [Details](docs/APPLIANCES.md) |
| 9 · Cold drink | 24 actions, the drink last | Independent PDDL replay and live BT SUCCESS in 10 of 10 runs. [Details](docs/APPLIANCES.md#the-fridge-problem-9) |

### When something goes wrong

| What happens | What Tiago does | How to see it |
| --- | --- | --- |
| No path, or a path that touches something | Plans again with other planner settings | In every run |
| Another object is in the way | Corrects its facts and makes a new plan that moves this object first | Problems 5 and 7 |
| The glass is full, or a place is dirty | New plan, for a dirty place with a new goal | Problem 7, `--kitchen dirty` |
| The hand misses an object | Opens the hand, goes back and tries again, up to three times. Then it makes a new plan without this object (Problems 2, 5, 7, 8 and 9) | `--slips glass=1`, `--slips glass=3` |
| Something stands in the way of a drive | Stops, plans on from there and drives round it, with the object in its hand | `--box` |

**How often does it work?** In 210 complete runs with random missed grasps, boxes and kitchens, 205 ended as they should (97.6%). The [reliability test](docs/RELIABILITY.md) explains what counts as right, and what went wrong in the others.

Kautham has no friction and no camera. So the options `--slips` and `--box` decide that a grasp misses or that a box appears, and a file says what Tiago finds in Problem 7. Tiago is not told in advance, and its reaction is real. The [report](docs/REPORT.md#5-task-and-motion-planning-with-behavior-trees) explains for each case what is simulated.

![Tiago stops in front of a box and drives round it](docs/evidence/behavior_trees/problem_03/rviz_box_in_the_way.png)

## Memory

With `--memory` Tiago writes down what it finds in Problem 7, and expects it the next time. On its second visit to the dirty kitchen it makes no new plan, where it made three before, and drives 11.57 m and not 13.44 m. It still looks, because its memory may be wrong. [More about it](docs/MEMORY.md).

![New plans at each visit, for three ways to remember](benchmarking/memory_visits.png)

## Requests in words

```bash
./scripts/run_bt_problem9.sh --playback fast --request "put away everything fragile"
```

The words become a class of the ontology, HermiT finds the objects and where they belong, and this is the goal for the planner. Nobody tells Tiago that the glass is fragile, or that the dishwasher has to be opened. There is no language model in it. For a word that it does not know, Tiago says what it understands. [More about it](docs/REQUESTS.md).

## Live view

`python3 scripts/live_view.py` shows in the browser what Tiago thinks while it works: the plan, the Behavior Tree of the present step, what it believes, what it says, and a map from above. It can also play a saved run again. It needs only Python, and it only reads the event files that every run writes. [More about it](docs/LIVE_VIEW.md).

![The live view after a surprise in Problem 7](docs/evidence/live_view/problem_07_new_plan.png)

## Motion planning and evidence

Kautham uses OMPL to plan arm and mobile-base paths. The shared runtime checks every planned path in small steps and refuses one that touches something, verifies the rigid gripper-to-object transform, and restores the verified robot state after planning queries. Near the can and the glass the arm passes fixed poses, and each leg is planned separately. Arm motions start with RRTConnect at Range 0.05/30 s, then 0.02/60 s, then 0.05/90 s. Smooth playback interpolates the checked path and paces the visual updates. Fast playback uses the planner's own states. Both skip nearly identical states and retain the collision, attachment and final goal checks.

The archived benchmark contains **60 trials**, ten per planner setting on each of two queries with a 15 s cap. The arm query approaches the static can, and the base query has an empty gripper. Times are medians over exact solutions.

| Planner, range | Arm exact solutions / median | Empty base exact solutions / median |
| --- | --- | --- |
| RRT, 0.10 | 0/10 / — | 10/10 / 4.10 s |
| RRTConnect, 0.10 | 10/10 / 4.99 s | 10/10 / 0.93 s |
| RRTConnect, 0.05 | 10/10 / 7.44 s | 10/10 / 1.25 s |

A second benchmark plans the six glass motions **700 times** in the task scene, with the glass attached, and checks every path independently. It showed that many paths near the objects touched something. After fixed poses and Range 0.05 were introduced for the arm, a third benchmark with **1,000 trials** found usable paths in 140 of 140 runs of the seven arm motions near the objects, against 50 of 140 before. The base keeps Range 0.10. A fourth one with **1,560 trials** repeats this in the order of the present plan and adds the empty drives. A fifth one with **2,120 trials** compares the simple with the messy kitchen, and a sixth compares the drives of Tiago with those of Tiago Dual, a robot with two arms.

Each motion plans only the joints it needs: three for a drive, eight or nine for the arm, and the three wrist joints for the pour. [Control modes](docs/CONTROL_MODES.md) explains the choice and its effect. With the wrist the pour gave a usable path in 20 of 20 runs, with all nine joints in 11 of 20.

![First drive of Problem 3 in the Kautham GUI](docs/evidence/kautham/base_drive_gui/sequence.png)

For the drives, RRT* was compared with RRTConnect in 500 trials. On the long ones its way is about 0.3 m shorter, but it needs 30 s instead of 0.1 s, so the trees keep RRTConnect.

See the [benchmark protocol and results](docs/BENCHMARK_RESULTS.md), [raw results, databases and figures](benchmarking/), and [BT execution evidence](docs/BT_EXECUTION_TEST.md).

## Install and build

The tested stack is Ubuntu 24.04, ROS 2 Jazzy, Kautham 5.3.0 with OMPL, BehaviorTree.CPP 4.11, CMake and a C++17 compiler. The ROS runtime also uses xacro, rclpy, TF2, NumPy and SciPy. RViz is needed for visual runs. Install ROS Jazzy and Kautham using the [setup record](docs/SETUP.md) and [tested ROS workspace instructions](docs/ROS_RUNTIME_SETUP.md). Once the package sources are configured, install the build and runtime prerequisites:

```bash
sudo apt install kautham build-essential cmake git python3-colcon-common-extensions \
  python3-numpy python3-scipy libcoin-dev ros-jazzy-behaviortree-cpp \
  ros-jazzy-xacro ros-jazzy-rclpy ros-jazzy-tf2-ros ros-jazzy-tf2-msgs \
  ros-jazzy-rviz2 ros-jazzy-robot-state-publisher

# Run from the project root. Keep the course dependency in a sibling workspace.
mkdir -p ../ros_tamp_dependency_ws/src
git clone --recurse-submodules \
  https://gitioc.upc.edu/rostutorials/task_and_motion_planning2.git \
  ../ros_tamp_dependency_ws/src/task_and_motion_planning2
git -C ../ros_tamp_dependency_ws/src/task_and_motion_planning2 checkout ecaca957e64e413e0c40e9332503c859b1a370ae
git -C ../ros_tamp_dependency_ws/src/task_and_motion_planning2 submodule update --init --recursive
(
  cd ../ros_tamp_dependency_ws
  source /opt/ros/jazzy/setup.bash
  colcon build --symlink-install --packages-up-to kautham_ros
)
```

The launchers source ROS and the dependency workspace. Override `ROS_SETUP` or `TAMP_WS` if these live elsewhere. The BT launcher builds the local C++ adapter under `build/bt_runtime/` and replays the saved PDDL plan as part of preflight. Fast Downward is optional for solving new plans, Java and Owlready2 are optional for OWL reasoning, and the OMPL statistics utility with Matplotlib is optional for regenerating the archived benchmark results.

## Run and validate

Start Kautham in one terminal:

```bash
./scripts/run_kautham_ros_server.sh
```

On Windows, follow [testing with WSL](docs/LOCAL_TESTING_WSL.md).

In a second terminal, run one client at a time:

```bash
# Headless execution and negative test
./scripts/run_bt_problem1.sh --playback fast
./scripts/run_bt_problem2.sh --playback fast
./scripts/run_bt_problem3.sh --playback fast
./scripts/run_bt_problem4.sh --playback fast
./scripts/run_bt_problem5.sh --playback fast
./scripts/run_bt_problem6.sh --playback fast
./scripts/run_bt_problem7.sh --playback fast --kitchen dirty
./scripts/run_bt_problem7.sh --playback fast --kitchen clean
./scripts/run_bt_problem7.sh --playback fast --kitchen dirty --memory  # Twice: the second time it remembers
./scripts/run_bt_problem9.sh --playback fast --request "bring me something cold to drink"
./scripts/run_bt_problem8.sh --playback fast
./scripts/run_bt_problem9.sh --playback fast
./scripts/run_bt_problem1.sh --tree TestInvalidAssignment  # Expected BT FAILURE before pickup

# Something goes wrong: a grasp misses, a box appears, or everything at once
./scripts/run_bt_problem2.sh --playback fast --slips glass=3
./scripts/run_bt_problem3.sh --playback fast --box
./scripts/run_bt_problem7.sh --playback fast --kitchen dirty --box --slips glass=1,can=2

# Many runs with random trouble, two of each problem, about 15 minutes
./scripts/run_reliability.sh --runs 14

# Plan now, build the tree from the new plan and run it
./scripts/run_bt_problem2.sh --replan --playback fast

# Visual smooth and fast playback
./scripts/run_bt_problem2.sh --visualize --delay 0.02 --playback smooth
./scripts/run_bt_problem2.sh --visualize --delay 0.02 --playback fast
```

**Close the previous RViz window and restart the Kautham server before each visual run.** The visual server can exit with code `-11` during shutdown after a successful BT. Use the BT result and final goal checks to assess task success. The installed wrapper also briefly displays collision-query poses even though the runtime restores the verified robot state.

```bash
./scripts/run_kitchen_sorting.sh --check  # Graphical preflight with a display session
python3 scripts/validate_project.py
python3 -m unittest discover -s tests -p 'test_*.py'
python3 scripts/validate_ontology.py

pddl=scenarios/kitchen_sorting/pddl
python3 scripts/validate_pddl_plan.py "$pddl/domain_messy.pddl" \
  "$pddl/problem_04_messy_kitchen.pddl" "$pddl/solutions/problem_04_plan.txt"
```

## OWL and Protégé

The ontology states what things are, and the reasoner HermiT finds where they belong. The can is a single-use item made of aluminium, a recyclable metal, so it goes to the recycling tray. The drinking glass is made of a recyclable material too, but it is reusable and intact, so it goes to storage. The place in front of the sink is inferred to be suitable for emptying a glass. The ontology also contains the fridge, oven and hob, which the planner does not use.

The robot takes its sorting table from these results and says why each object goes to its place, in the terminal and above its head in RViz. Reasoning runs when the ontology is built, not during the task, and the server refuses results that are out of date. Stated and inferred facts together match the initial state of each PDDL problem.

It also finds what is fragile, what is too heavy for one arm, and on which counter and in which room each object is. Tiago puts fragile objects down slowly. Five [questions in SPARQL](ontologies/QUERIES.md) ask for these facts.

![The can in Protégé after reasoning](docs/evidence/ontology/protege_can_after_reasoning_20261229.png)

```bash
python3 scripts/validate_ontology.py --reason --negative-test
```

This runs HermiT and needs Java and Owlready2 0.46 or 0.51, which the course image has. To see it in Protégé Desktop, open `ontologies/problem_02_initial.owl`, choose **Reasoner > HermiT**, start the reasoner and select `cokecan_1` or `glass_1` under **Individuals**. In `problem_06_initial.owl` the glass also becomes a `BlockedItem`. The [reasoning tests](docs/ONTOLOGY_REASONING_TESTS.md) have pictures from before and after reasoning, and the [ontology design](docs/ONTOLOGY_DESIGN.md) explains the classes and rules.

The same reasoning works for objects that the robot does not know. This prints the place and the reason:

```bash
python3 scripts/ask_ontology.py single-use plastic --name "plastic cup"
```

And this answers the five questions:

```bash
python3 scripts/query_ontology.py
```

## Repository guide

| Path | Contents |
| --- | --- |
| [scenarios/kitchen_sorting/](scenarios/kitchen_sorting/) | Scene, benchmark problems, motion controls, settings per problem, RViz layout, PDDL plans and BT XML. Its [README](scenarios/kitchen_sorting/README.md) explains each file. |
| [models/](models/) | Robot and obstacles, with [source attribution](docs/SOURCE_INVENTORY.md). |
| [scripts/](scripts/) | ROS launchers, C++ BT adapter, motion replay, planners and validators. Its [README](scripts/README.md) says what each file does. |
| [ontologies/](ontologies/) | OWL schema, more objects, the initial state of every problem and the saved HermiT results. |
| [benchmarking/](benchmarking/) | Raw OMPL logs, converted databases and figures. Configurations live under the scenario directory. |
| [tests/](tests/) | Unit tests for the plans, trees, settings, ontology and file checks. |
| [docs/](docs/) | Design decisions, test records and history, sorted in its [README](docs/README.md). Among them the [requirements](docs/REQUIREMENTS_MATRIX.md), [validation log](docs/VALIDATION_LOG.md), [write-up for the final report](docs/WRITE_UP.md) and [evidence](docs/evidence/). |

## Limits of the demonstration

Kautham verifies geometric attachment, collision checks and pose stability. The demonstration does not simulate grip force, gravity-supported placement, or velocity and acceleration control. Motion planning is stochastic and bounded retries can fail. The trees of all nine problems have been executed in simulation in the course environment and on a Windows laptop.

Two optional upstream sensor variants refer to textures absent from the source snapshot (`xtion_pro_live.png` and `ydlidar.png`). The default Tiago configuration uses neither variant.
