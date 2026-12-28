#!/usr/bin/env python3
"""Convert two real OMPL logs to SQLite and recreate course benchmark figures."""

import argparse
import csv
from pathlib import Path
import sqlite3
import statistics
import subprocess

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "benchmarking"
ALIASES = ("rrt_r010", "connect_r010", "connect_r005")


def read_experiment(label, logfile):
    database = OUT / f"{label}_10runs.db"
    if database.exists():
        database.unlink()  # Derived artifact; raw log is never changed.
    subprocess.run(["ompl_benchmark_statistics.py", str(logfile), "-d", str(database)], check=True)
    with sqlite3.connect(database) as db:
        columns = {row[1] for row in db.execute("PRAGMA table_info(runs)")}
        needed = {"solved", "time", "solution_length", "collision_checks"}
        if not needed <= columns:
            raise ValueError(f"Missing OMPL columns in {logfile}: {needed - columns}")
        rows = list(db.execute("""SELECT plannerConfigs.name, runs.solved, runs.time,
            runs.solution_length, runs.collision_checks, runs.status
            FROM runs JOIN plannerConfigs ON runs.plannerid = plannerConfigs.id"""))
        experiment = db.execute("SELECT name, timelimit, runcount FROM experiments").fetchone()
    if len(rows) != 30 or experiment[2] != 10:
        raise ValueError(f"Expected 10 runs for each of 3 planners, got {len(rows)} total")
    result = {}
    for alias in ALIASES:
        trials = [r for r in rows if r[0] == "geometric_" + alias]
        if len(trials) != 10:
            raise ValueError(f"{label}: {alias} has {len(trials)} runs")
        result[alias] = trials
    return result, experiment


def numeric(values):
    return [float(x) for x in values if x is not None]


def median(values):
    return statistics.median(values) if values else None


def iqr(values):
    if len(values) < 2:
        return None
    q1, _, q3 = statistics.quantiles(values, n=4, method="inclusive")
    return q3 - q1


def fmt(value):
    return "" if value is None else f"{value:.5g}"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("arm_log", type=Path)
    parser.add_argument("base_log", type=Path)
    args = parser.parse_args()
    raw = {}
    with (OUT / "benchmark_trials.csv").open("w", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(["experiment", "planner", "run", "solved", "status", "time_s",
                         "solution_length", "collision_checks", "source_log"])
        for label, logfile in (("arm", args.arm_log), ("base_empty", args.base_log)):
            trials, experiment = read_experiment(label, logfile.resolve())
            raw[label] = trials
            print(f"{label}: {experiment[0]}, limit {experiment[1]} s, {experiment[2]} runs per config")
            for alias, group in trials.items():
                for index, row in enumerate(group, 1):
                    writer.writerow([label, alias, index, int(row[1]), row[5], row[2],
                                     row[3] if row[1] else "", row[4], str(logfile)])
    with (OUT / "benchmark_summary.csv").open("w", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(["experiment", "planner", "runs", "successes", "success_rate",
                         "solved_time_median_s", "solved_time_mean_s", "solved_time_iqr_s",
                         "solved_time_min_s", "solved_time_max_s", "solved_length_median",
                         "solved_length_mean", "solved_length_iqr", "collision_checks_median_all",
                         "collision_checks_mean_all", "collision_checks_iqr_all"])
        for label, groups in raw.items():
            for alias, group in groups.items():
                successes = [r for r in group if r[1]]
                times = numeric(r[2] for r in successes)
                lengths = numeric(r[3] for r in successes)
                checks = numeric(r[4] for r in group)
                fields = [label, alias, len(group), len(successes), fmt(len(successes)/len(group)),
                          fmt(median(times)), fmt(statistics.mean(times) if times else None), fmt(iqr(times)),
                          fmt(min(times) if times else None), fmt(max(times) if times else None),
                          fmt(median(lengths)), fmt(statistics.mean(lengths) if lengths else None),
                          fmt(iqr(lengths)), fmt(median(checks)),
                          fmt(statistics.mean(checks) if checks else None), fmt(iqr(checks))]
                writer.writerow(fields)
                print(" ".join(str(x) for x in fields))

    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    for label, groups in raw.items():
        keys = list(groups)
        display = ["RRT 0.10", "RRTConnect 0.10", "RRTConnect 0.05"]
        count = [sum(bool(r[1]) for r in groups[k]) for k in keys]
        fig, ax = plt.subplots(figsize=(7, 4))
        ax.bar(display, [x/10 for x in count], color=["#aa5a2a", "#286f9e", "#399b8a"])
        ax.set_ylim(0, 1.1)
        ax.set_ylabel("Success rate")
        ax.set_title(f"{label}: exact/solved runs (n=10 per configuration)")
        for i, n in enumerate(count):
            ax.text(i, n/10 + .025, f"{n}/10", ha="center")
        fig.tight_layout()
        fig.savefig(OUT / f"{label}_success_rate.png", dpi=160)
        plt.close(fig)

        for column, suffix, ylabel, solved_only in ((2, "planning_time", "Planning time (s)", True),
                                                     (3, "path_length", "Solution length (OMPL state-space units)", True),
                                                     (4, "collision_checks", "Collision checks", False)):
            series = [numeric(r[column] for r in groups[k] if (r[1] or not solved_only)) for k in keys]
            fig, ax = plt.subplots(figsize=(7, 4))
            positions = [i + 1 for i, s in enumerate(series) if s]
            plotted = [s for s in series if s]
            if plotted:
                ax.boxplot(plotted, positions=positions, showmeans=True)
            ax.set_xticks([1, 2, 3], [f"{name}\n(n={len(s)})" for name, s in zip(display, series)])
            ax.set_ylabel(ylabel)
            ax.set_title(f"{label}: {suffix.replace('_', ' ')}" +
                         (" (solved only)" if solved_only else " (all trials)"))
            fig.tight_layout()
            fig.savefig(OUT / f"{label}_{suffix}.png", dpi=160)
            plt.close(fig)


if __name__ == "__main__":
    main()
