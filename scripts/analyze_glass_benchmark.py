#!/usr/bin/env python3
"""Summarize the trials of benchmark_glass_motions.py as a CSV table and figures.

Bold settings are the first ones that the Behavior Tree file uses for that motion.

A run is usable only if Kautham solved it, the independent check found no collision
and the project's own checks accepted it. Times are those of all solved runs.
"""

import argparse
import csv
import math
from pathlib import Path
import statistics
import xml.etree.ElementTree as ET

BT_XML = Path(__file__).resolve().parents[1] / "scenarios/kitchen_sorting/BTs/sorting_subtrees.xml"
GLASS, CAN, HAND, BOTTLE = "glass_1", "cokecan_1", "empty_hand", "bottle_1"
MESSY = "@messy"  # after the object: measured in the messy kitchen of Problem 4
# The drives without an object that occur in the plans of Problems 1 to 3.
DRIVES = {"to_glass": ("pickup_area", "glass_pickup_area"), "to_can": ("glass_storage", "pickup_area"),
          "back_to_can": ("recycling_area", "pickup_area")}
MOTIONS = {(GLASS, "approach"): "Approach the glass", (GLASS, "retreat"): "Lift away, glass full",
           (GLASS, "transport"): "Drive with the glass", (GLASS, "tip"): "Tip over the sink",
           (GLASS, "place"): "Place the glass", (GLASS, "clear"): "Retreat from the glass",
           (CAN, "approach"): "Approach the can",
           (CAN + MESSY, "approach"): "Approach the can, messy kitchen",
           (CAN, "retreat"): "Lift the can away",
           (CAN + MESSY, "retreat"): "Lift the can away, messy kitchen",
           (CAN, "transport"): "Drive with the can", (CAN, "place"): "Place the can",
           (CAN + MESSY, "place"): "Place the can beside the bottle",
           (CAN, "clear"): "Retreat from the can",
           (CAN + MESSY, "clear"): "Retreat from the can beside the bottle",
           (CAN, "return"): "Drive back empty",
           (BOTTLE, "approach"): "Approach the bottle", (BOTTLE, "retreat"): "Lift the bottle away",
           (BOTTLE, "transport"): "Drive with the bottle", (BOTTLE, "place"): "Place the bottle",
           (BOTTLE, "clear"): "Retreat from the bottle",
           (HAND, "to_glass"): "Empty drive: can pickup to glass pickup",
           (HAND, "to_can"): "Empty drive: glass storage to can pickup",
           (HAND, "back_to_can"): "Empty drive: recycling to can pickup"}
PLANNERS = {"omplRRT": "RRT", "omplRRTConnect": "RRTConnect", "omplPRM": "PRM", "omplRRTStar": "RRT*"}
MODES = {"open_fingers": ", no poses on the way", "all_joints": ", fingers planned too"}
OUTCOMES = {"usable": ("Usable", "#257de0"), "touches": ("Path touches something", "#f47230"),
            "spills": ("Refused: would spill", "#00b894"), "unsolved": ("No path in time", "#d5d5d5")}
INK, SOFT, GRID = "#191919", "#666666", "#e7e7e7"


def outcome(row):
    if row["outcome"] == "unsolved":
        return "unsolved"
    if row["collision_free"] == "no" or "touches something" in row["note"]:
        return "touches"
    return "usable" if row["outcome"] == "solved" else "spills"


def bt_settings(motion, obj):
    """Planner, Range and time limit of the Behavior Tree, in the order it tries them."""
    trees = {tree.get("ID"): tree for tree in ET.parse(BT_XML).getroot().iter("BehaviorTree")}
    name = "return" if motion in DRIVES else motion
    names = {node.get("ID") for tree in trees.values() for node in tree.iter("SubTree")
             if node.get("motion") == name}
    if len(names) == 2:  # the retreat is planned with more care if there is liquid
        names = {"PlanCarefulMotion"} if obj == GLASS else names - {"PlanCarefulMotion"}
    return [(node.get("planner"), node.get("range"), node.get("max_time"))
            for node in trees[names.pop()].iter("PlanMotion")]


def in_use(key, row):
    return (row["control_mode"] in ("", "guided") and
            (row["planner"], row["range"]) == bt_settings(key[1], key[0])[0][:2])


def label(row):
    mode = MODES.get(row["control_mode"], "")
    if mode and row["motion"] == "tip":
        mode = ", all 9 joints"
    if row["planner"] == "omplRRTStar":  # it always uses its whole time
        mode = f", {row['limit_s']} s"
    return f"{PLANNERS[row['planner']]} {row['range']}".strip() + mode


def wilson(successes, total, z=1.96):
    """95% confidence interval of a success rate."""
    p, spread = successes / total, z * z / total
    half = z * math.sqrt(p * (1 - p) / total + spread / (4 * total))
    return tuple(max(0., min(1., (p + spread / 2 + sign * half) / (1 + spread))) for sign in (-1, 1))


