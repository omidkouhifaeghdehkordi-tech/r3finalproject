#!/usr/bin/env python3
"""Static repository checks; does not validate Kautham or ROS execution."""

from pathlib import Path
import re
import sys
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
REQUIRED = [
    "models/robots", "models/obstacles", "scenarios/kitchen_sorting/pddl/solutions",
    "scenarios/kitchen_sorting/rviz", "scenarios/kitchen_sorting/controls",
    "scenarios/kitchen_sorting/config", "scenarios/kitchen_sorting/BTs",
    "scenarios/kitchen_sorting/initial_robot_config",
    "scenarios/kitchen_sorting/robot_joint_limits", "benchmarking", "ontologies",
    "docs/evidence/kautham", "docs/evidence/benchmarking",
    "docs/evidence/behavior_trees", "docs/evidence/ontology", "scripts", "tests",
]
REQUIRED_FILES = ["README.md", "report.pdf", "AGENTS.md", "docs/REQUIREMENTS_MATRIX.md",
                  "docs/SOURCE_INVENTORY.md", "docs/VALIDATION_LOG.md"]
MACHINE_PATH = re.compile(r"(?:/home/[^/\s<\"']+|/Users/[^/\s<\"']+|[A-Za-z]:\\\\Users\\\\[^\\\s]+)")
GENERATED_DIRS = {".git", "build", "install", "__pycache__"}


def check(root: Path) -> list[str]:
    errors = []
    for rel in REQUIRED:
        if not (root / rel).is_dir():
            errors.append(f"missing directory: {rel}")
    for rel in REQUIRED_FILES:
        if not (root / rel).is_file():
            errors.append(f"missing file: {rel}")
    for path in root.rglob("*"):
        rel = path.relative_to(root)
        if not path.is_file() or any(part in GENERATED_DIRS for part in rel.parts):
            continue
        if path.suffix in {".xml", ".urdf", ".xacro", ".cntr", ".rviz"}:
            if path.suffix != ".rviz":
                try:
                    tree = ET.parse(path)
                except ET.ParseError as exc:
                    errors.append(f"XML malformed: {rel}: {exc}")
                    continue
                for node in tree.iter():
                    if node.tag == "mesh" and "filename" in node.attrib:
                        ref = node.attrib["filename"]
                        if not any(mark in ref for mark in ("$", "package://", "://")):
                            target = path.parent / ref
                            if not target.is_file():
                                errors.append(f"missing local mesh: {rel}: {ref}")
                    if node.tag in {"Robot", "Obstacle"}:
                        key = "robot" if node.tag == "Robot" else "obstacle"
                        ref = node.attrib.get(key, "")
                        if ref.startswith(("/robots/", "/obstacles/")):
                            target = root / "models" / ref.lstrip("/")
                            if not target.is_file():
                                errors.append(f"missing Kautham model: {rel}: {ref}")
                    if node.tag == "Controls":
                        ref = node.attrib.get("robot", "")
                        if ref.startswith("/controls/"):
                            target = path.parent / ref.lstrip("/")
                            if not target.is_file():
                                errors.append(f"missing scenario control: {rel}: {ref}")
        if path.suffix in {".xml", ".urdf", ".xacro", ".cntr", ".yaml", ".pddl"}:
            content = path.read_text(errors="replace")
            if MACHINE_PATH.search(content):
                errors.append(f"machine-specific path: {rel}")
        if path.suffix == ".pddl":
            content = path.read_text(errors="replace").lower()
            if "(define" not in content or not ("(domain" in content or "(problem" in content):
                errors.append(f"basic PDDL structure missing: {rel}")
    return errors


if __name__ == "__main__":
    problems = check(ROOT)
    for problem in problems:
        print("FAIL", problem)
    print(f"Static checks: {'FAIL' if problems else 'PASS'} ({len(problems)} issues)")
    sys.exit(bool(problems))

