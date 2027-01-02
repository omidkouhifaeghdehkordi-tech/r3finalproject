#!/usr/bin/env python3
"""What is a memory worth? Problem 7 in all kitchens, with every right and wrong memory.

  compare_memory.py           print the comparison
  compare_memory.py --save    also write benchmarking/memory.csv and benchmarking/memory_visits.csv
  compare_memory.py --figure FILE    draw the saved visits; needs matplotlib

No robot and no Kautham: the real planner makes every plan, and this program plays the kitchen. It
follows each plan until something is not as expected, corrects the facts and asks for a new plan, as
the robot program does. Needs Fast Downward.
"""

import argparse
import csv
from dataclasses import replace
from itertools import product
from pathlib import Path
import random
import re
from statistics import mean
from tempfile import TemporaryDirectory

from finding_out import Findings, Kitchen
from kitchen_memory import DOMAIN, most_often, remembered_problem
from plan_tasks import SHORTEST, solve
import tamp_config
from validate_pddl_plan import run_steps

ROOT = Path(__file__).resolve().parents[1]
TABLE, VISITS = ROOT / "benchmarking/memory.csv", ROOT / "benchmarking/memory_visits.csv"
CONFIG = tamp_config.load(7)
SPONGE = {"sponge_1": "sponge_area"}
QUESTIONS = ("glass full", "place of the glass dirty", "place of the can dirty")
KITCHENS = list(product((True, False), repeat=3))  # the answers, in this order
DRIVES = ("return_empty", "transport_object", "carry_sponge")
# A kitchen with habits, for the repeated visits: how likely each answer is yes.
HABITS = (.8, .8, .2)


def write_kitchen(folder, full, glass_place, can_place):
    path = Path(folder) / "kitchen.xml"
    path.write_text(f'''<Kitchen>
    <Glass name="glass_1" contents="{'liquid' if full else 'nothing'}" />
    <Place name="glass_pickup_area" surface="{'dirty' if glass_place else 'clean'}" />
    <Place name="pickup_area" surface="{'dirty' if can_place else 'clean'}" />
</Kitchen>''')
    return path


def surprise_at(step, facts, kitchen, findings, slippery=()):
    """The world of this comparison: what happens when Tiago tries this step."""
    action, _, *names = step[1:-1].split()
    if action.startswith("pick") and names[0] == "glass_1" and \
            ("object_at", "bottle_1", "bottle_pickup_area") in facts:
        findings.blocked("bottle_1", "glass_1")
    elif action.startswith(("pick", "take")) and names[0] in slippery:
        findings.give_up(names[0])
    elif action == "look_into_glass":
        findings.glass(names[0], kitchen.is_full(names[0]), ("contains_liquid", names[0]) in facts)
    elif action == "look_at_place":
        # After Tiago gave the sponge up, no fact says any more where it is.
        known = [fact[0] == "dirty" for fact in facts if fact[0] in ("dirty", "clean") and fact[1] == names[0]]
        findings.place(names[0], kitchen.is_dirty(names[0]),
                       SPONGE if any(fact[0] == "tool_at" for fact in facts) else {}, *known)
    return findings.surprise


def work(kitchen, folder, config=CONFIG, slippery=()):
    """Follow the plans to the end. Return all steps that were done and the number of new plans.

    `slippery`: objects that Tiago never gets hold of. The goals it loses are printed nowhere:
    they are missing in the last problem.
    """
    problem, steps = config.problem, solve(config.problem, SHORTEST)[1]
    done, findings, new_plans = [], Findings(), 0
    while True:
        for index, step in enumerate(steps):
            facts = run_steps(config.domain, problem, steps[:index])[2]
            if surprise_at(step, facts, kitchen, findings, slippery):
                finished = steps[:index + step.startswith("(look")]  # a look is done, a pick is not
                break
        else:
            return done + steps, new_plans, run_steps(config.domain, problem, steps)
        done += finished
        new_plans += 1
        new_problem = Path(folder) / f"problem_{new_plans}.pddl"
        findings.write_problem(problem, run_steps(config.domain, problem, finished)[2], new_problem)
        problem = new_problem
        steps, findings = solve(problem, SHORTEST)[1], Findings()

def facts_of(answers):
    """What Tiago remembers of a kitchen after one visit."""
    full, glass_place, can_place = answers
    return [("blocks", "bottle_1", "glass_1"), ("contains_liquid" if full else "is_empty", "glass_1"),
            ("dirty" if glass_place else "clean", "glass_pickup_area"),
            ("dirty" if can_place else "clean", "pickup_area")]


def metres(steps):
    """The driving of some steps, with the distances of the problem file."""
    far = {(a, b): int(n) for a, b, n in re.findall(r"\(= \(distance (\w+) (\w+)\) (\d+)\)", CONFIG.problem.read_text())}
    return sum(far[tuple(step[1:-1].split()[-2:])] for step in steps if step[1:].startswith(DRIVES)) / 100


