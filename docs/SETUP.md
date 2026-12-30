# Setup and reproduction status

Inspected host: Ubuntu 24.04.5, Python 3.12.3, ROS 2 Jazzy at `/opt/ros/jazzy`, plus an unrelated `rob2_ws` overlay. As of 2026-11-20, Kautham 5.3.0 is installed with `/usr/bin/kautham-gui` and `/usr/bin/kautham-console`. `xacro` and `rviz2` are available. `DISPLAY=:0`, an X11 socket exists, and `xset q` succeeded. The user verified the original Kautham GUI path and animation; a local one-run console probe found an exact path for the custom problem. TAMP runtime prerequisites remain unverified.

Run static checks from this repository root:

```bash
python3 scripts/validate_project.py
python3 -m unittest discover -s tests -v
git status --short
./scripts/run_tiago_baseline.sh --check
./scripts/run_kitchen_sorting.sh --check
```

The following model expansion command succeeded on the copied model; the 31 distinct generated mesh paths were verified to exist:

```bash
source /opt/ros/jazzy/setup.bash
xacro models/robots/robot_instances/tiago_robot/tiago.urdf.xacro > /tmp/tiago_baseline.urdf
```

Run `./scripts/run_tiago_baseline.sh` for the unchanged problem in `scenarios/kitchen_sorting/reference/`, or `./scripts/run_kitchen_sorting.sh` for the custom problem in `scenarios/kitchen_sorting/`. Both use `QT_QPA_PLATFORM=xcb` by default only for the Kautham process and allow an environment override. The `Readme.md` of the [course examples](https://gitioc.upc.edu/kautham/kautham_demos) and [Kautham tutorial](https://sir.upc.edu/projects/kautham_tutorials/basic/overview/overview.html) document **File > Open** in the GUI; no verified command-line option for loading a problem was found. Select the path printed by the runner. Add this repository's `models/` directory in the GUI if needed. Detailed checks are in `docs/BASELINE_TEST.md` and `docs/MILESTONE_3_TEST.md`.

For another Ubuntu Noble machine, the [official Kautham installation page](https://sir.upc.edu/projects/kautham_tutorials/basic/installation/installation.html) documents the package source and installation. Installation was not performed by Codex in this session. After installing, verify `command -v kautham-gui`, `dpkg-query -W kautham`, and both preflight scripts before launching.

The inaccessible course tutorial must be obtained or course staff must confirm the TAMP/BT runtime and scenario config conventions before implementing BT actions. Use the supplied rubric as provisional authority meanwhile.


## Milestone 5A.2 attach/detach runtime prerequisite

`kautham-console` and `kautham-gui` are installed, but `ros2 pkg list` does not include `kautham_ros`, `ktmpb`, or `downward_ros`; the course Python wrapper and launch files are absent. The installed Kautham C++ header declares attach/detach, but a local compile probe could not find `Inventor/nodes/SoSeparator.h` because `libcoin-dev` is not installed. No system package was installed or reconfigured.

The [official UPC TAMP tutorial](https://sir.upc.edu/projects/kautham_tutorials/exercises/tamp/tamp.html) describes obtaining `task_and_motion_planning2` with submodules in a separate colcon workspace, building it, sourcing `install/setup.bash`, and launching `ros2 launch kautham_ros kautham_ros_node.launch.py`. It also lists package prerequisites. These are **future setup instructions from the tutorial, not verified local commands**. After the user establishes that workspace, check `ros2 pkg list | rg '^(kautham_ros|ktmpb|downward_ros)$'` and run the official Python client before adapting attach/detach to our can. The [Python wrapper documentation](https://sir.upc.edu/projects/kautham_tutorials/intermediate/python_interface/python_interface.html) names `kAttachObject`, `kDetachObject`, and obstacle-pose functions.
