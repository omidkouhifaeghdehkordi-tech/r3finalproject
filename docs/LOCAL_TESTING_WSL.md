# Testing on Windows with WSL

These steps use the course Docker image from an Ubuntu 24.04 terminal in WSL2. They were followed on a Windows laptop with Docker Desktop 4.103 on 2026-12-29; the results are in the [validation log](VALIDATION_LOG.md).

## 1. Install Docker and the course image (once)

If WSL is missing, run `wsl --install -d Ubuntu-24.04` in PowerShell as administrator, restart, and open **Ubuntu 24.04**. Everything below is typed in that Ubuntu terminal.

**With Docker Desktop**, start it and wait for "Engine running". In its settings, search for `wsl`, open **WSL integration**, switch on **Ubuntu-24.04** and click **Apply**. Close Ubuntu and open it again. This should print `Docker Desktop`:

```bash
docker info --format '{{.OperatingSystem}}'
```

**Without Docker Desktop**, install Docker inside Ubuntu instead. Do not install both. Afterwards close every Ubuntu window, run `wsl --shutdown` in PowerShell, and open Ubuntu again. If Docker says the daemon is not running, use `sudo service docker start`. This way was not tested on Windows.

```bash
sudo apt update && sudo apt install -y docker.io git && sudo usermod -aG docker $USER
```

Then download the image (about 2 GB, 6 GB unpacked):

```bash
docker pull upcrobotics/jazzy-dev:roboticsIII
```

## 2. Get the project

Clone into your Linux home folder. Under `/mnt/c` it is much slower.