def visit(answers, memory, folder):
    """One visit to a kitchen: (new plans, metres, steps). `memory`: the kitchen that Tiago remembers, or None."""
    config = CONFIG
    if memory is not None:
        problem = Path(folder) / "remembered.pddl"
        remembered_problem(CONFIG.problem, facts_of(memory), problem)
        config = replace(CONFIG, domain=DOMAIN, problem=problem)
    steps, new_plans, (_, _, _, reached) = work(Kitchen(write_kitchen(folder, *answers)), folder, config)
    if not reached:
        raise RuntimeError(f"the goal was not reached in {answers} with the memory {memory}")
    return new_plans, metres(steps), len(steps)


def compare():
    """{(kitchen, memory): (new plans, metres, steps)}"""
    with TemporaryDirectory() as folder:
        return {(kitchen, memory): visit(kitchen, memory, folder)
                for kitchen in KITCHENS for memory in (None, *KITCHENS)}


def learn(table, visits=20, families=5000, seed=7):
    """Mean new plans and metres at each visit, for three ways to use what was found before."""
    draw = random.Random(seed)
    ways = {"no memory": lambda found: None,
            "what was found last": lambda found: found[-1] if found else None,
            "what was found most often": lambda found: tuple(map(most_often, zip(*found))) if found else None}
    results = {way: [[] for _ in range(visits)] for way in ways}
    for _ in range(families):
        kitchens = [tuple(draw.random() < chance for chance in HABITS) for _ in range(visits)]
        for number, kitchen in enumerate(kitchens):
            for way, choose in ways.items():
                results[way][number].append(table[kitchen, choose(kitchens[:number])])
    return [{"visit": number + 1, "memory": way, "mean_new_plans": f"{mean(r[0] for r in found):.3f}",
             "mean_metres": f"{mean(r[1] for r in found):.3f}"}
            for way, visits_of_way in results.items() for number, found in enumerate(visits_of_way)]


def words(answers):
    return "nothing" if answers is None else \
        ", ".join(name for name, yes in zip(QUESTIONS, answers) if yes) or "all empty and clean"


def save(path, rows):
    with path.open("w", newline="") as file:
        writer = csv.DictWriter(file, rows[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    print(f"Saved {path.relative_to(ROOT)}")


def figure(path):
    """New plans at each visit, one line for each way."""
    import matplotlib
    matplotlib.use("Agg")
    from matplotlib import pyplot as plt

    with VISITS.open() as file:
        rows = list(csv.DictReader(file))
    colors = {"no memory": "#8a8984", "what was found last": "#1baf7a", "what was found most often": "#2a78d6"}
    fig, axis = plt.subplots(figsize=(8, 4.2), dpi=160)
    for way, color in colors.items():
        points = [(int(row["visit"]), float(row["mean_new_plans"])) for row in rows if row["memory"] == way]
        axis.plot(*zip(*points), color=color, lw=2, marker="o", ms=4)
        x, y = points[-1]
        axis.annotate(way.capitalize(), (x, y), (8, 0), textcoords="offset points", va="center", color="#333331")
    axis.set(ylim=(0, None), xlim=(.5, 20.5), xticks=(1, 5, 10, 15, 20), xlabel="Visit")
    axis.set_title("New plans in one visit", loc="left", fontweight="bold", color="#1a1a19")
    axis.grid(axis="y", color="#e5e4df", lw=.8)
    axis.spines[["top", "right", "left"]].set_visible(False)
    axis.tick_params(length=0, colors="#62615c")
    fig.subplots_adjust(right=.72, left=.06, bottom=.13)
    fig.savefig(path)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--save", action="store_true", help="write the two tables")
    parser.add_argument("--figure", type=Path, metavar="FILE", help="draw the saved visits")
    args = parser.parse_args()
    if args.figure:
        figure(args.figure)
        return
    table = compare()
    print("| Kitchen | Without memory | Right memory | Wrong memory, mean | Worst |\n| --- | --- | --- | --- | --- |")
    for kitchen in KITCHENS:
        cells = [table[kitchen, None], table[kitchen, kitchen]]
        wrong = [table[kitchen, memory] for memory in KITCHENS if memory != kitchen]
        cells += [[mean(r[i] for r in wrong) for i in (0, 1)], max(wrong, key=lambda r: r[1])]
        print(f"| {words(kitchen)} | " + " | ".join(f"{c[0]:.2g} new plans, {c[1]:.2f} m" for c in cells) + " |")
    for name, memories in (("without", lambda k: [None]), ("right", lambda k: [k]),
                           ("wrong", lambda k: [m for m in KITCHENS if m != k])):
        found = [table[kitchen, memory] for kitchen in KITCHENS for memory in memories(kitchen)]
        print(f"{name}: {mean(r[0] for r in found):.2f} new plans, {mean(r[1] for r in found):.2f} m")
    visits = learn(table)
    for row in visits:
        if row["visit"] in (1, 2, 3, 20):
            print(row)
    if args.save:
        save(TABLE, [{"kitchen": words(kitchen), "remembered": words(memory), "new_plans": plans,
                      "metres": f"{far:.2f}", "steps": steps}
                     for (kitchen, memory), (plans, far, steps) in table.items()])
        save(VISITS, visits)


if __name__ == "__main__":
    main()
