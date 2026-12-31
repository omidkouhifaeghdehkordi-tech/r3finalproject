#!/usr/bin/env python3
"""Read the settings files in scenarios/kitchen_sorting/config/.

Each file names the Kautham scene, the ontology, the PDDL files, the saved plan and the
Behavior Tree of one task problem. Adding a problem needs a new file there, not a change in
the start script.
"""

import argparse
from dataclasses import dataclass
from pathlib import Path
import xml.etree.ElementTree as ET

SCENE = Path(__file__).resolve().parents[1] / "scenarios/kitchen_sorting"
CONFIG = SCENE / "config"


@dataclass(frozen=True)
class TampConfig:
    domain: Path
    problem: Path
    plan: Path
    tree_file: Path
    tree_id: str
    scene: Path
    rviz: Path
    ontology: Path
    plan_again: bool  # the main tree makes a new plan if the facts turn out to be wrong
    kitchen: Path | None = None  # what Tiago finds when it looks, only in Problem 7

    def tree_ids(self):
        """Every tree of the file: the full task and any single-action tests."""
        return [tree.get("ID") for tree in ET.parse(self.tree_file).getroot().iter("BehaviorTree")]


def available():
    return sorted(int(path.name.split("_")[1]) for path in CONFIG.glob("problem_*_tampconfig.xml"))


def load(which, tree_exists=True):
    """Read the settings of a problem number, or of another settings file given by its path."""
    path = CONFIG / f"problem_{which:02}_tampconfig.xml" if isinstance(which, int) else Path(which)
    if not path.is_file():
        raise ValueError(f"no settings file for Problem {which}; available: {available()}")
    root = ET.parse(path).getroot()

    def file_of(tag, must_exist=True, attribute="file"):
        node = root.find(tag)
        if node is None or not node.get(attribute):
            raise ValueError(f"{path.name}: missing <{tag} {attribute}=...>")
        target = (SCENE / node.get(attribute)).resolve()
        if must_exist and not target.is_file():
            raise ValueError(f"{path.name}: file not found: {node.get(attribute)}")
        return target

    # A new problem has its plan before its tree and its ontology.
    config = TampConfig(file_of("Domain"), file_of("Problem"), file_of("Plan"),
                        file_of("BehaviorTree", tree_exists), root.find("BehaviorTree").get("id"),
                        file_of("Scene"), file_of("Scene", attribute="rviz"),
                        file_of("Ontology", must_exist=False),
                        root.find("BehaviorTree").get("plan_again") == "yes",
                        file_of("Kitchen") if root.find("Kitchen") is not None else None)
    if tree_exists and config.tree_id not in config.tree_ids():
        raise ValueError(f"{path.name}: tree {config.tree_id} is not in {config.tree_file.name}")
    return config


def number_or_path(text):
    return int(text) if text.isdigit() else Path(text)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("problem", type=number_or_path, help="number, or path of a settings file")
    parser.add_argument("--tree", default="", help="another tree of the same file")
    args = parser.parse_args()
    try:
        config = load(args.problem)
        if args.tree and args.tree not in config.tree_ids():
            raise ValueError(f"unknown tree ID: {args.tree}; available: {', '.join(config.tree_ids())}")
    except ValueError as error:
        parser.exit(2, f"{error}\n")
    # One value per line, in this order, for run_bt_problem1.sh.
    print(config.domain, config.problem, config.plan, config.tree_file,
          args.tree or config.tree_id, sep="\n")


if __name__ == "__main__":
    main()