```bash
git clone -b requests https://github.com/omidkouhifaeghdehkordi-tech/r3finalproject.git ~/r3finalproject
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

Both terminals are now in the same container. Typing `exit` in terminal 1 stops it; the project folder stays as it is.

## 4. Watch Problem 2 in RViz

Terminal 1 starts the server. Leave it running:

```bash
./scripts/run_kautham_ros_server.sh
```

Terminal 2 runs the Behavior Tree. RViz opens by itself after a few seconds:

```bash
./scripts/run_bt_problem2.sh --visualize --delay 0.02 --playback smooth
```

You can start it right after the server: it waits up to 30 s for Kautham. Expect several minutes and `BT RESULT: SUCCESS` at the end. Check by eye:

- Tiago drives to the glass first, although the can is right in front of it at the start.
- Before it picks an object, a text above Tiago says where the object belongs and why. It stays for 15 seconds, and terminal 2 shows it too, as `TIAGO SAYS`.
- The glass stays upright from the pick until the sink.
- At the sink only the wrist turns. The glass tips over the right basin, holds, and turns back.
- The glass ends upright in the blue tray. Then Tiago drives back to the can and brings it to the orange tray.

Before every movement the robot rushes along the route once, jumps back, and then moves at normal speed. The fast pass is the collision check of the planned route, not the execution. If it stops halfway, the route touches something, and the tree plans again with other settings.

Before another visual run, close RViz, press Ctrl+C in terminal 1 and start the server again. The server may crash with code -11 after a visual run has finished. That is a known problem of the visualization and does not change the result.

`--playback fast` is quicker. Without `--visualize` the run takes one to two minutes.

## 5. Kautham screenshots for the report

Stop the server with Ctrl+C first, then in either terminal:

```bash
./scripts/run_kitchen_sorting.sh
```

1. Click the yellow folder and open the arm motion used in the benchmark: `/work/scenarios/kitchen_sorting/problem_01_can1_west_arm_approach.xml`. If Kautham asks for a models folder, choose `/work/models`.
2. Open the **WSpace** tab for the 3D view. With the **hand** icon, drag up to tilt the view and scroll down to zoom in.
3. Open the **ompl RRTConnect Planner** tab on the left edge and click **Get Path**. It needs several seconds. If **Start Move** stays grey for more than 15 s, no path was found; click **Get Path** again.
4. Click **Start Move**. The path repeats until **Stop Move**. Capture the arm halfway.
5. For the start and goal, stop the movement and open the **Samplers** tab. Set **Sample** to `1` for the goal and then to `0` for the start. The list already shows `0` when the tab opens, and choosing the same number again does not move the arm, so go to `1` first.

The pictures from the laptop are in [`evidence/kautham/arm_approach_gui/`](evidence/kautham/arm_approach_gui/).

**A drive in Kautham.** Open `/work/scenarios/kitchen_sorting/problem_03_recycling_to_pickup_base_empty.xml` in the same way. It is the first drive of Problem 3.

1. In the **WSpace** tab the kitchen is seen from above, which is a good view for a drive. With the **hand** icon, scroll down to zoom in.
2. Click **Get Path** in the planner tab. Tiago jumps to its start beside the orange tray, and a red line shows the way of the base.
3. Click **Start Move**. Tiago follows the line with folded arm.
4. The **CSpace** tab shows the same red line with the two search trees of RRTConnect. Scroll up there to see all of it.

Every new path is a little different. The pictures are in [`evidence/kautham/base_drive_gui/`](evidence/kautham/base_drive_gui/).

**An arm motion in the messy kitchen.** Open `/work/scenarios/kitchen_sorting/problem_04_bottle_arm_approach.xml` in the same way and use the steps of the first motion. The arm goes from beside the counter to the bottle in front of the glass, and a red line shows the way of the wrist. **Get Path** took 2 to 14 s in the course environment; the limit is 30 s. The pictures are in [`evidence/kautham/messy_bottle_approach_gui/`](evidence/kautham/messy_bottle_approach_gui/).

## 6. Ontology and Protégé

This does not need the server. First the reasoning tests, about ten seconds:

```bash
python3 scripts/validate_ontology.py --reason --negative-test
```

The last line should read `HERMIT PASS temporary contradiction: holding something too heavy detected inconsistent`.

Then ask about an object that no file contains. The first answer is the recycling area, the second "I do not know", because the glass may be broken:

```bash
python3 scripts/ask_ontology.py single-use plastic --name "plastic cup"
```

```bash
python3 scripts/ask_ontology.py reusable glass
```

Then the reasoning in Protégé:

```bash
/opt/protege/run.sh /work/ontologies/problem_02_initial.owl
```

1. Open **Entities > Individuals** and click `:cokecan_1`. Before reasoning there is no destination, only what the file states: a can, made of aluminium.
2. Choose **Reasoner > HermiT**, then **Reasoner > Start reasoner**.
3. Click `:cokecan_1` again. Lines on a yellow background were inferred: `RecyclingCandidate` and `valid_destination :recycling_area`.
4. Click the **?** next to `valid_destination` to see why.
5. Click `:glass_1`: `NeedsEmptying` and `valid_destination :glass_storage`. Its other class, `GlassStorageCandidate`, is also true, but Protégé leaves it out because `NeedsEmptying` already implies it.
6. Click `:glass_storage`: `SinkLocation`, because it is in front of the sink.

7. Click `:drive_glass_storage_to_pickup_area`: start, end and distance of one drive, the same number as in the PDDL.

The **x** buttons on the bold rows delete facts. If Protégé asks to save, choose **No**.

Pictures of each step are in the [reasoning tests](ONTOLOGY_REASONING_TESTS.md).

## 7. Benchmark of the motions near the objects

One command in either terminal. It starts its own Kautham server in a separate ROS domain, so a server in the other terminal does not matter:

```bash
./scripts/run_glass_benchmark.sh --quick
```

It plans the three motions close to the glass with six settings, two runs each. It takes two to three minutes, and no window opens. The end should read `Table and figures: ...`. In the lines above it, `RRTConnect 0.05` is the setting of the Behavior Tree and should show `usable  2` almost everywhere. `RRT` and `fingers planned too` mostly fail, which is expected. The numbers differ from run to run.

The same for the can: `./scripts/run_glass_benchmark.sh --can --quick`

And for two drives with an empty hand, in about a minute:

```bash
./scripts/run_glass_benchmark.sh --drives --quick
```

`RRTConnect 0.10` is the setting of the Behavior Tree here. A path that touches something can occur in the drive from the recycling station; the tree refuses it and plans again.

To see the two pictures, open the folder in the Windows Explorer. Do this in an Ubuntu window **outside** the container:

```bash
cd ~/r3finalproject/benchmarking/raw && explorer.exe .
```

The full benchmark is optional. Ten runs of every glass motion should take roughly 40 minutes, and longer on a slower computer. A single motion is faster:

```bash
./scripts/run_glass_benchmark.sh --runs 10 place
```

The results used in the report are in [BENCHMARK_RESULTS.md](BENCHMARK_RESULTS.md).

## 8. Let the planner choose the order

This needs neither the server nor a window. Solve Problem 2 with the shortest drive, then with the fewest steps:

```bash
python3 scripts/plan_tasks.py 2
```

```bash
python3 scripts/plan_tasks.py 2 --fewest-steps
```

The first plan starts with the glass: 11 steps, 3.67 m, and `The same plan as the saved one`. The second starts with the can: 10 steps, but 5.46 m.

The comparison of five search methods takes about a minute, longer on a slower computer:

```bash
python3 scripts/plan_tasks.py --compare
```

Only the times should differ from the table in [PDDL_DESIGN.md](PDDL_DESIGN.md).

## 9. Problem 3, and plan and go

Both need the server in terminal 1, as in step 4. In terminal 2, Problem 3:

```bash
./scripts/run_bt_problem3.sh --visualize --delay 0.02 --playback fast
```

Check by eye: Tiago starts beside the orange tray, and the glass is already in the blue one. Tiago drives to the can, brings it to the orange tray and drives back to the place where the can was.

**Plan and go** runs the planner first, builds the tree from the new plan and starts the robot. Try it with a glass that is already clean. This makes a changed copy of Problem 2, and leaves the project as it is:

```bash
sed 's/(contains_liquid glass_1)/(is_empty glass_1)/' scenarios/kitchen_sorting/pddl/problem_02_mixed_sorting.pddl > /tmp/clean_glass.pddl
```

Close RViz, restart the server in terminal 1, then in terminal 2:

```bash
./scripts/run_bt_problem2.sh --problem-file /tmp/clean_glass.pddl --visualize --delay 0.02 --playback fast
```

It prints the new plan with 10 steps and no `empty_glass`. Tiago puts the glass into the blue tray without tipping it over the sink. The new tree is in `build/plan_and_go/tree.xml`.

## 10. Messy kitchen, new plan, wiping and finding out

Four problems in the second scene. Each needs a fresh server in terminal 1 and no old RViz window, as in step 4. They take longer than Problem 2: with `--playback fast` expect about five minutes each.

Problem 4, the bottle in the way:

```bash
./scripts/run_bt_problem4.sh --visualize --delay 0.02 --playback fast
```

Check by eye: Tiago takes the green bottle first and puts it into the long orange tray. Then the glass is emptied and stored, and the can goes beside the bottle.

Problem 5, Tiago is wrong about the kitchen:

```bash
./scripts/run_bt_problem5.sh --visualize --delay 0.02 --playback fast
```

Check by eye: Tiago drives to the glass first. There it says that the bottle is in the way, and a few seconds later that it has a new plan. Then it continues with the bottle. Terminal 2 shows both sentences, and `NEW TREE: NewPlan1`.

Problem 6, wiping:

```bash
./scripts/run_bt_problem6.sh --visualize --delay 0.02 --playback fast
```

Check by eye: two brown spots show the dirty places. After sorting, Tiago takes the yellow sponge, wipes both places with two strokes each, and puts the sponge back. Each spot disappears after its place was wiped.

Problem 7, Tiago finds out by itself. The start is always the same, but the kitchen is not. First the dirty one:

```bash
./scripts/run_bt_problem7.sh --visualize --delay 0.02 --playback fast --kitchen dirty
```

Check by eye: Tiago takes the can first and looks at its place, which is clean. At the glass it says that the glass is full, and then that the bottle is in the way. After the bottle it takes the glass, says that its place is dirty, and gives itself the goal to clean it. At the end it fetches the sponge. Terminal 2 shows `NEW TREE:` three times.

Then the clean one, with a fresh server in terminal 1 and no old RViz window:

```bash
./scripts/run_bt_problem7.sh --visualize --delay 0.02 --playback fast --kitchen clean
```

Check by eye: only the bottle surprises Tiago. It does not go to the sink to empty the glass, and it leaves the sponge alone. Terminal 2 shows `NEW TREE:` once.

## 11. Last improvements

Fresh server in terminal 1 and no old RViz window for each run, as in step 4.

A grasp that misses. First once:

```bash
./scripts/run_bt_problem2.sh --visualize --delay 0.02 --playback fast --slips glass=1
```

Check by eye: the hand closes at the glass, Tiago says that the glass slipped out of its fingers, goes back with an empty hand and comes again. Then everything goes on as in Problem 2.

Then three times:

```bash
./scripts/run_bt_problem2.sh --visualize --delay 0.02 --playback fast --slips glass=3
```

Check by eye: after the third miss Tiago says that it leaves the glass, and makes a new plan. It sorts the can. At the end the glass is still on the counter, and Tiago asks for help with it. Terminal 2 shows `NEW TREE: NewPlan1` and `BT RESULT: SUCCESS`.

**A box in the way of a drive:**

```bash
./scripts/run_bt_problem3.sh --visualize --delay 0.02 --playback fast --box
```

Zoom out a little with the mouse wheel before the drive starts: Tiago comes from the left edge of the picture.

Check by eye: on the first drive a brown box appears in front of Tiago. Tiago rushes ahead and back once, which is the check of the rest of the way. Tiago stops, says "Stop. Something stands in my way. I look for a way round it.", and drives round the box. The box stays there, and the later drives go round it as well. At the end the can is in the orange tray and terminal 2 shows `BT RESULT: SUCCESS`.

**Questions to the ontology.** This needs no server and takes a few seconds:

```bash
python3 scripts/query_ontology.py
```

Five questions appear, each with a small table. The last answer is `pot_1  4`. In Protégé:

```bash
/opt/protege/run.sh /work/ontologies/problem_06_initial.owl
```

1. Start HermiT with **Ctrl+R**, open **Entities > Individuals** and click `:glass_1`.
2. Two yellow lines say `located_at :island` and `located_at :kitchen`. Click the **?** beside the second one: the explanation has five lines, two of them with a chain.
3. Optional: the five questions in Protégé, as described in the [reasoning tests](ONTOLOGY_REASONING_TESTS.md#questions-and-answers--2027-01-02). This needs a plugin from the internet.

In every run with the glass Tiago now also says "I put the drinking glass down slowly, because it is fragile."

**RRT\* against RRTConnect.** One command, about one minute. It starts its own server:

```bash
./scripts/run_glass_benchmark.sh --drives --star --quick
```

The last lines give the planning times: RRTConnect below a second, RRT\* always its whole 3 or 10 s. In `benchmarking/raw/` a picture ending in `_lengths.png` shows the lengths. With only two runs the order can differ from the big benchmark.

## 12. Reliability test

Fresh server in terminal 1. No RViz. In terminal 2, seven complete runs, one of each problem, with random trouble:

```bash
./scripts/run_reliability.sh --runs 7
```

It takes about 8 minutes. Each run prints one line, for example `run   2, Problem 2, can=1, box: SUCCESS in 50 s`. Run 4 ends with FAILURE, and that is right: there the bottle slips three times, and Problem 4 cannot plan again. At the end there is a table. Expected: `All runs | 7 of 7`, and no line with the word `WRONG`.

The command can be stopped with Ctrl+C. The same command goes on with the runs that are missing. For other cases add `--seed 5`. The results are in `build/reliability/`, which is not part of the project.

## 13. The dishwasher

Fresh server in terminal 1 and no old RViz window for each run, as in step 4.

```bash
./scripts/run_bt_problem8.sh --visualize --delay 0.02 --playback fast
```

Check by eye:

1. Tiago drives to the dishwasher before it touches the glass, takes the handle and pulls. The drawer comes out with the hand.
2. It picks the glass from the island. The text says that the glass belongs in the dishwasher rack, because it is a used item.
3. It empties the glass over the right basin, and then puts it into the rack from the same place.
4. It closes the dishwasher. The glass goes in with the drawer.
5. It brings the can to the orange tray. Terminal 2 shows `BT RESULT: SUCCESS`.

The camera stands at another place than in the other problems, so that the dishwasher is visible. It can be turned with the mouse.

**The handle cannot be grasped:**

```bash
./scripts/run_bt_problem8.sh --visualize --delay 0.02 --playback fast --slips dishwasher=3
```

Check by eye: the hand closes three times beside the handle. Then Tiago says that it cannot get hold of it, and that it cannot sort the glass either. The glass stays on the island, the can goes to the orange tray, and Tiago asks for help with both. The result is still `BT RESULT: SUCCESS`.

## 14. The cold drink

Fresh server in terminal 1 and no old RViz window.

```bash
./scripts/run_bt_problem9.sh --visualize --delay 0.02 --playback fast
```

First everything as in step 13. Then check by eye:

1. Tiago drives to the fridge, takes the vertical handle and opens the door. The hand turns with the door.
2. It drives to the side of the open door, reaches in from the side and takes out the blue can. The text says that the drink belongs in the serving area, because it is a cold drink and an unused item.
3. It carries the drink upright in front of its body to the island and puts it down. It says "Here is your drink, nice and cold."
4. It drives back and closes the fridge. Terminal 2 shows `BT RESULT: SUCCESS`.

The door and the drawer move in small steps, because the program moves them together with the hand.

## 15. Live view

It runs outside the container. Open a third Ubuntu window:

```bash
cd ~/r3finalproject && python3 scripts/live_view.py
```

Open `http://localhost:8765` in the browser of Windows, and put the window beside RViz. Then start any problem as usual, for example:

