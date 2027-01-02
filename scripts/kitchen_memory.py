#!/usr/bin/env python3
"""What Tiago remembers from earlier visits to the kitchen of Problem 7, and what it expects now.

  kitchen_memory.py            what Tiago found so far, and what it expects the next time
  kitchen_memory.py --forget   start again with an empty memory
  kitchen_memory.py --plan     plan Problem 7 with the memory; run_bt_problem7.sh --memory does this

Every time Tiago looks at a thing, one line is added to a file: the time and the PDDL fact that it
found. The next time it expects what it found most often, and after a draw what it found last. To
expect something is not to know it. So Tiago looks again, and if its memory was wrong, this is a
surprise like any other: it corrects the facts and plans again. No ROS and no Kautham needed.
"""

import argparse
from collections import Counter
from dataclasses import replace
from datetime import datetime, timezone
import json
from pathlib import Path

import tamp_config
from build_tree import plan_and_build
from finding_out import Findings
from validate_pddl_plan import read_expr, run_steps, sections

FOLDER = Path(__file__).resolve().parents[1] / "build/memory"
FILE = FOLDER / "kitchen.jsonl"
DOMAIN = tamp_config.SCENE / "pddl/domain_remembering.pddl"
# What a fact says about a thing: {predicate: (question, words)}. Of two answers to one question only
# one can be true.
MEANING = {
    "blocks": ("way", "{} stands in front of {}"),
    "contains_liquid": ("glass", "{} is full"),
    "is_empty": ("glass", "{} is empty"),
    "dirty": ("place", "{} is dirty"),
    "clean": ("place", "{} is clean"),
}


def most_often(found):
    """The most frequent entry of a list, the oldest first. After a draw the newest."""
    often = Counter(found)
    return max(reversed(found), key=often.get)  # max takes the first of equals


class Memory:
    def __init__(self, path=FILE):
        self.path = Path(path)
        self.found = [tuple(json.loads(line)["fact"]) for line in self.path.read_text().splitlines()] \
            if self.path.is_file() else []  # the oldest first

    def add(self, *fact):
        """Keep what Tiago just found."""
        if fact[0] not in MEANING:
            raise ValueError(f"nothing to remember: {fact}")
        self.path.parent.mkdir(parents=True, exist_ok=True)
        now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        with self.path.open("a") as file:
            file.write(json.dumps({"time": now, "fact": fact}) + "\n")
        self.found.append(fact)

    def answers(self):
        """{(question, thing): what was found there, the oldest first}"""
        answers = {}
        for fact in self.found:
            answers.setdefault((MEANING[fact[0]][0], fact[-1]), []).append(fact)
        return answers

    def expected(self):
        """{fact: (how often it was found, how often Tiago looked)}, one fact for each question."""
        expected = {}
        for found in self.answers().values():
            best = most_often(found)
            expected[best] = found.count(best), len(found)
        return expected


def in_words(facts, name):
    """Facts as a part of a sentence. `name`: gives the words for an object or a place."""
    facts = [MEANING[fact[0]][1].format(*map(name, fact[1:]))
             for fact in sorted(facts, key=lambda fact: (list(MEANING).index(fact[0]), fact))]
    return ", ".join(facts[:-1]) + " and " * (len(facts) > 1) + facts[-1]


def remembered_problem(problem, expected, path):
    """Write a PDDL problem that starts with what Tiago expects.

    The same happens in the middle of a run after a surprise: facts are corrected, and a dirty place
    becomes a goal. Here it happens before the first plan.
    """
    data = sections(read_expr(problem))
    facts = {tuple(fact) for fact in data[":init"] if fact[0] != "="}
    tools = {fact[1]: fact[2] for fact in facts if fact[0] == "tool_at"}
    findings = Findings()
    for fact in expected:
        if fact[0] == "blocks":
            findings.blocked(*fact[1:])
        elif MEANING[fact[0]][0] == "glass":
            findings.glass(fact[1], fact[0] == "contains_liquid", ("contains_liquid", fact[1]) in facts)
        else:
            findings.place(fact[1], fact[0] == "dirty", tools)
    path.parent.mkdir(parents=True, exist_ok=True)
    findings.write_problem(problem, facts, path)
    old, new = data[":domain"][0], read_expr(DOMAIN)[1][1]
    path.write_text(path.read_text().replace(f"(:domain {old})", f"(:domain {new})"))


def plan(memory, config, folder=FOLDER / "plan"):
    """Plan with the memory. Return the settings file for the robot program."""
    problem = folder / "problem.pddl"
    remembered_problem(config.problem, memory.expected(), problem)
    return plan_and_build(replace(config, domain=DOMAIN), problem, folder)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--forget", action="store_true", help="delete the memory")
    parser.add_argument("--plan", action="store_true", help="plan Problem 7 with the memory")
    args = parser.parse_args()
    if args.forget:
        FILE.unlink(missing_ok=True)
        print("Tiago has forgotten everything about this kitchen.")
        return
    memory = Memory()
    if not memory.found:
        print("Tiago remembers nothing. The memory is filled by run_bt_problem7.sh --memory.")
    else:
        print("Tiago expects:")
        for fact, (times, looks) in memory.expected().items():
            print(f"  ({' '.join(fact)}), found {times} of {looks} times")
    if args.plan:
        try:
            plan(memory, tamp_config.load(7))
        except (ValueError, KeyError, RuntimeError) as error:
            parser.exit(1, f"No plan was made: {error}\n")


if __name__ == "__main__":
    main()
