# Scripts

Start everything from the main folder of the project. The main [README](../README.md) has the commands in order, and [LOCAL_TESTING_WSL.md](../docs/LOCAL_TESTING_WSL.md) has every step for Windows.

## Start

| File | What it does |
| --- | --- |
| `run_kautham_ros_server.sh` | Starts Kautham as a ROS server. Every robot run needs it in a second terminal |
| `run_bt_problem1.sh` to `run_bt_problem9.sh` | Run a problem with its Behavior Tree. All use `run_bt_problem1.sh`, which has the options `--visualize`, `--playback`, `--replan`, `--problem-file`, `--kitchen`, `--slips` and `--box` |
| `run_kitchen_sorting.sh` | Opens the scene in the Kautham window |

## Robot

| File | What it does |
| --- | --- |
| `bt_runtime/main.cpp` | Loads a tree with BehaviorTree.CPP and sends each condition and action to the server |
| `bt_stage_server.py` | Answers the tree: checks the scene and the plan, and calls the motions |
| `sorting_motions.py` | The motions: planning and moving are separate steps, and every path is checked again in small steps |
| `appliances.py` | Opens and closes the dishwasher and the fridge: the arm follows the handle with inverse kinematics |
| `can_transfer_runtime.py`, `arm_path_runtime.py` | Connection to Kautham, and playback of arm and base paths |
| `test_can1_attachment.py` | The ROS client with the services of Kautham, used by all motions. Started alone, it tests the attachment of the can |
| `tiago_gripper_fk.py` | Position of the gripper from the robot model, as an independent check |
| `finding_out.py` | What Tiago finds out, and what follows for facts and goals |
| `understand_request.py` | A request in words becomes a class of the ontology, goals and a plan |
| `kitchen_memory.py` | What Tiago remembers from earlier visits, and the plan with it |
| `live_view.py`, `live_view.html` | The live view in the browser: plan, tree, beliefs, reasons and a map, live or from a saved run |
| `live_events.py` | Writes the events of the robot program for the live view |
| `robot_speech.py` | What Tiago says, the dirty spots and the box in RViz |
| `tamp_config.py` | Reads the settings files in `scenarios/kitchen_sorting/config/` |

## Plans and trees

| File | What it does |
| --- | --- |
| `plan_tasks.py` | Solves the PDDL problems with Fast Downward, and compares searches with `--compare` |
| `validate_pddl_plan.py` | Plays a plan through, independently of the planner |
| `build_tree.py` | Writes the main tree of a problem from its plan |
| `draw_tree.py` | Draws trees as pictures for the report. Needs Graphviz |
| `measure_drives.py` | Measures the driving distances for the costs in the PDDL |
| `make_kitchen_without_doors.py` | Makes our copy of the kitchen mesh without the dishwasher front and the fridge |

## Ontology

| File | What it does |
| --- | --- |
| `build_ontology.py` | Writes all OWL files and the saved results of HermiT |
| `ontology_contract.py`, `ontology_reasoning.py` | Which PDDL fact is which OWL fact, and reasoning with reasons in words |
| `validate_ontology.py` | Checks the files; with `--reason --negative-test` also the reasoning and the contradictions |
| `ask_ontology.py` | Where does an object belong, and why? |
| `query_ontology.py` | Answers the five questions in `ontologies/QUERIES.md` |

## Benchmarks

| File | What it does |
| --- | --- |
| `run_all_benchmarks.sh`, `prepare_benchmark_configs.py`, `analyze_benchmarks.py` | The benchmark in Kautham itself, 60 trials |
| `run_glass_benchmark.sh`, `benchmark_glass_motions.py`, `analyze_glass_benchmark.py` | The motions of the task through ROS: glass, can, bottle and drives, with `--star` also RRT* |
| `run_reliability.sh`, `reliability_test.py` | Many complete runs with random trouble: how often does the whole system end as it should? |
| `compare_memory.py` | What a right or wrong memory is worth in all kitchens, with the planner only |
| `compare_robots.py` | Empty drives of Tiago and Tiago Dual |

## Checks and report

| File | What it does |
| --- | --- |
| `validate_project.py` | Checks files, references and folder structure without ROS |
| `check_sorting_containers.py` | Checks sizes and places of trays and bottle |
| `check_bt_runtime.sh`, `test_bt_subtrees.sh` | Check that the tools for the trees are there, and run single SubTrees |
| `build_report_pdf.sh` | Makes `report.pdf` from `docs/REPORT.md` |

The remaining files are from the first milestones: they found and tested the motions of the can and the glass one by one. They are kept so that the early results can be repeated: `check_can_transfer.py`, `check_manipulation_runtime.sh`, `check_problem1_geometry.py`, `check_tiago_baseline.sh`, `derive_can_stations.py`, `diagnose_attachment_transform.py`, `diagnostics/`, `report_can_gripper_fk.py`, `run_can1_attachment_test.sh`, `run_can_transfer.sh`, `run_can_transfer_checks.sh`, `run_glass_transfer.py`, `run_glass_transfer.sh`, `run_problem1_geometry_checks.sh`, `run_tiago_baseline.sh`.