```bash
./scripts/run_bt_problem7.sh --visualize --delay 0.02 --playback fast --kitchen dirty
```

Check by eye:

1. The page changes to the new run by itself, a few seconds after the start.
2. The large sentence is the same as the text above Tiago in RViz.
3. In the plan the present step is blue, and the steps before have a check mark. After a surprise the plan changes, and a red line says so.
4. Below "What Tiago believes now" the new facts are yellow.
5. On the map Tiago moves as in RViz, and the object in its hand moves with it.
6. After the run, move the slider or press **Play**: the run is shown again.

If the run gets slow, close the page and end the program with Ctrl+C. The run is recorded anyway, and the page can show it afterwards. If port 8765 is in use, add `--port 8770` and open that address.

**One run as a file.** This makes a page that opens with a double click, also on another computer:

```bash
python3 scripts/live_view.py --save-page my_run.html
```

## 16. Memory

Fresh server in terminal 1 and no old RViz window for each run. First an empty memory:

```bash
python3 scripts/kitchen_memory.py --forget
```

**First visit:**

```bash
./scripts/run_bt_problem7.sh --visualize --delay 0.02 --playback fast --kitchen dirty --memory
```

Tiago says "I do not know this kitchen yet. I will remember what I find." Then everything is as in step 10: `NEW TREE:` appears three times.