def read(files):
    groups, straight = {}, {}
    for file in files:
        rounds = {}
        with file.open(newline="") as handle:
            for row in csv.DictReader(handle):
                # The first trials had no can, and the trials before Problem 4 no messy kitchen.
                scene = MESSY if row.get("problem") == "4" and row["object"] == CAN else ""
                key = (row.get("object", GLASS) + scene, row["motion"])
                if row["config"] == "straight_line":
                    straight[key, row["control_mode"]] = row["collision_free"]
                else:
                    rounds.setdefault(key, {}).setdefault(row["run"], []).append(row)
        # An interrupted benchmark ends within a round. Counting that round would give
        # some settings more runs than others.
        for motion, runs in rounds.items():
            full = max(map(len, runs.values()))
            for run, rows in runs.items():
                if len(rows) < full:
                    print(f"{file.name}: incomplete round {run} of {motion} not counted ({len(rows)}/{full})")
                    continue
                for row in rows:
                    groups.setdefault((motion, row["config"], row["control_mode"]), []).append(row)
    order = list(MOTIONS)
    return dict(sorted(groups.items(), key=lambda item: order.index(item[0][0]))), straight


def summarize(groups, target):
    def middle(values, digits=3):
        return f"{statistics.median(values):.{digits}f}" if values else ""

    with target.open("w", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(["object", "motion", "config", "control_mode", "planner", "range", "limit_s", "used_by_bt",
                         "runs", *OUTCOMES, "usable_rate_low95", "usable_rate_high95",
                         "solved_time_median_s", "solved_time_min_s", "solved_time_max_s",
                         "travel_median", "travel_unit", "largest_tilt_deg", "distinct_paths", "turn_median_deg"])
        for (motion, config, mode), rows in groups.items():
            count = {name: sum(outcome(row) == name for row in rows) for name in OUTCOMES}
            solved = [row for row in rows if outcome(row) != "unsolved"]
            times = [float(row["time_s"]) for row in solved]
            low, high = wilson(count["usable"], len(rows))
            tilts = [float(row["max_tilt_deg"]) for row in solved if row["max_tilt_deg"]]
            writer.writerow([*motion, config, mode, rows[0]["planner"], rows[0]["range"], rows[0]["limit_s"],
                             "yes" if in_use(motion, rows[0]) else "", len(rows), *count.values(),
                             f"{low:.2f}", f"{high:.2f}", middle(times),
                             f"{min(times):.3f}" if times else "", f"{max(times):.3f}" if times else "",
                             middle([float(row["travel"]) for row in solved]),
                             solved[0]["travel_unit"] if solved else "",
                             f"{max(tilts):.1f}" if tilts else "",
                             len({row["path_id"] for row in solved}),
                             middle([float(row["turn_deg"]) for row in solved if row.get("turn_deg")], 0)])
            print(f"{MOTIONS[motion]:41}{label(rows[0]):36}" + "  ".join(f"{k} {v:2}" for k, v in count.items()) +
                  (f"  median {statistics.median(times):6.2f} s, max {max(times):6.2f} s" if times else ""))


def figures(groups, folder, name):
    import matplotlib
    matplotlib.use("Agg")
    from matplotlib.lines import Line2D
    from matplotlib.patches import Patch
    import matplotlib.pyplot as plt
    plt.rcParams.update({"font.size": 10, "text.color": INK, "axes.labelcolor": SOFT,
                         "xtick.color": SOFT, "ytick.color": INK, "axes.edgecolor": GRID,
                         "axes.titlesize": 11, "axes.titleweight": "bold", "axes.titlelocation": "left"})
    measured = [m for m in MOTIONS if any(key[0] == m for key in groups)]
    drives = [m for m in measured if m[1] in ("transport", "return", *DRIVES)]

    def panels(title, subtitle, legend, motions=measured):
        columns = min(2, len(motions))
        lines = math.ceil(len(motions) / columns)
        fig, axes = plt.subplots(lines, columns, figsize=(6.6 * columns, 2.75 * lines + 1.2), squeeze=False)
        for ax in axes.flat[len(motions):]:
            ax.axis("off")
        for ax, motion in zip(axes.flat, motions):
            rows = [(key, group) for key, group in groups.items() if key[0] == motion]
            ax.set_title(MOTIONS[motion])
            ax.set_yticks(range(len(rows)), [label(group[0]) for _, group in rows])
            for tick, (_, group) in zip(ax.get_yticklabels(), rows):
                if in_use(motion, group[0]):
                    tick.set_fontweight("bold")
            ax.set_ylim(len(rows) - .45, -.55)
            ax.tick_params(length=0)
            for side in ("top", "right", "left"):
                ax.spines[side].set_visible(False)
            yield ax, rows
        height = fig.get_figheight()
        fig.text(.01, 1 - .12 / height, title, fontsize=13, fontweight="bold", va="top")
        fig.text(.01, 1 - .40 / height, subtitle, color=SOFT, va="top")
        fig.legend(handles=legend, loc="upper left", bbox_to_anchor=(.002, 1 - .58 / height),
                   ncol=4, frameon=False, labelcolor=SOFT)
        fig.tight_layout(rect=(0, 0, 1, 1 - .95 / height), h_pad=1.6, w_pad=2.5)
        figure_list.append(fig)

    figure_list, runs = [], max(map(len, groups.values()))
    present = {outcome(row) for rows in groups.values() for row in rows}
    used = "Bold: first setting used by the Behavior Tree."
    for ax, rows in panels(f"How often is the planned path usable? ({runs} runs per setting)", used,
                           [Patch(color=color, label=text) for key, (text, color) in OUTCOMES.items()
                            if key in present]):
        for y, (_, group) in enumerate(rows):
            left = 0
            for key, (_, color) in OUTCOMES.items():
                share = sum(outcome(row) == key for row in group) / len(group)
                if share:
                    ax.barh(y, share, left=left, height=.62, color=color, edgecolor="white", linewidth=1.5)
                    left += share
            usable = sum(outcome(row) == "usable" for row in group)
            ax.text(1.015, y, f"{usable}/{len(group)}", va="center", color=INK)
        ax.set_xlim(0, 1)
        ax.set_xticks([0, .5, 1], ["0%", "50%", "100%"])
    figure_list[-1].savefig(folder / f"{name}_outcomes.png", dpi=160, facecolor="white")

    def draw_runs(ax, y, rows, value):
        """One dot for every solved run, and a mark at their median."""
        for index, row in enumerate(rows):
            offset = ((index * 7) % 5 - 2) * .1  # keeps equal values apart
            ax.plot(float(row[value]), y + offset, "o", markersize=6.5, color=OUTCOMES[outcome(row)][1],
                    markeredgecolor="white", markeredgewidth=.8, zorder=2 if outcome(row) == "usable" else 3)
        ax.plot([statistics.median(float(row[value]) for row in rows)] * 2, [y - .36, y + .36],
                color=INK, linewidth=2, zorder=4)

    kinds = [k for k in ("usable", "touches", "spills") if k in present]
    dots = [Line2D([], [], marker="o", linestyle="", markersize=7, color=OUTCOMES[k][1],
                   label=OUTCOMES[k][0]) for k in kinds]
    limits = {float(row["limit_s"]) for rows in groups.values() for row in rows}
    for ax, rows in panels("How long does planning take?",
                           f"Every solved run; vertical mark: median. {used}", dots):
        ax.set_xscale("log")
        ax.set_xlim(.005, max(limits) * 4)
        ax.grid(axis="x", color=GRID, linewidth=.8)
        ax.set_axisbelow(True)
        ax.set_xticks([.01, .1, 1, 10], ["0.01 s", "0.1 s", "1 s", "10 s"])
        ax.minorticks_off()
        for y, (_, group) in enumerate(rows):
            solved = [row for row in group if outcome(row) != "unsolved"]
            if not solved:
                ax.text(.006, y, "never solved", va="center", color=SOFT)
                continue
            draw_runs(ax, y, solved, "time_s")
    figure_list[-1].savefig(folder / f"{name}_times.png", dpi=160, facecolor="white")

    if not drives:
        return
    for ax, rows in panels("How far does the robot drive?",
                           f"Every solved run; vertical mark: median. {used}", dots, drives):
        ax.set_xlim(0, 1.05 * max(float(row["travel"] or 0) for _, group in rows for row in group))
        ax.grid(axis="x", color=GRID, linewidth=.8)
        ax.set_axisbelow(True)
        ax.xaxis.set_major_formatter("{x:g} m")
        for y, (_, group) in enumerate(rows):
            draw_runs(ax, y, [row for row in group if outcome(row) != "unsolved"], "travel")
    figure_list[-1].savefig(folder / f"{name}_lengths.png", dpi=160, facecolor="white")


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("trials", nargs="+", type=Path)
    parser.add_argument("--folder", type=Path, help="default: next to the first trial file")
    parser.add_argument("--name", help="default: name of the first trial file")
    args = parser.parse_args()
    folder, name = args.folder or args.trials[0].parent, args.name or args.trials[0].stem
    groups, straight = read(args.trials)
    summarize(groups, folder / f"{name}_summary.csv")
    for (motion, mode), free in straight.items():
        print(f"straight line {MOTIONS[motion]} {mode}: collision free {free}")
    figures(groups, folder, name)
    print(f"Table and figures: {folder / name}_summary.csv, _outcomes.png, _times.png; for drives also _lengths.png")


if __name__ == "__main__":
    main()
