#!/usr/bin/env python3
"""Solve the PDDL problems with Fast Downward and check every plan independently.

  plan_tasks.py 2                  plan Problem 2 with the shortest drive
  plan_tasks.py 2 --fewest-steps   the same problem, but counting steps instead
  plan_tasks.py --save             solve all problems and write pddl/solutions/
  plan_tasks.py --compare          compare search methods, also on two larger problems

Finds Fast Downward on the PATH (course image), or set FAST_DOWNWARD to its
fast-downward.py. It solves the symbolic problem only: nothing here moves the robot.
"""

import argparse
import csv
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

from tamp_config import SCENE
from validate_pddl_plan import goals_of, read_expr, replay, run_steps, sections, with_new_state

ROOT = Path(__file__).resolve().parents[1]
PDDL = SCENE / "pddl"
PROBLEMS = {int(path.name.split("_")[1]): path for path in sorted(PDDL.glob("problem_*.pddl"))}
LARGER = PDDL / "planner_comparison"
RESULTS = ROOT / "benchmarking/planner_comparison.csv"
SHORTEST = "astar(lmcut())"
ANY_PLAN = "lazy_greedy([ff()])"  # to learn whether there is a plan at all
FEWEST = "astar(blind(), cost_type=one)"
# name: (Fast Downward search, does it guarantee the shortest drive?)
SEARCHES = {
    "A*, no estimate (blind)": ("astar(blind())", "yes"),
    "A*, hmax": ("astar(hmax())", "yes"),
    "A*, landmark-cut": (SHORTEST, "yes"),
    "Greedy, FF": ("eager_greedy([ff()])", "no"),
    "Lazy greedy, FF": ("lazy_greedy([ff()])", "no"),
}


def fast_downward():
    chosen = os.environ.get("FAST_DOWNWARD") or shutil.which("fast-downward") or \
        shutil.which("fast-downward.py")
    if not chosen:
        sys.exit("Fast Downward not found: use the course container, or set FAST_DOWNWARD")
    return [sys.executable, chosen] if chosen.endswith(".py") else [chosen]


def domain_of(problem):
    """The domain file in pddl/ that a problem names in its :domain."""
    wanted = sections(read_expr(problem))[":domain"][0]
    for path in sorted(PDDL.glob("domain*.pddl")):
        if read_expr(path)[1][1] == wanted:
            return path
    raise RuntimeError(f"{problem.name} needs the domain {wanted}, which is not in {PDDL.name}/")


class NoPlan(RuntimeError):
    """No sequence of actions reaches the goal."""


def failure(problem, run):
    """Say in one sentence why Fast Downward wrote no plan."""
    if "translate exit code: 0" not in run.stdout:
        details = run.stdout.split("Parsing...")[-1].split("translate exit code")[0]
        return RuntimeError(f"{problem.name} is not valid PDDL. {' '.join((details + run.stderr).split())}")
    if "search exit code: 11" in run.stdout or "search exit code: 12" in run.stdout:
        return NoPlan(f"{problem.name} has no solution: no sequence of actions reaches the goal")
    return RuntimeError(f"Fast Downward failed on {problem.name}:\n{run.stdout[-1500:]}{run.stderr[-1500:]}")


def solve(problem, search, limit=60):
    """Return (plan text, steps, cost, expanded states, search seconds) of a checked plan."""
    domain = domain_of(problem)
    if run_steps(domain, problem, [])[3]:  # Fast Downward refuses a task without any goal
        return "; cost = 0 (nothing to do)\n", [], 0, 0, 0.
    with TemporaryDirectory() as folder:
        plan = Path(folder) / "plan.txt"
        # Works in the temporary folder: Fast Downward leaves its translation behind.
        run = subprocess.run([*fast_downward(), "--search-time-limit", f"{limit}s", "--plan-file", str(plan),
                              str(domain), str(problem.resolve()), "--search", search],
                             cwd=folder, capture_output=True, text=True)
        if not plan.is_file():
            raise failure(problem, run)
        text = plan.read_text()
        steps, cost = replay(domain, problem, plan)
    expanded = re.search(r"Expanded (\d+) state", run.stdout)
    seconds = re.search(r"Search time: ([\d.e+-]+)s", run.stdout)
    return text, steps, cost, int(expanded[1]), float(seconds[1])


def impossible_goals(problem):
    """The goals of a problem that no plan reaches, each asked on its own."""
    goals, lost = goals_of(problem), set()
    facts = run_steps(domain_of(problem), problem, [])[2]
    with TemporaryDirectory() as folder:
        for goal in goals:
            single = Path(folder) / "one_goal.pddl"
            single.write_text(with_new_state(problem, facts, dropped=set(goals) - {goal}))
            try:
                solve(single, ANY_PLAN)
            except NoPlan:
                lost.add(goal)
    return lost


def compare(runs):
    problems = [("problem 02", PROBLEMS[2])] + [
        (path.stem.replace("_", " "), path) for path in sorted(LARGER.glob("*.pddl"))]
    rows = []
    for label, problem in problems:
        print(f"\n{label}")
        for name, (search, optimal) in SEARCHES.items():
            results = [solve(problem, search) for _ in range(runs)]
            _, steps, cost, expanded, _ = results[0]
            seconds = sorted(result[4] for result in results)[runs // 2]
            rows.append({"problem": label, "search": name, "fast_downward": search,
                         "guarantees_shortest_drive": optimal, "steps": len(steps), "distance_cm": cost,
                         "expanded_states": expanded, "median_search_s": f"{seconds:.3f}", "runs": runs})
            # The clock of the search ticks every few milliseconds.
            shown = f"{seconds:.2f} s" if seconds >= .01 else "under 0.01 s"
            print(f"  {name:26}{len(steps):3} steps  {cost / 100:6.2f} m  {expanded:8,} states  "
                  f"{shown:>12}", flush=True)
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("problems", nargs="*", type=int, metavar="PROBLEM", help="for example 2; default: all")
    parser.add_argument("--fewest-steps", action="store_true", help="count steps instead of distance")
    parser.add_argument("--save", action="store_true", help="write the plans, or the comparison table")
    parser.add_argument("--compare", action="store_true", help="compare search methods")
    parser.add_argument("--runs", type=int, default=3, help="repetitions for the times of --compare")
    args = parser.parse_args()
    if not set(args.problems) <= set(PROBLEMS):
        parser.error(f"problems: {', '.join(map(str, PROBLEMS))}")
    if args.save and args.fewest_steps:
        parser.error("the robot uses the shortest drive: --fewest-steps cannot be saved")
    if args.compare:
        rows = compare(args.runs)
        if args.save:
            with RESULTS.open("w", newline="") as handle:
                writer = csv.DictWriter(handle, rows[0], lineterminator="\n")
                writer.writeheader()
                writer.writerows(rows)
            print(f"\nSaved {RESULTS.relative_to(ROOT)}")
        return
    for number in args.problems or PROBLEMS:
        saved = PDDL / f"solutions/problem_{number:02}_plan.txt"
        text, steps, cost, *_ = solve(PROBLEMS[number], FEWEST if args.fewest_steps else SHORTEST)
        print(f"\nProblem {number}: {len(steps)} steps, {cost / 100:.2f} m of driving")
        for index, step in enumerate(steps, 1):
            print(f"  {index:2} {step}")
        if args.save:
            saved.write_text(text)
            print(f"Saved {saved.relative_to(ROOT)}. Now run scripts/build_tree.py")
        elif not args.fewest_steps:
            same = saved.read_text() == text
            print("The same plan as the saved one" if same else "NOTE: differs from the saved plan")


if __name__ == "__main__":
    main()
