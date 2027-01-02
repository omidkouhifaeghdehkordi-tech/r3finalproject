#!/usr/bin/env python3
"""Run many complete tasks with random trouble, and count how often they end as they should.

Every case is made from the start number (--seed) and its own number, so a case can be repeated:
the same problem with the same missed grasps, box and kitchen. The motion planner draws new
random samples every time, so the paths still differ.

The Kautham server must be running. Results go to a CSV file, one line for each run, and a
stopped test goes on where it was. No ROS is needed to read the results again (--summary).

The Kautham server needs about 90 MB more memory after every run. For a long test, start it again
from time to time: --stop-after 12 ends the test after twelve runs, and the same command goes on.
"""

import argparse
import csv
from dataclasses import dataclass, field
import os
from pathlib import Path
import random
import re
import subprocess
import time

import tamp_config
from analyze_glass_benchmark import wilson

ROOT = Path(__file__).resolve().parents[1]
LOGS = ROOT / "build/reliability"
TRIES = 3  # of a grasp, in the tree GraspWithRetries
OBJECTS = {1: ["can"], 2: ["can", "glass"], 3: ["can"], 4: ["can", "glass", "bottle"],
           5: ["can", "glass", "bottle"], 6: ["can", "glass", "bottle", "sponge"],
           7: ["can", "glass", "bottle", "sponge"]}
PLACES = ("glass_pickup_area", "pickup_area")
FIELDS = ("seed", "run", "problem", "slips", "box", "kitchen", "should_end", "ended", "right", "seconds",
          "new_plans", "missed_grasps", "box_appeared", "refused_plans", "left_behind", "reason")


@dataclass
class Case:
    seed: int
    run: int
    problem: int
    slips: dict = field(default_factory=dict)
    box: bool = False
    full: bool = False  # the glass of Problem 7
    dirty: tuple = ()  # the dirty places of Problem 7

    def hopeless(self):
        """The objects that the hand misses in every try."""
        return [name for name, times in self.slips.items() if times >= TRIES]

    def should_end(self):
        """Only some main trees may leave an object behind. In the others the task cannot succeed."""
        return "FAILURE" if self.hopeless() and not tamp_config.load(self.problem).plan_again else "SUCCESS"

    def slips_text(self):
        return ",".join(f"{name}={times}" for name, times in self.slips.items())

    def kitchen_text(self):
        if self.problem != 7:
            return ""
        return f"{'full' if self.full else 'empty'} glass, {len(self.dirty)} dirty"

    def kitchen_file(self, folder):
        lines = [f'    <Glass name="glass_1" contents="{"liquid" if self.full else "nothing"}" />']
        lines += [f'    <Place name="{place}" surface="{"dirty" if place in self.dirty else "clean"}" />'
                  for place in PLACES]
        path = folder / f"kitchen_{self.run:03}.xml"
        path.write_text("<Kitchen>\n" + "\n".join(lines) + "\n</Kitchen>\n")
        return path

    def command(self, folder):
        command = [str(ROOT / "scripts/run_bt_problem1.sh"), "--problem", str(self.problem), "--playback", "fast"]
        if self.slips:
            command += ["--slips", self.slips_text()]
        if self.box:
            command.append("--box")
        if self.problem == 7:
            command += ["--kitchen", str(self.kitchen_file(folder))]
        return command


def case(seed, run):
    """The problems take turns. Everything else is drawn at random."""
    draw = random.Random(f"{seed}/{run}")
    problem = (run - 1) % len(OBJECTS) + 1
    slips = {name: draw.choices((1, 2, 3), (5, 3, 2))[0] for name in OBJECTS[problem] if draw.random() < .35}
    made = Case(seed, run, problem, slips, draw.random() < .4)
    if problem == 7:
        made.full = draw.random() < .5
        made.dirty = tuple(place for place in PLACES if draw.random() < .5)
    return made


def read_result(made, output, server):
    """What happened, from the texts of the tree and of the robot program."""
    ended = re.findall(r"BT RESULT: (\w+)", output)
    help_needed = re.search(r"Please help me with (.+?)\.", server)
    gave_up = re.search(r"I tried \d+ times, but I cannot pick up|cannot pick up", server)
    errors = re.findall(r"BT request failed: (.+)", server)
    row = {"seed": made.seed, "run": made.run, "problem": made.problem, "slips": made.slips_text(),
           "box": "yes" if made.box else "", "kitchen": made.kitchen_text(), "should_end": made.should_end(),
           "ended": ended[-1] if ended else "NO RESULT",
           "new_plans": len(re.findall(r"a new plan(?: for the rest)? with \d+ steps?", server)),
           "missed_grasps": len(re.findall(r"^MISSED ", server, re.M)),
           "box_appeared": "yes" if re.search(r"^BOX: ", server, re.M) else "",
           "refused_plans": server.count("PlannerUnsolved"),
           "left_behind": help_needed[1] if help_needed else ""}
    right = row["ended"] == row["should_end"]
    if row["should_end"] == "FAILURE":
        right = right and bool(gave_up)  # for the planned reason, and no other
    elif not made.hopeless():
        right = right and not help_needed
    elif set(made.hopeless()) - {"sponge"}:
        right = right and bool(help_needed)  # the sponge may never be needed
    row["right"] = "yes" if right else "no"
    if not right:
        row["reason"] = errors[-1][:300] if errors else (output.strip().splitlines() or ["no output"])[-1][:300]
    return row


