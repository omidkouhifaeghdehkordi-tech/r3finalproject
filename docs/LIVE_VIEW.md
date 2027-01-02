# Live view: what Tiago thinks

RViz shows what the robot does. This page shows why, next to it in the browser: the plan, the Behavior Tree of the present step, what Tiago believes, what it says, and a map from above.

![The live view after a surprise in Problem 7](evidence/live_view/problem_07_new_plan.png)

## Use

In a normal Ubuntu window, outside the container:

```bash
python3 scripts/live_view.py
```

Then open `http://localhost:8765` in the browser of Windows. Start any problem as usual. The page shows it as soon as it begins. It can be opened before, during or after the run.

| Part of the page | What it shows |
| --- | --- |
| Top line | How the run ends, and what Tiago is doing at this moment, such as "Kautham plans the drive" |
| Time line | Small marks for every step of the plan, red ones for a new plan. Drag it to any moment |
| Tiago says | The newest sentence large, the older ones below |
| Plan | The PDDL plan in words. After a surprise the new plan, with the number of steps that were done before |
| What Tiago believes now | The facts of the plan. Yellow: changed by the last step or by a surprise. Dashed: found by the reasoner HermiT. With the mouse on it, the reason |
| Behavior Tree | The SubTree of the present step. The running branch is open. A click opens or closes a branch |
| From above | Tiago, its hand, the objects, the box, and the doors |

**Live** follows the newest run. With the other buttons an older moment or an older run is played again, up to ten times as fast. The space bar and the arrow keys work too.

**One run as a file.** This writes the newest run into one page, which opens anywhere with a double click, without Kautham, ROS or Docker:

```bash
python3 scripts/live_view.py --save-page my_run.html
```

[`evidence/live_view/problem_09.html`](evidence/live_view/problem_09.html) is such a file, a complete run of Problem 9 in RViz, five minutes long. It is also the reserve for the presentation.

## How it works

```text
tree program (C++)  ──► …tree.jsonl    ─┐
                                        ├─► live_view.py ──► page in the browser
robot program       ──► …events.jsonl  ─┘
```

- Both programs write one line for every event into a file beside the log of the run. The tree program writes its nodes once and then every change of a node. This is an observer of BehaviorTree.CPP, `StatusChangeLogger`, as the log in the terminal is too. The robot program writes the plan with its facts, every sentence, the beginning and the end of every action, and up to ten times a second where Tiago is.
- `live_view.py` only reads these files. It uses nothing but Python, sends nothing to the robot, and answers only to this computer.
- The page is one HTML file without libraries. Everything that it shows is calculated from the events before one moment. So a replay shows exactly the same as the live run.

**Why not Groot?** Groot shows the tree. It does not know the plan, the facts, the reasons or the kitchen.

## Limits

- The map is drawn from fixed measures of the kitchen, not from the model. Tiago is a circle.
- The facts are those of the PDDL plan. They change when a step is completed, not during the motion.
- The program draws nothing in RViz and cannot stop or control the robot.
- RViz and the page share the same computer. On our Windows laptop the run was slower with the page open. Every run is recorded in any case, so the page can also be opened after the run to play it.
