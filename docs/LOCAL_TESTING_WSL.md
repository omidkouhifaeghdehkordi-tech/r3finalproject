# Testing on Windows with WSL

These steps use the course Docker image from an Ubuntu 24.04 terminal in WSL2. If you already followed the course setup page, skip step 1. They were checked on Linux with the same image as a normal user, but **not on Windows**.

## 1. Install Docker and the course image (once)

If WSL is missing, run `wsl --install -d Ubuntu-24.04` in PowerShell as administrator, restart, and open **Ubuntu 24.04**. Everything below is typed in that Ubuntu terminal.

```bash
sudo apt update && sudo apt install -y docker.io git
```

```bash
sudo usermod -aG docker $USER
```

Close every Ubuntu window, run `wsl --shutdown` in PowerShell, and open Ubuntu again. Then download the image (about 2 GB, 6 GB unpacked):

```bash
docker pull upcrobotics/jazzy-dev:roboticsIII
```

If Docker says the daemon is not running, use `sudo service docker start`.

## 2. Get the project

Clone into your Linux home folder. Under `/mnt/c` it is much slower.

```bash
git clone -b empty-glass https://github.com/omidkouhifaeghdehkordi-tech/r3finalproject.git ~/r3finalproject
```

## 3. Open two terminals in the container

Terminal 1:

```bash
cd ~/r3finalproject && docker run -it --rm --name rob3 --network host --ipc host \
  --user "$(id -u):$(id -g)" -e HOME=/tmp -e DISPLAY -e LIBGL_ALWAYS_SOFTWARE=1 \
  -e TAMP_WS=/opt/roboticsIII_ws -v /tmp/.X11-unix:/tmp/.X11-unix \
  -v "$PWD":/work -w /work upcrobotics/jazzy-dev:roboticsIII bash
```

Terminal 2, in a second Ubuntu window:

```bash
docker exec -it rob3 bash
```

## 4. Watch Problem 2 in RViz

Terminal 1 starts the server. Leave it running:

```bash
./scripts/run_kautham_ros_server.sh
```

Terminal 2 runs the Behavior Tree. RViz opens by itself after a few seconds:

```bash
./scripts/run_bt_problem2.sh --visualize --delay 0.02 --playback smooth
```

Expect several minutes and `BT RESULT: SUCCESS` at the end. Check by eye:

- Tiago reaches the can from its home pose. It does not start at the grasp.
- The glass stays upright from the pick until the sink.
- At the sink only the wrist turns. The glass tips over the right basin, holds, and turns back.
- The glass ends upright in the blue tray and the can in the orange tray.

Before another visual run, close RViz, press Ctrl+C in terminal 1 and start the server again. The server may crash with code -11 after a visual run has finished. That is a known problem of the visualization and does not change the result.

`--playback fast` is quicker. Without `--visualize` the run takes one to two minutes.

## 5. Kautham screenshots for the report

Stop the server first, then in either terminal:

```bash
./scripts/run_kitchen_sorting.sh
```

It prints the problem file to open with **File > Open** and the `models` folder to add if Kautham asks for it. Capture the start and goal of the query, press the button that solves it, and capture the path.

## 6. Protégé screenshots for the report

```bash
/opt/protege/run.sh /work/ontologies/problem_02_initial.owl
```

1. Capture the class tree and `glass_1` under **Individuals** before reasoning.
2. Choose **Reasoner > HermiT**, then **Reasoner > Start reasoner**.
3. Capture `glass_1` again. It should now also show `GlassStorageCandidate` and `NeedsEmptying` as inferred types, and `cokecan_1` should show `RecyclingCandidate`.
4. Open `problem_03_initial.owl` and repeat. `glass_1` must **not** become `NeedsEmptying` there, because it is already empty.

## If something fails

| Problem | Try |
| --- | --- |
| `cannot connect to X server` or no window | Run `wsl --update` in PowerShell, then `wsl --shutdown`, and reopen Ubuntu. `echo $DISPLAY` in Ubuntu should print `:0`. |
| `Missing service: /kautham_node/...` | The server was still starting. Wait ten seconds and run terminal 2 again. |
| `Kautham ROS server is already running` | Use Ctrl+C in the terminal that runs it. |
| CMake complains about a different source folder | `rm -rf build` in the project, then run again. |
| `BT RESULT: FAILURE` | Keep the two files whose paths are printed at the end. The `.server.txt` file says which step failed and why. |

Each run adds logs under `docs/evidence/`. Do not commit them unless you want to keep that run as evidence. `git status` lists them.