def run_case(made, folder, limit):
    logs = folder / f"run_{made.run:03}"
    logs.mkdir(parents=True, exist_ok=True)
    started = time.monotonic()
    try:
        done = subprocess.run(made.command(folder), capture_output=True, text=True, timeout=limit,
                              env={**os.environ, "BT_LOGS": str(logs)})
        output = done.stdout + done.stderr
    except subprocess.TimeoutExpired as error:
        output = (error.stdout or b"").decode(errors="replace") + f"\nstopped after {limit} s"
    (logs / "terminal.txt").write_text(output)
    server = "".join(path.read_text(errors="replace") for path in sorted(logs.glob("*.server.txt"))[-1:])
    if not server:
        raise SystemExit(f"Problem {made.problem} did not start. Is the Kautham server running?\n"
                         + "\n".join(output.strip().splitlines()[-5:]))
    if re.search(r"service unavailable|context is (?:invalid|not valid)", server):
        raise SystemExit(f"The Kautham server stopped during run {made.run}, so this run does not count. "
                         "Start it again, then repeat the same command: the test goes on from here.")
    return {**read_result(made, output, server), "seconds": f"{time.monotonic() - started:.0f}"}


def read_rows(paths):
    rows = []
    for path in paths:
        if Path(path).is_file():
            with open(path, newline="") as file:
                rows += csv.DictReader(file)
    return sorted(rows, key=lambda row: (int(row["seed"]), int(row["run"])))


def share(rows):
    good = sum(row["right"] == "yes" for row in rows)
    low, high = wilson(good, len(rows))
    return f"{good} of {len(rows)} | {100 * good / len(rows):.1f}% | {100 * low:.0f} to {100 * high:.0f}%"


def grouped(rows):
    """The runs of every line of the table. A run belongs to several lines."""
    groups = [("All runs", lambda row: True)]
    groups += [(f"Problem {number}", lambda row, number=number: row["problem"] == str(number)) for number in OBJECTS]
    groups += [("No trouble", lambda row: not row["slips"] and not row["box_appeared"]),
               ("Missed grasps, up to two for an object", lambda row: row["missed_grasps"] != "0" and "=3" not in row["slips"]),
               ("An object that the hand always misses", lambda row: "=3" in row["slips"]),
               ("A box on the way", lambda row: row["box_appeared"]),
               ("At least one new plan", lambda row: row["new_plans"] != "0")]
    chosen = [(label, [row for row in rows if belongs(row)]) for label, belongs in groups]
    return [(label, some) for label, some in chosen if some]


def summary(rows):
    """Markdown tables. The last column is the 95% interval after Wilson."""
    if not rows:
        return "no runs yet"
    lines = ["| Runs | Ended as they should | Share | 95% interval |", "| --- | --- | --- | --- |"]
    lines += [f"| {label} | {share(some)} |" for label, some in grouped(rows)]
    times = sorted(float(row["seconds"]) for row in rows)
    lines += ["", f"{sum(int(row['missed_grasps']) for row in rows)} missed grasps, "
                  f"{sum(bool(row['box_appeared']) for row in rows)} boxes, "
                  f"{sum(int(row['new_plans']) for row in rows)} new plans and "
                  f"{sum(int(row['refused_plans']) for row in rows)} refused motion plans. "
                  f"Median time {times[len(times) // 2]:.0f} s, longest {times[-1]:.0f} s."]
    wrong = [row for row in rows if row["right"] != "yes"]
    lines += [f"- Run {row['run']}, Problem {row['problem']}, {row['slips'] or 'no slips'}"
              f"{', box' if row['box'] else ''}{', ' + row['kitchen'] if row['kitchen'] else ''}: "
              f"{row['ended']}. {row['reason']}" for row in wrong]
    return "\n".join(lines)