**Second visit,** the same command again. Check by eye:

1. Tiago says "I was here before. I expect that the bottle stands in front of the drinking glass, …" and its plan.
2. It says where the can belongs, because it stands in front of it, but then it takes the bottle first. In the first visit it took the can first, and then it went to the glass in vain.
3. It looks into the glass and at the places, and says "as I remembered".
4. Terminal 2 shows no `NEW TREE:`, and at the end `BT RESULT: SUCCESS`.

**Third visit, but the kitchen is clean now:**

```bash
./scripts/run_bt_problem7.sh --visualize --delay 0.02 --playback fast --kitchen clean --memory
```

Tiago still expects a full glass and a dirty place. It says "it is empty, not as I remembered", and later the same about the place. `NEW TREE:` appears twice. It does not take the sponge.

What it remembers now:

```bash
python3 scripts/kitchen_memory.py
```

## 17. Requests in words

Fresh server in terminal 1 and no old RViz window for each run.

**A request with the ontology:**

```bash
./scripts/run_bt_problem9.sh --visualize --delay 0.02 --playback fast --request "put away everything fragile"
```

Terminal 2 first shows the class, the object, the goals and the plan with 10 steps. Check by eye: Tiago says "I understand. I take the drinking glass to the dishwasher rack.", opens the dishwasher, empties the glass at the sink, loads it and closes the dishwasher. The can and the fridge stay as they are. At the end `BT RESULT: SUCCESS`.

**A request for which more has to be done:**

```bash
./scripts/run_bt_problem6.sh --visualize --delay 0.02 --playback fast --request "put away the glass"
```

Tiago says "For that I also have to take the bottle to the recycling area.", and does that first. The can stays, and nothing is wiped.

**Your own request.** The number is the kitchen. This only shows what Tiago understands, and it needs no server:

```bash
python3 scripts/understand_request.py 9 "recycle everything made of aluminium"
```

Only the empty can is recycled. For the drink Tiago gives the reason why not.

**A word that Tiago does not know:**

```bash
python3 scripts/understand_request.py 9 "recycle the purple can"
```

Tiago says "I do not know the word 'purple'." and lists the words that it knows. With a start script the run ends here, before the robot moves.

**A request together with the memory:**

```bash
./scripts/run_bt_problem7.sh --playback fast --kitchen dirty --memory --request "clean the place of the glass"
```

If Tiago was in the dirty kitchen before (step 16), it takes the bottle and the glass away, looks at the place, and wipes it. The can stays.

## If something fails

| Problem | Try |
| --- | --- |
| `cannot connect to X server` or no window | Run `wsl --update` in PowerShell, then `wsl --shutdown`, and reopen Ubuntu. `echo $DISPLAY` in Ubuntu should print `:0`. |
| `Missing service: /kautham_node/...` | Kautham was not reachable within 30 s. Check that the server in terminal 1 is still running, start it again if needed, and repeat the command. |
| RViz closes by itself after a few seconds | Run `export GALLIUM_OVERRIDE_CPU_CAPS=avx` in terminal 2 and start the problem again. This happened on one test computer, not on the laptop. |
| `docker: command not found` or no answer from Docker | Start Docker Desktop, check **WSL integration** as in step 1, and open a new Ubuntu window. |
| `Kautham ROS server is already running` | Use Ctrl+C in the terminal that runs it. If you have just stopped it, wait ten seconds and start it again. |
| CMake complains about a different source folder | `rm -rf build` in the project, then run again. |
| `BT RESULT: FAILURE` | Keep the two files whose paths are printed at the end. The `.server.txt` file says which step failed and why. |

Each run adds logs under `docs/evidence/`. Do not commit them unless you want to keep that run as evidence. `git status` lists them.