def figure(rows, path):
    """One dot for every line of the table, with its 95% interval."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from analyze_glass_benchmark import GRID, INK, OUTCOMES, SOFT

    groups = grouped(rows)
    blue = OUTCOMES["usable"][1]
    plt.rcParams.update({"font.size": 10, "text.color": INK, "axes.labelcolor": SOFT, "xtick.color": SOFT})
    drawing, ax = plt.subplots(figsize=(8, 1.5 + .34 * len(groups)))
    for y, (label, some) in enumerate(groups):
        good = sum(row["right"] == "yes" for row in some)
        low, high = wilson(good, len(some))
        ax.plot([100 * low, 100 * high], [y, y], color=blue, linewidth=2, alpha=.45, solid_capstyle="round")
        ax.plot(100 * good / len(some), y, "o", markersize=8, color=blue, markeredgecolor="white")
        ax.text(102, y, f"{good} of {len(some)}", va="center", color=INK)
    ax.set_yticks(range(len(groups)), [label for label, _ in groups])
    ax.tick_params(axis="y", length=0, labelcolor=INK)
    ax.set_ylim(len(groups) - .5, -.5)
    ax.set_xlim(min(50, *(100 * wilson(sum(r["right"] == "yes" for r in some), len(some))[0] for _, some in groups)) - 2, 101)
    ax.xaxis.set_major_formatter("{x:g}%")
    ax.grid(axis="x", color=GRID, linewidth=.8)
    ax.set_axisbelow(True)
    for side in ("top", "right", "left", "bottom"):
        ax.spines[side].set_visible(False)
    drawing.suptitle("How many runs end as they should?", x=.02, ha="left", fontsize=13, fontweight="bold")
    drawing.text(.02, 1 - .62 / drawing.get_figheight(), "Share of the runs; line: 95% interval", color=SOFT)
    drawing.subplots_adjust(left=.4, right=.88, top=1 - .85 / drawing.get_figheight(), bottom=.09)
    drawing.savefig(path, dpi=160, facecolor="white")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--runs", type=int, default=14, help="how many cases, two of each problem by default")
    parser.add_argument("--first", type=int, default=1, help="number of the first case")
    parser.add_argument("--seed", type=int, default=2027, help="start number of the random cases")
    parser.add_argument("--part", default="1/1", help="for several servers at once: 2/3 takes every third case")
    parser.add_argument("--results", type=Path, help="CSV file, default build/reliability/seed_SEED.csv")
    parser.add_argument("--limit", type=int, default=480, help="seconds after which a run is stopped")
    parser.add_argument("--stop-after", type=int, metavar="N",
                        help="do only N runs now; the same command later goes on with the rest")
    parser.add_argument("--list", action="store_true", help="only show the cases")
    parser.add_argument("--summary", nargs="+", metavar="CSV", help="only read results and print the tables")
    parser.add_argument("--figure", type=Path, metavar="PNG", help="with --summary: draw the table, too")
    args = parser.parse_args()
    if args.summary:
        rows = read_rows(args.summary)
        print(summary(rows))
        if args.figure:
            figure(rows, args.figure)
        return
    part, parts = map(int, args.part.split("/"))
    cases = [case(args.seed, run) for run in range(args.first, args.first + args.runs) if run % parts == part % parts]
    if args.list:
        for made in cases:
            print(f"{made.run:3}  Problem {made.problem}  {made.slips_text() or 'no slips'}"
                  f"{'  box' if made.box else ''}  {made.kitchen_text()}  -> {made.should_end()}")
        return
    results = args.results or LOGS / f"seed_{args.seed}.csv"
    folder = LOGS / f"seed_{args.seed}"
    folder.mkdir(parents=True, exist_ok=True)
    results.parent.mkdir(parents=True, exist_ok=True)
    known = {(row["seed"], row["run"]) for row in read_rows([results])}
    todo = [made for made in cases if (str(made.seed), str(made.run)) not in known]
    for made in todo[:args.stop_after]:
        row = run_case(made, folder, args.limit)
        new = not results.is_file()
        with open(results, "a", newline="") as file:
            writer = csv.DictWriter(file, FIELDS, lineterminator="\n")
            if new:
                writer.writeheader()
            writer.writerow(row)
        print(f"run {made.run:3}, Problem {made.problem}, {made.slips_text() or 'no slips'}"
              f"{', box' if made.box else ''}{', ' + made.kitchen_text() if made.kitchen_text() else ''}: "
              f"{row['ended']} in {row['seconds']} s{'' if row['right'] == 'yes' else ', WRONG: ' + row['reason']}",
              flush=True)
    print("\n" + summary([row for row in read_rows([results]) if row["seed"] == str(args.seed)]))
    if args.stop_after and len(todo) > args.stop_after:
        print(f"{len(todo) - args.stop_after} runs are left")


if __name__ == "__main__":
    main()
